"""Run the fixed synthetic campus tool permission fixture."""
import argparse
import json

from fixture import run_fixture


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    report = run_fixture()
    print(json.dumps(report,indent=2))
    return 0 if report["outcome_matches"] == report["state_matches"] == report["cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
