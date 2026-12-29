"""原第十件只读安装槽。受审进程之外的核准方管理代次，发行工具没有写端。"""

from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
import errno
import json
import os
from pathlib import Path
import re
import stat
import sys
from threading import Lock


_SLOT = Path("/opt/du-abp/106-item10")
_ADDITIONS = {
    "inspect": "inspect",
    "login": "before login",
    "probe": "probe",
    "inspect-after": "inspect-after",
    "submit": "after approval submit",
    "reconcile": "reconcile",
    "wait": "wait",
    "acceptance": "acceptance",
    "revoke": "",
}
_NEXT = {
    "inspect": ("login",),
    "login": ("probe",),
    "probe": ("inspect-after",),
    "inspect-after": ("submit",),
    "submit": ("reconcile",),
    "reconcile": ("wait", "acceptance"),
    "wait": ("acceptance",),
    "acceptance": (),
}
_LOCK = Lock()
_seen = ()


@dataclass(frozen=True)
class _Snapshot:
    registration: object
    stage: str
    measurement: str | None


def _require(condition, reason="恢复登记格式、来源或代次不符"):
    if not condition:
        raise ValueError(reason)


def _keys(obj, fields):
    _require(type(obj) is dict and obj.keys() == set(fields.split()))


def _hash(value):
    _require(type(value) is str and re.fullmatch("[a-f0-9]{64}", value))
    return value


def _location(value, parent):
    _require(type(value) is str and "\x00" not in value and value.startswith("/") and not value.startswith("//"))
    path = Path(value)
    _require(str(path) == value and ".." not in path.parts and parent in path.parents)
    return path


def _protect(info, writable, directory):
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    _require(valid and info.st_uid == 0 and not (info.st_mode & 0o022) and not writable,
             "恢复登记或上级目录可替换")


def _identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns, info.st_mtime_ns


def _check_acl(fd):
    if sys.platform == "darwin":
        # macOS 的 delete/delete_child 可以独立授权，W_OK 不足以排除。只接受无扩展 ACL。
        import ctypes

        libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
        libc.acl_get_fd_np.restype = ctypes.c_void_p
        ctypes.set_errno(0)
        acl = libc.acl_get_fd_np(fd, 0x100)  # sys/acl.h 的 ACL_TYPE_EXTENDED
        if acl:
            libc.acl_free(ctypes.c_void_p(acl))
            raise ValueError("登记来源存在扩展 ACL")
        _require(ctypes.get_errno() == errno.ENOENT, "登记 ACL 状态不明")


def _open(stack, parent, name, directory):
    # 用同一上级描述符核路径及实际对象。拒绝链接、特殊文件和读中替换。
    def check():
        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        _protect(info, os.access(name, os.W_OK, dir_fd=parent, effective_ids=True), directory)
        return _identity(info)

    first = check()
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(name, flags | (os.O_DIRECTORY if directory else 0), dir_fd=parent)
    stack.callback(os.close, fd)

    def confirm():
        _require(first == _identity(os.fstat(fd)) == check(), "登记读取期间发生切换")

    stack.callback(confirm)
    _check_acl(fd)
    confirm()
    return fd


