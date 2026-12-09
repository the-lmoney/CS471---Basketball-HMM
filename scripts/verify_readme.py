"""Check a staged/fetched README against the immutable starting Git blob.

Run before EVERY commit: python scripts/verify_readme.py --ref :README.md
Run after EVERY push/fetch: python scripts/verify_readme.py --ref origin/main:README.md
"""
import argparse
import hashlib
from pathlib import Path
import subprocess

STARTING_SHA = "dc677b449e444720906a2644307d1510bc391efd"
MARKER = b"## Document work here"
EXPECTED_SUFFIX = "c5910f774ad201723b88fccdc10c86486f251e4f5752feea4b1f10a994d9607c"


def verify(original, current):
    prefix, suffix = original.split(MARKER, 1)
    suffix = MARKER + suffix
    assert hashlib.sha256(suffix).hexdigest() == EXPECTED_SUFFIX, "Starting suffix changed"
    if current == original:
        return "full README byte equality"
    assert current.startswith(prefix), "Protected README prefix changed"
    assert current.endswith(suffix), "Protected README suffix changed"
    block = current[len(prefix):-len(suffix)]
    assert block.startswith(b"## Limitations\n") or block.startswith(b"## Limitations\r\n"), "Only Limitations insertion allowed"
    assert current.count(b"## Limitations") == 1, "Require exactly one Limitations section"
    assert b"\n## " not in block, "Extra headings in insertion"
    assert block.endswith(b"\n\n") or block.endswith(b"\r\n\r\n"), "Insertion must end before original heading"
    return "original prefix + one Limitations block + exact original suffix"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default=":README.md", help="git show object, e.g. :README.md or origin/main:README.md")
    parser.add_argument("--working", action="store_true")
    args = parser.parse_args()
    original = subprocess.check_output(["git", "show", f"{STARTING_SHA}:README.md"])
    current = Path("README.md").read_bytes() if args.working else subprocess.check_output(["git", "show", args.ref])
    print(verify(original, current))
    print("Protected suffix SHA-256:", EXPECTED_SUFFIX)
