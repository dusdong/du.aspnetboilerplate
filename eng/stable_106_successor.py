#!/usr/bin/env python3
"""独立进程只读复核原十行及 11、12 的隔离追加。绝不提供操作资格。"""

from pathlib import Path
import sys

import stable_106_resumed as resumed
from existing_106_proof import digest, regular, utc
from verify import VerificationError, sha256

chain, stable, retry = resumed.chain, resumed.stable, resumed.retry
gate, _ledger = resumed.gate, resumed._ledger


def reader_sha():
    return digest(stable.encoded(dict(successor=sha256(regular(Path(__file__))), resumed=resumed.reader_sha())))


def _review(root, path, pin):
    return resumed.review(root, path, pin, isolated_reader=reader_sha)


def main(argv=None):
    parser = stable.Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--index-sha256", required=True)
    parser.set_defaults(command="successor")
    try:
        args = stable.parse_args(parser, argv)
    except (stable.Invalid, VerificationError):
        print("隔离复核参数不符", file=sys.stderr)
        return 2
    try:
        result = _review(gate.directory(args.root.absolute()), args.index.absolute(), args.index_sha256)
    except chain.consume.ERRORS as error:
        print("隔离复核停止", type(error).__name__, file=sys.stderr)
        return 1
    print(stable.encoded(result).decode(), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
