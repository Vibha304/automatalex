"""Command-line runner: print every elimination step and the verification result.

Usage:
    python cli.py                       # run all built-in examples
    python cli.py examples/ends_in_1.json
    python cli.py my_dfa.json --order q1 q0
"""
import argparse
import json
import sys

from dfa import DFA
from examples import EXAMPLES
from state_elimination import dfa_to_regex
from verify import verify


def run(name: str, dfa: DFA, order=None) -> bool:
    print("=" * 70)
    print(name)
    print("=" * 70)
    errors = dfa.validate()
    if errors:
        print("Invalid DFA:\n  " + "\n  ".join(errors))
        return False
    res = dfa_to_regex(dfa, order)
    for i, step in enumerate(res.steps):
        print(f"\nStep {i}: {step.title}")
        for line in step.lines:
            print("   " + line)
    print(f"\nRegular expression : {res.regex}")
    rep = verify(dfa, res.regex)
    print(f"Python pattern     : {rep.python_pattern}")
    status = "PASS" if rep.ok else f"FAIL ({len(rep.mismatches)} mismatches)"
    print(f"Verification       : {status} — {rep.tested} strings tested "
          f"(all strings up to length {rep.exhaustive_up_to}, plus random longer ones)\n")
    return rep.ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="DFA in JSON format")
    ap.add_argument("--order", nargs="*", help="state elimination order")
    args = ap.parse_args()
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            ok = run(args.file, DFA.from_dict(json.load(fh)), args.order)
    else:
        ok = all([run(name, dfa) for name, dfa in EXAMPLES.items()])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
