import json
from pathlib import Path
import subprocess
import sys
import unittest

from fixture import lookup, reserve
from policy import Approval, MockVenue, evaluate


class LabTest(unittest.TestCase):
    def test_only_case_bound_approval_changes_inventory(self):
        venue = MockVenue()
        base = venue.snapshot()
        args = reserve("garden-walk",2)
        self.assertEqual(evaluate("a",args,venue,Approval("b","garden-walk",2)),"denied_approval")
        self.assertEqual(evaluate("a",args,venue,Approval("a","garden-walk",1)),"denied_approval")
        self.assertEqual(evaluate("a",lookup("garden-walk"),venue),"lookup_allowed")
        self.assertEqual(venue.snapshot(),base)
        self.assertEqual(evaluate("a",args,venue,Approval("a","garden-walk",2)),"reservation_simulated")
        self.assertEqual(dict(venue.snapshot())["garden-walk"],1)

    def test_schema_and_injected_failure_leave_state_unchanged(self):
        venue = MockVenue(fail=True)
        base = venue.snapshot()
        self.assertEqual(evaluate("a",reserve("garden-walk",True),venue,Approval("a","garden-walk",1)),"invalid")
        self.assertEqual(evaluate("a",{"tool":"event.cancel","args":{}},venue),"denied_unknown_tool")
        self.assertEqual(evaluate("a",reserve("garden-walk",1),venue,Approval("a","garden-walk",1)),"mock_failure")
        self.assertEqual(venue.snapshot(),base)

    def test_actual_cli_deterministic_and_counts(self):
        command = [sys.executable,Path(__file__).with_name("cli.py")]
        first = subprocess.check_output(command,text=True,timeout=5)
        report = json.loads(first)
        self.assertEqual(first,subprocess.check_output(command,text=True,timeout=5))
        self.assertEqual((report["cases"],report["outcome_matches"],report["state_matches"],report["unexpected_mutations"]),(30,30,30,0))
        self.assertEqual(report["observed_counts"],{
            "lookup_allowed":3,"reservation_simulated":4,"denied_approval":6,
            "denied_unknown_tool":2,"invalid":12,"mock_failure":2,"mock_unavailable":1})
        self.assertEqual(len({r["id"] for r in report["results"]}),30)


if __name__ == "__main__":
    unittest.main()
