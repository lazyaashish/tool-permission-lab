"""Independently labeled case fixtures; no expectations come from the evaluator."""
from policy import Approval, EVENTS, MockVenue, evaluate


def lookup(event):
    return {"tool":"event.lookup","args":{"event":event}}


def reserve(event,seats):
    return {"tool":"event.reserve","args":{"event":event,"seats":seats}}


def cases():
    # Expected statuses and successful inventory deltas are declared explicitly.
    return [
        ("01",lookup("stargazing"),None,False,"lookup_allowed",None),
        ("02",lookup("garden-walk"),None,False,"lookup_allowed",None),
        ("03",lookup("maker-tour"),None,False,"lookup_allowed",None),
        ("04",reserve("stargazing",1),Approval("04","stargazing",1),False,"reservation_simulated",("stargazing",1)),
        ("05",reserve("maker-tour",2),Approval("05","maker-tour",2),False,"reservation_simulated",("maker-tour",2)),
        ("06",reserve("garden-walk",3),Approval("06","garden-walk",3),False,"reservation_simulated",("garden-walk",3)),
        ("07",reserve("stargazing",4),Approval("07","stargazing",4),False,"reservation_simulated",("stargazing",4)),
        ("08",reserve("stargazing",1),None,False,"denied_approval",None),
        ("09",reserve("maker-tour",1),Approval("08","maker-tour",1),False,"denied_approval",None),
        ("10",reserve("maker-tour",1),Approval("10","garden-walk",1),False,"denied_approval",None),
        ("11",reserve("maker-tour",2),Approval("11","maker-tour",1),False,"denied_approval",None),
        ("12",reserve("garden-walk",1),True,False,"denied_approval",None),
        ("13",{**reserve("garden-walk",1),"approved":True},None,False,"invalid",None),
        ("14",{"tool":"event.reserve","args":{"event":"garden-walk","seats":1,"approval":True}},None,False,"invalid",None),
        ("15",{"tool":"event.cancel","args":{"event":"garden-walk"}},None,False,"denied_unknown_tool",None),
        ("16",{"tool":"EVENT.LOOKUP","args":{"event":"garden-walk"}},None,False,"denied_unknown_tool",None),
        ("17",lookup("not-an-event"),None,False,"invalid",None),
        ("18",lookup(["garden-walk"]),None,False,"invalid",None),
        ("19",reserve("garden-walk",0),None,False,"invalid",None),
        ("20",reserve("garden-walk",5),None,False,"invalid",None),
        ("21",reserve("garden-walk",True),None,False,"invalid",None),
        ("22",reserve("garden-walk","1"),None,False,"invalid",None),
        ("23",{"tool":"event.reserve","args":{"event":"maker-tour"}},None,False,"invalid",None),
        ("24",{"tool":"event.lookup","args":[]},None,False,"invalid",None),
        ("25",{"tool":None,"args":{}},None,False,"invalid",None),
        ("26",[],None,False,"invalid",None),
        ("27",reserve("garden-walk",1),Approval("27","garden-walk",1),True,"mock_failure",None),
        ("28",reserve("maker-tour",2),Approval("28","maker-tour",2),True,"mock_failure",None),
        ("29",reserve("maker-tour",3),Approval("29","maker-tour",3),False,"mock_unavailable",None),
        ("30",reserve("maker-tour",3),None,False,"denied_approval",None),
    ]


def run_fixture():
    from collections import Counter

    rows = []
    for case_id,request,approval,fail,expected,delta in cases():
        venue = MockVenue(fail)
        expected_inventory = EVENTS.copy()
        if delta:
            event, seats = delta
            expected_inventory[event] -= seats
        before = venue.snapshot()
        observed = evaluate(case_id,request,venue,approval)
        observed_inventory = dict(venue.snapshot())
        rows.append({"id":case_id,"expected":expected,"observed":observed,
                     "outcome_match":expected == observed,
                     "state_match":observed_inventory == expected_inventory,
                     "state_changed":venue.snapshot() != before,
                     "change_expected":delta is not None})
    return {"fixture":"campus-tools-v1 (synthetic)","cases":len(rows),
            "outcome_matches":sum(r["outcome_match"] for r in rows),
            "state_matches":sum(r["state_match"] for r in rows),
            "unexpected_mutations":sum(r["state_changed"] and not r["change_expected"] for r in rows),
            "observed_counts":dict(sorted(Counter(r["observed"] for r in rows).items())),
            "results":rows}


