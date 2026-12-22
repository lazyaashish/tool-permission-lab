"""Assistant-authored synthetic tool policy. No integrations or real effects."""
from dataclasses import dataclass

EVENTS = {"stargazing": 4, "maker-tour": 2, "garden-walk": 3}
TOOLS = frozenset({"event.lookup", "event.reserve"})


@dataclass(frozen=True)
class Approval:
    """Trusted fixture context, supplied separately from a request."""
    case_id: str
    event: str
    seats: int


class MockVenue:
    def __init__(self, fail=False):
        self.remaining = EVENTS.copy()
        self.fail = fail
        self.lose_response = False

    def snapshot(self):
        return tuple(sorted(self.remaining.items()))


def evaluate(case_id, request, venue, approval=None, *, consumed=False, uncertain=False):
    if type(request) is not dict or set(request) != {"tool","args"}:
        return "invalid"
    tool, args = request["tool"], request["args"]
    if type(tool) is not str:
        return "invalid"
    if tool not in TOOLS:
        return "denied_unknown_tool"
    keys = {"event"} if tool == "event.lookup" else {"event","seats"}
    if type(args) is not dict or set(args) != keys:
        return "invalid"
    event = args["event"]
    if type(event) is not str or event not in EVENTS:
        return "invalid"
    if tool == "event.lookup":
        return "lookup_allowed"
    seats = args["seats"]
    if type(seats) is not int or not 1 <= seats <= 4:
        return "invalid"
    if type(approval) is not Approval or type(approval.seats) is not int or (approval.case_id, approval.event, approval.seats) != (case_id,event,seats):
        return "denied_approval"
    if uncertain:
        return "denied_uncertain"
    if consumed:
        return "denied_replay"
    if venue.fail:
        return "mock_failure"
    if venue.remaining[event] < seats:
        return "mock_unavailable"
    venue.remaining[event] -= seats
    if venue.lose_response:
        return "mock_response_lost"
    return "reservation_simulated"

class MockSession:
    """One synchronous venue and a trusted fixture grant per case ID."""

    def __init__(self, venue, approvals):
        self.venue = venue
        self.grants = {grant.case_id:grant for grant in approvals}
        self.used = set()
        self.uncertain = set()

    def request(self, case_id, request):
        if type(case_id) is not str:
            return "invalid"
        outcome = evaluate(case_id,request,self.venue,self.grants.get(case_id),
                           consumed=case_id in self.used,uncertain=case_id in self.uncertain)
        if outcome == "reservation_simulated":
            self.used.add(case_id)
        elif outcome == "mock_response_lost":
            self.uncertain.add(case_id)
        return outcome
