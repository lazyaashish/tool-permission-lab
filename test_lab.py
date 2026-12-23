import json
from pathlib import Path
import subprocess
import sys
import unittest

from fixture import lookup, reserve
from policy import (Approval, MockVenue, MockSession, ReceiptVenue, ReconciliationSession, evaluate)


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

    def test_sequence_cli_has_exact_decisions_and_state(self):
        command = [sys.executable,Path(__file__).with_name("cli.py"),"--sequence"]
        first = subprocess.check_output(command,text=True,timeout=5)
        self.assertEqual(first,subprocess.check_output(command,text=True,timeout=5))
        report = json.loads(first)
        self.assertEqual((report["cases"],report["outcome_matches"],report["state_matches"],report["unexpected_mutations"]),(9,9,9,0))
        self.assertEqual([r["observed"] for r in report["results"]],[
            "lookup_allowed","denied_approval","mock_failure","reservation_simulated","denied_replay",
            "reservation_simulated","denied_replay","mock_unavailable","denied_approval"])
        self.assertEqual([r["inventory"]["garden-walk"] for r in report["results"]],[3,3,3,1,1,0,0,0,0])
        self.assertEqual([r["consumed"] for r in report["results"]],[[],[],[],["a"],["a"],["a","b"],["a","b"],["a","b"],["a","b"]])

    def test_invalid_attempt_does_not_burn_grant(self):
        venue = MockVenue()
        session = MockSession(venue,[Approval("a","garden-walk",1)])
        self.assertEqual(session.request("a",reserve("garden-walk",True)),"invalid")
        self.assertEqual(session.used,set())
        self.assertEqual(session.request("a",reserve("garden-walk",1)),"reservation_simulated")
        self.assertEqual(session.request("a",reserve("garden-walk",1)),"denied_replay")
        self.assertEqual(dict(venue.snapshot())["garden-walk"],2)

    def test_response_loss_cli_fails_closed(self):
        cmd = [sys.executable,Path(__file__).with_name("cli.py"),"--ambiguity"]
        first = subprocess.check_output(cmd,text=True,timeout=5)
        self.assertEqual(first,subprocess.check_output(cmd,text=True,timeout=5))
        report = json.loads(first)
        self.assertEqual((report["cases"],report["outcome_matches"],report["state_matches"],report["unexpected_mutations"]),(7,7,7,0))
        rows = report["results"]
        self.assertEqual([r["observed"] for r in rows],[
            "mock_response_lost","denied_uncertain","lookup_allowed","invalid",
            "denied_approval","reservation_simulated","denied_uncertain"])
        self.assertEqual([r["state"]["inventory"]["garden-walk"] for r in rows],[1,1,1,1,1,0,0])
        self.assertTrue(all(r["state"]["uncertain"]==["a"] for r in rows))
        self.assertEqual([r["state"]["consumed"] for r in rows],[[],[],[],[],[],["b"],["b"]])
        invalid = subprocess.run(cmd+["--sequence"],capture_output=True,text=True,timeout=5)
        self.assertEqual(invalid.returncode,2)

    def test_reconciliation_cli_uses_the_service_receipt_without_second_effect(self):
        command = [sys.executable,Path(__file__).with_name("cli.py"),"--reconciliation"]
        first = subprocess.check_output(command,text=True,timeout=5)
        self.assertEqual(first,subprocess.check_output(command,text=True,timeout=5))
        result = json.loads(first)
        self.assertEqual((result["cases"],result["outcome_matches"],result["state_matches"],result["unexpected_mutations"]),(9,9,9,0))
        rows = result["results"]
        self.assertEqual([row["observed"] for row in rows],[
            "mock_response_lost","receipt_unavailable","receipt_invalid","receipt_invalid",
            "receipt_inconclusive","denied_uncertain","receipt_confirmed","denied_replay","reconcile_not_uncertain"])
        self.assertTrue(all(row["state"]["inventory"]["garden-walk"]==1 for row in rows))
        self.assertTrue(all(row["state"]["service_receipt"]==["a","garden-walk",2,"applied"] for row in rows))
        self.assertEqual([row["state"]["uncertain"] for row in rows],[["a"]]*6+[[]]*3)
        self.assertEqual([row["state"]["consumed"] for row in rows],[[]]*6+[["a"]]*3)

    def test_grant_registry_rejects_ambiguous_or_malformed_config(self):
        invalid = [
            [Approval("a", "garden-walk", 1), Approval("a", "garden-walk", 2)],
            [Approval("a", "garden-walk", 1), Approval("a", "garden-walk", 1)],
            [Approval("", "garden-walk", 1)],
            [Approval(True, "garden-walk", 1)],
            [Approval("a", "missing", 1)],
            [Approval("a", "garden-walk", True)],
            [Approval("a", "garden-walk", 0)],
            [Approval("a", "garden-walk", 5)],
            [{"case_id": "a", "event": "garden-walk", "seats": 1}],
        ]
        for grants in invalid:
            with self.subTest(grants=grants):
                venue = MockVenue()
                base = venue.snapshot()
                with self.assertRaises(ValueError):
                    MockSession(venue, grants)
                self.assertEqual(venue.snapshot(), base)
        venue = MockVenue()
        session = MockSession(venue, [])
        self.assertEqual(session.request("a", reserve("garden-walk", 1)), "denied_approval")
        self.assertEqual(session.request("a", lookup("garden-walk")), "lookup_allowed")

    def test_receipt_lookup_timeout_preserves_uncertainty(self):
        venue = ReceiptVenue()
        fail = True
        def read_receipt(case_id):
            if fail:
                raise TimeoutError("synthetic receipt read timeout")
            return venue.receipt_for(case_id)
        session = ReconciliationSession(venue, [Approval("a", "garden-walk", 2)], read_receipt)
        venue.lose_response = True
        request = reserve("garden-walk", 2)
        self.assertEqual(session.request("a", request), "mock_response_lost")
        base = venue.snapshot()
        receipt = venue.receipt_for("a")
        self.assertEqual(session.reconcile("a"), "receipt_unavailable")
        self.assertEqual((session.uncertain, session.used), ({"a"}, set()))
        self.assertEqual(session.request("a", request), "denied_uncertain")
        self.assertEqual((venue.snapshot(), venue.receipt_for("a")), (base, receipt))
        fail = False
        self.assertEqual(session.reconcile("a"), "receipt_confirmed")
        self.assertEqual((session.uncertain, session.used), (set(), {"a"}))
        self.assertEqual(session.request("a", request), "denied_replay")
        self.assertEqual((venue.snapshot(), venue.receipt_for("a")), (base, receipt))


if __name__ == "__main__":
    unittest.main()