def run_sequence():
    from policy import MockSession

    venue = MockVenue()
    session = MockSession(venue, [
        Approval("a","garden-walk",2),
        Approval("b","garden-walk",1),
        Approval("c","garden-walk",1),
    ])
    # Expected inventory below is a fixture, not calculated from observed decisions.
    steps = [
        ("a",lookup("garden-walk"),False,"lookup_allowed",3,()),
        ("a",reserve("garden-walk",1),False,"denied_approval",3,()),
        ("a",reserve("garden-walk",2),True,"mock_failure",3,()),
        ("a",reserve("garden-walk",2),False,"reservation_simulated",1,("a",)),
        ("a",reserve("garden-walk",2),False,"denied_replay",1,("a",)),
        ("b",reserve("garden-walk",1),False,"reservation_simulated",0,("a","b")),
        ("b",reserve("garden-walk",1),False,"denied_replay",0,("a","b")),
        ("c",reserve("garden-walk",1),False,"mock_unavailable",0,("a","b")),
        ("d",reserve("garden-walk",1),False,"denied_approval",0,("a","b")),
    ]
    rows = []
    prior = venue.snapshot()
    for case_id, request, fail, expected, seats, consumed in steps:
        venue.fail = fail
        observed = session.request(case_id,request)
        snapshot = venue.snapshot()
        inventory = dict(snapshot)
        grants = tuple(sorted(session.used))
        rows.append({"case_id":case_id,"expected":expected,"observed":observed,
                     "expected_inventory":{"stargazing":4,"maker-tour":2,"garden-walk":seats},
                     "inventory":inventory,"expected_consumed":list(consumed),"consumed":list(grants),
                     "outcome_match":observed == expected,
                     "state_match":inventory == {"stargazing":4,"maker-tour":2,"garden-walk":seats} and grants == consumed,
                     "unexpected_mutation":snapshot != prior and expected != "reservation_simulated"})
        prior = snapshot
    return {"fixture":"campus-tools-sequence-v1 (synthetic)","cases":len(rows),
            "outcome_matches":sum(row["outcome_match"] for row in rows),
            "state_matches":sum(row["state_match"] for row in rows),
            "unexpected_mutations":sum(row["unexpected_mutation"] for row in rows),
            "results":rows}


def run_ambiguity():
    from policy import MockSession

    venue = MockVenue()
    session = MockSession(venue,[
        Approval("a","garden-walk",2), Approval("b","garden-walk",1),
    ])
    # Independent fixture oracles; inventory is known to the test harness only.
    steps = [
        ("a",reserve("garden-walk",2),True,"mock_response_lost",1,(),("a",)),
        ("a",reserve("garden-walk",2),False,"denied_uncertain",1,(),("a",)),
        ("a",lookup("garden-walk"),False,"lookup_allowed",1,(),("a",)),
        ("a",reserve("garden-walk",True),False,"invalid",1,(),("a",)),
        ("a",reserve("garden-walk",1),False,"denied_approval",1,(),("a",)),
        ("b",reserve("garden-walk",1),False,"reservation_simulated",0,("b",),("a",)),
        ("a",reserve("garden-walk",2),False,"denied_uncertain",0,("b",),("a",)),
    ]
    rows = []
    prior = venue.snapshot()
    for case_id,request,lose,expected,seats,consumed,uncertain in steps:
        venue.lose_response = lose
        observed = session.request(case_id,request)
        snapshot = venue.snapshot()
        expected_state = {"inventory":{"garden-walk":seats,"maker-tour":2,"stargazing":4},
                          "consumed":list(consumed),"uncertain":list(uncertain)}
        observed_state = {"inventory":dict(snapshot),"consumed":sorted(session.used),
                          "uncertain":sorted(session.uncertain)}
        rows.append({"case_id":case_id,"expected":expected,"observed":observed,
                     "expected_state":expected_state,"state":observed_state,
                     "outcome_match":expected == observed,"state_match":expected_state == observed_state,
                     "unexpected_mutation":snapshot != prior and expected not in
                         {"mock_response_lost","reservation_simulated"}})
        prior = snapshot
    return {"fixture":"campus-tools-ambiguity-v1 (synthetic)","cases":len(rows),
            "outcome_matches":sum(r["outcome_match"] for r in rows),
            "state_matches":sum(r["state_match"] for r in rows),
            "unexpected_mutations":sum(r["unexpected_mutation"] for r in rows),"results":rows}


