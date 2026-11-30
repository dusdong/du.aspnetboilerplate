"""只读判定 AUTH-02 的逐请求记录，区分实际组合、场景覆盖与行为。"""

from r5_angular_anonymous_bootstrap import PACKAGES, PAIR_LOCK
from r5_angular_user_error_fixture import PUBLIC_LOCK

LIVE_CASES = ("default", "shared-success", "single-false", "single-error")
FULL_FAILURE_CASES = ("shared-false", "shared-error")
TEMPLATE = "870828ac916c8a7e56e320777a904232f9d64aca"
ADAPTER = "24adbe2222c0965c3957cc6b45a59f8eb1dd6001"
FESM_SHA = "ba8cbe2796be3dd058029d8c70041881054d5b3551db68698ed254b9fc1662ec"
PUBLIC_ARCHIVES = {
    "abp-ng2-module": "f41d5dcfaa09101c8b616f38726a4b11a844d9990f03994e3bd75c9a3c159684",
    "abp-web-resources": "febc9b3cbc1809c7bc12235fff92b31157521ca8177289c3864e6db17bc39400",
}
EVENT_FIELDS = {
    "subscribe": {"request", "scope"},
    "backend": {"request", "url", "method", "status", "authorization"},
    "next": {"request", "status", "result"},
    "error": {"request", "error", "status"},
    "complete": {"request"},
    "refresh-call": set(),
    "refresh-result": {"outcome"},
    "refresh-pending": {"pending"},
    "first-checkpoint": {"pending"},
    "second-refresh-pending": {"pending"},
    "observation-end": {"pending"},
    "cleanup-unsubscribe": {"request"},
    "cleanup-end": {"storageEmpty"},
}


def fixed_input(evidence, side):
    inputs = evidence["input"]
    return (
        inputs["lock"]["sha256"] == (PUBLIC_LOCK if side == "public" else PAIR_LOCK)
        and evidence["build"]["adapter"]["sha256"] == FESM_SHA
        and set(inputs["packages"]) == set(PACKAGES)
        and all(
            inputs["packages"][name]["version"] == version
            and inputs["packages"][name]["sha256"] == (PUBLIC_ARCHIVES[name] if side == "public" else sealed)
            for name, (version, _, _, sealed) in PACKAGES.items()
        )
    )


