"""跨版本发行的内存交接。调用方固定角色和摘要，各动作另核内容与来源。"""

import hashlib
import json
import re
from types import ModuleType


API_VERSION = 1
MANIFEST_VERSION = 2  # 旧冻结清单 v1 仍交给原读者。


class InvalidInput(ValueError):
    """调用参数、格式或结构无效。"""


class Blocked(RuntimeError):
    """缺少能力或独立依据，或核验结果不符。"""


def require_entry(module: ModuleType | None, name: str):
    """仅检查调用方按代码固定导入的能力，不按输入加载或执行模块。"""
    version = getattr(module, "API_VERSION", None)
    if type(version) is not int or version != API_VERSION:
        raise Blocked("发行模块缺失或接口版本不兼容")
    entry = getattr(module, name, None)
    if not callable(entry):
        raise Blocked("发行模块未提供所需能力")
    return entry


def encode(document: dict) -> bytes:
    """只编码新生成的文档。核对已有原件须直接使用原始字节。"""
    return (json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
            + "\n").encode("utf-8")


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InvalidInput("发行材料含重复 JSON 键")
    return result


def _reject_number(_):
    raise InvalidInput("发行材料仅允许整数数值")


def checked_inputs(inputs: dict[str, bytes], pins: dict[str, str], *,
                   required: set[str], optional=()) -> dict[str, dict]:
    """按动作约定的角色校验 JSON 原件。字段、批次、嵌套引用及信任策略由动作核实。"""
    if not isinstance(inputs, dict) or not isinstance(pins, dict):
        raise InvalidInput("发行输入和独立摘要须按角色提供")
    if inputs.keys() - required - set(optional) or pins.keys() - inputs.keys():
        raise InvalidInput("存在范围外的材料或摘要")
    if required - inputs.keys() or inputs.keys() != pins.keys():
        raise Blocked("缺少必需材料或独立摘要")
    documents = {}
    for role, raw in inputs.items():
        expected = pins[role]
        if (not isinstance(raw, bytes) or not isinstance(expected, str)
                or not re.fullmatch("[0-9a-f]{64}", expected)):
            raise InvalidInput(f"{role} 原件或摘要格式错误")
        if hashlib.sha256(raw).hexdigest() != expected:
            raise Blocked(f"{role} 原件与独立摘要不符")
        try:
            doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                             parse_float=_reject_number, parse_constant=_reject_number)
        except (ValueError, RecursionError):
            raise InvalidInput(f"{role} JSON 无效") from None
        version = doc.get("schemaVersion") if isinstance(doc, dict) else None
        supported = MANIFEST_VERSION if role == "manifest" else API_VERSION
        if type(version) is not int or version != supported:
            raise InvalidInput(f"{role} 文档版本不兼容")
        documents[role] = doc
    return documents