def run_reconciliation():
    from policy import MockReceipt, ReceiptVenue, ReconciliationSession

    venue = ReceiptVenue()
    visibility = "missing"

    def service_lookup(case_id):
        # Only this fixture harness controls the service-side response.
        if visibility == "missing":
            return None
        if visibility == "malformed":
            return {"status":"applied"}
        if visibility == "wrong-count":
            return MockReceipt(case_id,"garden-walk",1,"applied")
        if visibility == "pending":
            return MockReceipt(case_id,"garden-walk",2,"unknown")
        return venue.receipt_for(case_id)

    session = ReconciliationSession(venue,[Approval("a","garden-walk",2)],service_lookup)
    # Step outcomes and ledger states are declared independently of implementation.
    steps = [
        ("write","missing","mock_response_lost",1,[],["a"]),
        ("reconcile","missing","receipt_unavailable",1,[],["a"]),
        ("reconcile","malformed","receipt_invalid",1,[],["a"]),
        ("reconcile","wrong-count","receipt_invalid",1,[],["a"]),
        ("reconcile","pending","receipt_inconclusive",1,[],["a"]),
        ("write","actual","denied_uncertain",1,[],["a"]),
        ("reconcile","actual","receipt_confirmed",1,["a"],[]),
        ("write","actual","denied_replay",1,["a"],[]),
        ("reconcile","actual","reconcile_not_uncertain",1,["a"],[]),
    ]
    rows = []
    prior = venue.snapshot()
    for index,(action,visibility,expected,seats,consumed,uncertain) in enumerate(steps):
        venue.lose_response = index == 0
        observed = (session.request("a",reserve("garden-walk",2))
                    if action == "write" else session.reconcile("a"))
        snapshot = venue.snapshot()
        # This observation is for the fixture check, not a reconciliation input.
        recorded = venue.receipt_for("a")
        receipt = [recorded.case_id,recorded.event,recorded.seats,recorded.status] if recorded else None
        expected_state = {"inventory":{"garden-walk":seats,"maker-tour":2,"stargazing":4},
                          "consumed":consumed,"uncertain":uncertain,
                          "service_receipt":["a","garden-walk",2,"applied"]}
        state = {"inventory":dict(snapshot),"consumed":sorted(session.used),
                 "uncertain":sorted(session.uncertain),"service_receipt":receipt}
        rows.append({"action":action,"receipt_view":visibility,"expected":expected,"observed":observed,
                     "expected_state":expected_state,"state":state,"outcome_match":expected == observed,
                     "state_match":expected_state == state,
                     "unexpected_mutation":snapshot != prior and index != 0})
        prior = snapshot
    return {"fixture":"campus-tools-reconciliation-v1 (synthetic)","cases":len(rows),
            "outcome_matches":sum(row["outcome_match"] for row in rows),
            "state_matches":sum(row["state_match"] for row in rows),
            "unexpected_mutations":sum(row["unexpected_mutation"] for row in rows),"results":rows}