class Trace:
    def __init__(self, events):
        self.events = events
        self.failures = []

    def check(self, condition, label):
        if not condition:
            self.failures.append(label)

    def rows(self, kind, request=None):
        return [(index, row) for index, row in enumerate(self.events)
                if row["kind"] == kind and (request is None or row.get("request") == request)]

    def one(self, kind, request=None):
        rows = self.rows(kind, request)
        self.check(len(rows) == 1, f"{kind}:{request or 'count'}")
        return rows[0] if rows else (-1, {})

    def checkpoint(self, kind, pending):
        index, row = self.one(kind)
        self.check(set(row.get("pending", [])) == set(pending), f"{kind}:pending")
        return index

    def request_started(self, marker, after, before, *, unauthorized):
        subscriptions = self.rows("subscribe", marker)
        requests = self.rows("backend", marker)
        if len(subscriptions) != 1 or not requests:
            return False
        subscriber, subscription = subscriptions[0]
        first, request = requests[0]
        scope = subscription["scope"]
        return (after < subscriber < first < before
                and isinstance(scope, dict) and set(scope) == {"application", "client", "interceptor"}
                and all(type(item) is int and item > 0 for item in scope.values())
                and request["method"] == "GET" and request["url"] == f"/controlled/{marker}"
                and (not unauthorized or request["status"] == 401))

    def check_request(self, marker, stop, *, scope=None, initial_status=401, retry=False):
        _, subscription = self.rows("subscribe", marker)[0]
        actual_scope = subscription["scope"]
        if scope is not None:
            self.check(actual_scope == scope, f"request:{marker}:same-instance")
        rows = self.rows("backend", marker)
        expected = [(initial_status, ["old-bearer"])]
        if retry:
            expected.append((200, ["new-bearer"]))
        self.check([(row["status"], row["authorization"]) for _, row in rows] == expected,
                   f"request:{marker}:attempts")
        self.check(rows[-1][0] < stop
                   and all(row["method"] == "GET" and row["url"] == f"/controlled/{marker}" for _, row in rows),
                   f"request:{marker}:delivery")
        return actual_scope, rows[0][0], rows[-1][0]

    def read_result(self, marker, after, before):
        result, row = self.one("next", marker)
        complete, _ = self.one("complete", marker)
        self.check(after < result < complete < before and row.get("status") == 200
                   and row.get("result") == marker and not self.rows("error", marker),
                   f"request:{marker}:own-result-and-completion")

    def read_error(self, marker, after, before, expected=None):
        index, row = self.one("error", marker)
        category, status = row.get("error"), row.get("status")
        if expected is not None:
            valid_error = (category, status) == expected
        else:
            valid_error = (category == "http" and type(status) is int
                           or category in ("refresh", "other") and status is None)
        self.check(after < index < before and valid_error
                   and not self.rows("next", marker) and not self.rows("complete", marker),
                   f"request:{marker}:natural-error")

    def refresh(self, *, outcome, after=-1):
        calls = [index for index, _ in self.rows("refresh-call") if after < index]
        results = [(index, row) for index, row in self.rows("refresh-result") if after < index]
        self.check(bool(calls and results), "refresh:missing")
        call = calls[0] if calls else -1
        index, row = results[0] if results else (-1, {})
        self.check(0 <= call < index and row.get("outcome") == outcome, "refresh:outcome")
        return call, index

    def first_shared_failure(self, before, outcome):
        markers = ("first", "second")
        earlier, later = sorted(self.rows("backend", marker)[0][0] for marker in markers)
        release, result = next(((index, row) for index, row in self.rows("refresh-result") if index < before),
                               (-1, {}))
        calls = [index for index, _ in self.rows("refresh-call") if index < release]
        if not calls or not (earlier < calls[0]) or result.get("outcome") != outcome:
            return release, "receipt:refresh-input:first"
        # 第一份结果出现前如有多次调用，现有事件无法证明该结果属于哪一次。
        if len(calls) != 1:
            return release, "receipt:overlap:ambiguous-refresh"
        if release < later:
            return release, "receipt:overlap:401-after-result"
        if later < calls[0]:
            return release, "receipt:overlap:401-before-call"
        pending, checkpoint = self.rows("refresh-pending")[0]
        if not later < pending < release:
            return release, "receipt:overlap:checkpoint-order"
        if set(checkpoint["pending"]) != set(markers):
            return release, "receipt:overlap:pending-members"
        first_scope, second_scope = (self.rows("subscribe", marker)[0][1]["scope"] for marker in markers)
        if first_scope != second_scope:
            return release, "receipt:overlap:instance"
        if any(index < pending and row["kind"] in ("error", "complete") and row["request"] in markers
               for index, row in enumerate(self.events)):
            return release, "receipt:overlap:pending-terminal"
        return release, None


