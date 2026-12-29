"""第十件恢复的分段判定。只收紧超时，不授予请求、重试或写入权限。"""

from contextlib import contextmanager
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
import re
import time

from stable_106_registry import require_current


_MS = 1_000_000
_LIMIT = 180_000 * _MS


def _require(condition, reason="缺少独立分段依据或预算不足"):
    if not condition:
        raise ValueError(reason)


def _utc(value):
    _require(type(value) is str and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)", value))
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _ns(delta):
    return delta // timedelta(microseconds=1) * 1000


def _encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def _original(path, expected, *, canonical=True):
    _require(path.resolve(strict=True) == path and path.is_file() and path.stat().st_nlink == 1)
    raw = path.read_bytes()
    _require(sha256(raw).hexdigest() == expected)
    value = json.loads(raw)
    _require(not canonical or raw == _encoded(value))
    return value


def _review(prefix):
    # 次数为 Review.check 回调，校时请求本身也受所在区段上限约束。
    return {f"{prefix}.{part}": calls for part, calls in (
        ("load", 1), ("remote1", 1), ("absent", 0), ("remote2", 1),
        ("login", 0), ("hosted", 2), ("audit", 1))}


_PRE = {**_review("initial"), "row": 1, "intent": 0, **_review("locked"), "ready": 1}
_TITLE = {"post": 0, "identity": 5}
_RESERVE = {**_review("first"), "permit": 0, **_review("second"),
            "final.first": 0, "final.current": 0, "final.draft": 0, "final.approval": 0,
            "final.clock": 1, "patch": 0}
_STEPS = _PRE | _TITLE | _RESERVE
# 可从当前调用点直接确定的阻塞请求下限。其他请求仍逐次收紧，不能据下限推算真实耗时。
_REQUIRED = {"post": 1, "patch": 1, "final.first": 1, "final.current": 1, "final.draft": 3}


def _limits(budget, rows):
    _require(type(budget) is dict and budget.keys() ==
             {"attempts", "requestMs", "titleMs", "readMs", "reserveMs"})
    _require(all(type(v) is int and v > 0 for v in budget.values()))
    _require(budget["titleMs"] + budget["readMs"] + budget["reserveMs"] < 180_000)
    _require(type(rows) is dict and rows.keys() == _STEPS.keys())
    limits = {}
    for name in _STEPS:
        row = rows[name]
        _require(type(row) is dict and row.keys() == {"limitMs", "observedNs"})
        limit, sample = row["limitMs"], row["observedNs"]
        _require(type(limit) is int and type(sample) is int and 0 < sample < limit * _MS)
        limits[name] = limit * _MS
    request = budget["requestMs"] * _MS
    _require(limits["post"] == limits["patch"] == request)
    # 每轮两次读取各有前后校时，轮末再校时，间隔最多两秒。GET 按段内余额收紧。
    _require(limits["identity"] > (budget["attempts"] - 1) * 2000 * _MS)
    for parts, key in ((_TITLE, "titleMs"), (_RESERVE, "reserveMs")):
        _require(sum(limits[k] for k in parts) <= budget[key] * _MS)
    return limits


def prepare(reg, *, tools):
    """已在原锁内重建 Review.approved 后、消耗 submit 前调用。tools 来自受审读者的实际版本检查。"""
    stamp = require_current(reg, "submit")
    record = _original(reg.anchor.registration, reg.anchor.sha256, canonical=False)
    index = _original(reg.directory / "index.json", reg.index)
    action = _original(reg.directory / "submit.json", reg.pins["submit"])
    after = _original(reg.directory / "after.json", reg.pins["after"])
    proof = _original(reg.directory / "measurement.json", stamp)
    scope = reg.probe.scope
    budget = scope["budget"]
    _require(type(tools) is dict and tools.keys() == {"gh", "git", "dotnet", "python"}
             and all(type(v) is str and v.strip() for v in tools.values()))
    expected = dict(schemaVersion=1, indexSha256=reg.index, readerSha256=index["readerSha256"],
                    beforeSha256=reg.pins["before"], afterSha256=reg.pins["after"],
                    submitSha256=reg.pins["submit"], hostedSha256=reg.probe.hosted_sha256,
                    tools=tools, hostedGhVersion=scope["ghVersion"],
                    budgetSha256=sha256(_encoded(budget)).hexdigest(),
                    pages=proof["pages"], segments=proof["segments"])
    _require(_encoded(proof) == _encoded(expected))
    limits = _limits(budget, proof["segments"])
    pages = proof["pages"]
    paths = {"actions/workflows"} | {
        f"actions/workflows/{v['id']}/runs" for v in after["queue"]["workflows"].values()}
    _require(type(pages) is dict and pages.keys() == paths and len(paths) > 1
             and all(type(n) is int and n > 0 for n in pages.values()))
    start = max(_utc(d[k]) for d, k in ((index, "startsAt"), (action, "approvedAt"), (scope, "approvedAt")))
    hosted_end = min(_utc(scope[k]) for k in ("evidenceUntil", "verificationUntil", "exclusiveUntil"))
    end = min(hosted_end, _utc(record["expiresAt"]), _utc(index["expiresAt"]), _utc(action["expiresAt"]))
    _require(require_current(reg, "submit") == stamp)
    return Window(limits, budget, pages, start, end, hosted_end=hosted_end)


