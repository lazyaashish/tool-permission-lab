"""Run the fixed synthetic campus tool permission fixture."""
import argparse
import json

from fixture import run_fixture, run_sequence, run_ambiguity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--sequence",action="store_true",help="run the multi-request approval-consumption fixture")
    modes.add_argument("--ambiguity",action="store_true",help="run the synthetic post-effect response loss fixture")
    args = parser.parse_args()
    report = run_ambiguity() if args.ambiguity else run_sequence() if args.sequence else run_fixture()
    print(json.dumps(report,indent=2))
    return 0 if report["outcome_matches"] == report["state_matches"] == report["cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