def receipt_failures(scenario, observed, events):
    failures = []
    if (observed.get("scenario") != scenario or observed.get("angularVersion") != "19.2.1"
            or observed.get("serviceRegistered") is not (scenario != "default")
            or observed.get("initialStorageEmpty") is not True):
        failures.append("receipt:input")
    budget, elapsed = observed.get("observationMs"), observed.get("observedMs")
    # 记录按毫秒取整，允许少量计时精度和调度偏差。
    if (type(budget) is not int or type(elapsed) is not int or budget <= 0 or elapsed <= 0
            or abs(elapsed - budget) > max(2, budget // 10)):
        failures.append("receipt:window")

    checkpoints = ["observation-end"]
    if scenario == "default":
        checkpoints.insert(0, "first-checkpoint")
    else:
        checkpoints.insert(0, "refresh-pending")
        if scenario in FULL_FAILURE_CASES:
            checkpoints[1:1] = ["first-checkpoint", "second-refresh-pending"]
    recorded = [row for row in events if "pending" in row]
    checkpoints_valid = ([row["kind"] for row in recorded] == checkpoints
                         and all(isinstance(row["pending"], list)
                                 and all(isinstance(marker, str) for marker in row["pending"])
                                 and len(row["pending"]) == len(set(row["pending"])) for row in recorded))
    if not checkpoints_valid:
        failures.append("receipt:checkpoints")

    cleanup = [row for row in events if row["kind"] == "cleanup-end"]
    cleanup_valid = len(cleanup) == 1 and cleanup[0] is events[-1] and cleanup[0]["storageEmpty"] is True
    if cleanup_valid and checkpoints_valid:
        end = events.index(recorded[-1])
        pending = recorded[-1]["pending"]
        cancelled = [row["request"] for row in events[end + 1:] if row["kind"] == "cleanup-unsubscribe"]
        late_terminal = [row["request"] for row in events[end + 1:] if row["kind"] in ("error", "complete")]
        cleanup_valid = (not any(row["kind"] == "cleanup-unsubscribe" for row in events[:end])
                         and all(marker in pending for marker in cancelled)
                         and all(cancelled.count(marker) <= 1 for marker in pending)
                         and all(marker in cancelled or marker in late_terminal for marker in pending))
    if not cleanup_valid:
        failures.append("receipt:cleanup")
    return failures


def assess(scenario, observed):
    if scenario not in LIVE_CASES + FULL_FAILURE_CASES:
        raise ValueError("未知的 AUTH-02 场景")
    if observed is None:
        return {"execution": "unverified", "behavior": "unverified", "failures": ["receipt:missing"]}
    events = observed.get("events") if isinstance(observed, dict) else None
    if (not isinstance(events, list) or not events
            or any(not isinstance(row, dict) or not isinstance(row.get("kind"), str)
                   or row["kind"] not in EVENT_FIELDS
                   or set(row) != EVENT_FIELDS[row["kind"]] | {"kind"} for row in events)):
        return {"execution": "incomplete", "behavior": "unverified", "failures": ["receipt:events"]}
    incomplete = receipt_failures(scenario, observed, events)
    if incomplete:
        return {"execution": "incomplete", "behavior": "unverified", "failures": incomplete}

    trace = Trace(events)
    shared = scenario.startswith("shared-")
    full_failure = scenario in FULL_FAILURE_CASES
    markers = ["first", "second"] if shared else ["first"]
    end = trace.rows("observation-end")[0][0]
    first_end = end
    if scenario == "default" or full_failure:
        markers.append("following")
        first_end = trace.rows("first-checkpoint")[0][0]
    for marker in markers:
        after, before = (first_end, end) if marker == "following" else (-1, first_end)
        unauthorized = marker != "following" or full_failure
        if not trace.request_started(marker, after, before, unauthorized=unauthorized):
            incomplete.append(f"receipt:start:{marker}")
    outcome = scenario.split("-", 1)[1] if scenario != "default" else None
    if not incomplete and full_failure:
        first_release, reason = trace.first_shared_failure(first_end, outcome)
        if reason is not None:
            incomplete.append(reason)
    if incomplete:
        return {"execution": "incomplete", "behavior": "unverified", "failures": incomplete}

    trace.checkpoint("observation-end", [])
    trace.check(end == len(events) - 2 and not trace.rows("cleanup-unsubscribe"), "observation:end-state")
    trace.check(all("request" not in row or row["request"] in markers for row in events), "request:marker")
    trace.check(len(trace.rows("refresh-call")) == len(trace.rows("refresh-result"))
                == (2 if full_failure else 0 if scenario == "default" else 1), "refresh:count")

    success = scenario == "shared-success"
    first_scope, first_401, first_last = trace.check_request("first", end, retry=success)
    if scenario == "default":
        first_end = trace.checkpoint("first-checkpoint", [])
        trace.read_error("first", first_401, first_end, ("http", 401))
        _, following, _ = trace.check_request("following", end, scope=first_scope, initial_status=200)
        trace.read_result("following", following, end)
    elif full_failure:
        trace.check_request("second", end)
        first_end = trace.checkpoint("first-checkpoint", [])
        trace.read_error("first", first_release, first_end)
        trace.read_error("second", first_release, first_end)
        _, following_401, following_retry = trace.check_request("following", end, scope=first_scope, retry=True)
        second_call, second_release = trace.refresh(outcome="success", after=first_end)
        second_pending = trace.checkpoint("second-refresh-pending", ["following"])
        trace.check(following_401 < second_call < second_pending
                    < second_release < following_retry < end, "round:independent-refresh")
        trace.read_result("following", following_retry, end)
    else:
        call, release = trace.refresh(outcome=outcome)
        pending = trace.checkpoint("refresh-pending", markers)
        trace.check(first_401 < call < pending < release < end, "refresh:first-request")
        if success:
            _, second_401, second_last = trace.check_request("second", end, scope=first_scope, retry=True)
            trace.check(call < second_401 < pending, "refresh:overlap")
            trace.check(release < first_last and release < second_last, "refresh:retry-order")
            trace.read_result("first", first_last, end)
            trace.read_result("second", second_last, end)
        else:
            error = ("http", 401) if outcome == "false" else ("refresh", None)
            trace.read_error("first", release, end, error)
    return {"execution": "observed", "behavior": "nonconforming" if trace.failures else "passed",
            "failures": trace.failures}