class Window:
    """一次提交内按真实顺序推进。段内每次阻塞调用前重新取 timeout，失败后不得继续。"""

    def __init__(self, limits, budget, pages, start, end, *, hosted_end=None):
        self.limits, self.pages = limits, pages
        self.start, self.end = start, end
        self.attempts = budget["attempts"]
        self.worst = (budget["titleMs"] + budget["readMs"] + budget["reserveMs"]) * _MS
        _require(sum(limits[k] for k in _PRE) + self.worst < _ns(end - start), "登记窗口不足")
        # 每次托管复验结束都要求完整余量。按最后一次的截止倒推，单独约束证据有效期。
        self.hosted_gap = _ns((hosted_end or end) - end)
        self.hosted_tail = {}
        remaining = self.worst
        steps = list(_STEPS)
        for name in reversed(steps[:steps.index("second.hosted") + 1]):
            self.hosted_tail[name] = remaining
            remaining += limits[name]
        _require(remaining < _ns(end - start) + self.hosted_gap, "托管复验窗口不足")
        self.reserve = budget["reserveMs"] * _MS
        self.title = budget["titleMs"] * _MS
        self.deadline = None
        self.order = iter(_STEPS)
        self.previous = time.monotonic_ns()
        self.observed = self.dispatched = self.active = None
        self.failed = False

    def _now(self):
        ns = time.monotonic_ns()
        _require(not self.failed and ns >= self.previous, "单调时间回退或本次预算已停用")
        self.previous = ns
        return ns

    def _check(self, ns, needed):
        # 从最后一次可信时间起用单调耗时收紧。分别检查 UTC 和首个 POST 前起算的单调时限。
        if self.observed is None:
            return
        at, sample = self.observed
        _require(ns + needed < self.deadline, "已触及最早截止")
        if self.dispatched:
            sent, mark = self.dispatched
            elapsed = max(ns - mark, _ns(at - sent) + ns - sample)
            if self.active in _TITLE:
                _require(elapsed < self.title, "标题阶段已超时")
            _require(elapsed + needed < _LIMIT, "派发至放行余量不足")

    def _remaining(self, ns):
        _require(self.active is not None, "缺少计时区段")
        if self.active == "identity":
            sent, mark = self.dispatched
            at, sample = self.observed
            self.stop = min(self.stop, mark + self.title, sample + self.title - _ns(at - sent))
        left = self.stop - ns
        _require(left > 0, "区段已超时")
        self._check(ns, left + self.tail)
        if self.deadline is not None and self.active in self.hosted_tail:
            _require(self.stop + self.hosted_tail[self.active] < self.deadline + self.hosted_gap,
                     "无法为末次托管复验留足余量")
        return left

    def observe(self, at):
        """仅接收原独立校时返回值，保留 Review.check 的撤销、偏差、身份和窗口检查。"""
        ns = self._now()
        _require(type(at) is datetime and at.utcoffset() == timedelta(0) and self.start <= at < self.end
                 and (self.observed is None or at >= self.observed[0]), "可信时间回退或已失效")
        self.observed = (at, ns)
        # 新样本即使与前次同秒，也不得回赠已经耗用的单调时间。
        deadline = ns + _ns(self.end - at)
        self.deadline = min(self.deadline, deadline) if self.deadline is not None else deadline
        self._remaining(ns)
        self.clocks += 1

    def page(self, endpoint, number):
        """在 preflight.pages 的每次实际 GET 前核页码和受审上限。"""
        _require(self.active and self.active.endswith((".remote1", ".remote2"))
                 and type(number) is int and number == self.counts.get(endpoint, 0) + 1
                 and number <= self.pages.get(endpoint, 0), "分页顺序或上限不符")
        self.counts[endpoint] = number

    def timeout(self, seconds):
        """返回秒，取现有超时与本段剩余额度中较小值。"""
        _require(type(seconds) in (int, float) and math.isfinite(seconds) and seconds > 0)
        left = self._remaining(self._now())
        self.requests += 1
        return min(seconds, left / 1_000_000_000)

    def _begin(self, name):
        _require(not self.active and next(self.order, None) == name and name in _STEPS, "区段遗漏或越序")
        ns = self._now()
        self.active = name
        self.clocks, self.requests, self.counts = 0, 0, {}
        self.stop = ns + self.limits[name]
        if name != "initial.load":
            _require(self.observed is not None, "缺少可信时间")
        if name == "post":
            self.dispatched = (self.observed[0], ns)
        parts = _PRE if name in _PRE else _TITLE if name in _TITLE else _RESERVE
        later = list(parts)[list(parts).index(name) + 1:]
        self.tail = sum(self.limits[key] for key in later)
        if parts is _PRE:
            self.tail += self.worst
        elif parts is _TITLE:
            self.tail += self.reserve
        if name == "post":
            self._check(ns, self.worst)
        self._remaining(ns)

    @contextmanager
    def segment(self, name):
        """post 段包含运行号与原件保存，保留原 requestMs 合计约束。"""
        try:
            self._begin(name)
            yield self
            self._remaining(self._now())
            minimum = self.clocks + _REQUIRED.get(name, 0)
            if name == "identity":
                _require(5 <= self.clocks <= 5 * self.attempts and self.clocks % 5 == 0)
                minimum += 2 * (self.clocks // 5)
            else:
                _require(self.clocks == _STEPS[name], "校时次数不符")
            if name.endswith((".remote1", ".remote2")):
                _require(self.counts.keys() == self.pages.keys(), "远端队列缺项")
                # auth、用户、仓库、环境、原运行四次、比较、只读入口及所有分页。
                minimum += 10 + sum(self.counts.values())
            if name.endswith((".login", ".absent")):
                minimum += 1
            _require(self.requests >= minimum, "阻塞调用缺少分段限时")
            self.active = None
        except BaseException:
            self.failed = True
            raise