def _read(stack, folder, name):
    fd = _open(stack, folder, name, False)
    with os.fdopen(fd, "rb", closefd=False) as stream:
        raw = stream.read(1024 * 1024 + 1)
    _require(len(raw) <= 1024 * 1024)
    # 与 stable.encoded 一致。严格重编码比对同时排除重复键、非有限数及异形编码。
    obj = json.loads(raw.decode("utf-8"))
    _require(raw == (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode())
    return obj, sha256(raw).hexdigest()


def _chain(stack):
    folder = None
    for name in _SLOT.parts:
        folder = _open(stack, folder, name, True)
    head, _ = _read(stack, folder, "current.json")
    _keys(head, "generation sha256")
    n = head["generation"]
    _require(type(n) is int and 1 <= n <= len(_ADDITIONS))
    names = [f"{i}.json" for i in range(1, n + 1)]
    _require(set(os.listdir(folder)) == {"current.json", *names}, "现行代与完整代次目录不符")
    rows, hashes = [], []
    for i, name in enumerate(names, 1):
        row, stamp = _read(stack, folder, name)
        _keys(row, "generation previous stage pins detail")
        _require(type(row["generation"]) is int and row["generation"] == i
                 and row["previous"] == (hashes[-1] if hashes else None))
        rows.append(row)
        hashes.append(stamp)
    _require(hashes[-1] == head["sha256"])
    return rows, tuple(hashes)


def _types():
    # 独立导入本模块不加载发行执行器。生产投影沿用同一套读者类型。
    from stable_106_recover import Registration
    from stable_106_unsent import Anchor
    from stable_106_hosted_check import HostedPin
    return Registration, Anchor, HostedPin


def _project(rows):
    Registration, Anchor, HostedPin = _types()
    pins = {}
    probe = measurement = stage = None
    allowed = ("inspect",)
    for row in rows:
        stage, adds, detail = row["stage"], row["pins"], row["detail"]
        _require(stage in allowed, "分项登记越序或重复")
        _keys(adds, _ADDITIONS[stage])
        for name, stamp in adds.items():
            _require(_hash(stamp) not in pins.values())
            pins[name] = stamp
        if stage == "inspect":
            _keys(detail, "source root registration sha256 directory index")
            _require(detail["source"] == str(_SLOT))
            root = _location(detail["root"], Path("/"))
            anchor = Anchor(root, _location(detail["registration"], root), _hash(detail["sha256"]))
            directory = _location(detail["directory"], root)
            index = _hash(detail["index"])
            _require(directory != anchor.registration and index != anchor.sha256)
        elif stage == "inspect-after":
            _keys(detail, "directory hostedSha256 evidenceSha256 scope probeRun probeJob")
            run, job = detail["probeRun"], detail["probeJob"]
            _require(run != job and all(type(x) is str and re.fullmatch("[1-9][0-9]*", x) for x in (run, job)))
            scope = detail["scope"]
            _require(type(scope) is dict and scope.get("beforeSha256") == pins["before"])
            probe = HostedPin(_location(detail["directory"], root), _hash(detail["hostedSha256"]),
                              _hash(detail["evidenceSha256"]), scope, run, job)
            _require(probe.directory != directory)
        elif stage == "submit":
            _keys(detail, "measurementSha256")
            measurement = _hash(detail["measurementSha256"])
        else:
            _require(detail is None)
        allowed = () if stage == "revoke" else (*_NEXT[stage], "revoke")
    return _Snapshot(Registration(anchor, directory, index, pins, probe, stage == "revoke"), stage, measurement)


def _platform():
    return sys.platform in ("darwin", "linux") and os.getuid() == os.geteuid() != 0 and os.getgid() == os.getegid()


def _snapshot():
    global _seen
    if not _platform():
        return None
    with _LOCK:
        try:
            with ExitStack() as stack:
                rows, hashes = _chain(stack)
                _require(hashes[:len(_seen)] == _seen, "登记降代或分叉")
                value = _project(rows)
        except FileNotFoundError:
            _require(not _seen, "已读取的登记缺失")
            return None
        _seen = hashes
        return value


def registered():
    """供恢复读者复读原件。无受支持的来源返回 None，停用仍返回历史。"""
    snapshot = _snapshot()
    return snapshot.registration if snapshot else None


def require_current(reg, stage):
    """新增阶段开始前另查。不能代替原件核验及首次请求前的独占消耗。"""
    snapshot = _snapshot()
    _require(snapshot and snapshot.registration == reg and not reg.revoked and snapshot.stage == stage,
             "本代未授予该项或登记已变")
    if stage in ("inspect", "inspect-after", "submit", "reconcile", "wait"):
        try:
            (reg.directory / ("used-" + reg.pins[stage])).lstat()
        except FileNotFoundError:
            pass
        else:
            raise ValueError("本项已消耗")
    return snapshot.measurement
