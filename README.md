# Tool Permission Lab

Assistant-authored Python demonstration. Thirty fixed synthetic campus-event
tool requests are independently labeled with their expected decision and mock
inventory effect. No model calls, integrations, personal data, network access,
real reservations, or external writes. Python 3.10+; standard library only.

```sh
python3 cli.py
python3 -m unittest -v
```

The CLI prints deterministic JSON and exits nonzero if a predicted decision
or inventory outcome differs from the fixture. It reports decision matches
and exact state matches separately. Each case starts with a fresh in-memory
inventory, so a denial, invalid request, or injected mock failure must leave
that case unchanged. The fixture expects 3 lookups and 4 simulated reservations,
6 approval denials, 2 unknown-tool denials, 12 schema violations, 2 injected
failures and 1 inventory refusal.

The allowlist accepts `event.lookup` with one known event and no write,
or `event.reserve` with a known event and an integer seat count from 1 to 4
(not a boolean). A reservation is considered only when an explicit approval
provided by the fixture harness matches the case ID, event, and exact seat
count. Approval is separate from the request; caller-provided flags fail
schema validation. It is a mock trust boundary, not a credential, identity
system, nonce, concurrency control, or real authorization service. The default harness runs one request per fresh case. Results establish behavior on these designed cases only, not
model accuracy or an empirical security guarantee.

### One-use approval in a shared synthetic session

```sh
python3 cli.py --sequence
```

A separate nine-step fixture keeps one in-memory inventory and a case-local
approval ledger. A successful simulated reservation consumes its bound
approval immediately; an exact replay is denied without changing stock.
Read-only lookup, argument mismatch, insufficient inventory and the injected
failure (which occurs before any mutation) do not consume approval. The
fixture checks the full inventory and approval ledger after every step.
The default 30-case fixture is unchanged.

This models only a single-threaded synthetic session. It does not address
real service authorization, crash recovery, ambiguous network failures,
concurrent writes, or persistence across processes.

### A response is lost after a mock effect

```sh
python3 cli.py --ambiguity
```

This separate seven-step fixture deducts mock inventory and then simulates
the reservation response being lost. Unlike the pre-mutation failure in
`--sequence`, a missing response here cannot safely trigger a retry. The
session marks that grant uncertain and refuses matching writes until the
session ends; no auto-retry or reconciliation is implemented. A permitted
read-only lookup does not clear uncertainty. An inventory read cannot prove
which individual action changed stock. The test harness sees mock state
only to check the fixture; the permission rule does not infer an outcome
from it. An independent grant remains usable.

This is a synchronous, in-memory synthetic example with full expected
inventory and ledger snapshots, not production authorization, persistent
recovery or a distributed exactly-once guarantee. The default and
`--sequence` fixtures are unchanged.

### Reconcile using a separate mock receipt source

```sh
python3 cli.py --reconciliation
```

A dedicated synthetic venue records an applied receipt when the mock
reservation changes inventory. If its immediate response is lost, the
separate session ledger still marks the grant uncertain and denies writes.
The session can ask the fixture's trusted service lookup for evidence; it
does not accept receipts from caller arguments and does not read current
inventory to infer success. Missing, malformed, mismatched or inconclusive
results leave uncertainty unchanged. Only an applied receipt matching the
approved case ID, event and exact seat count changes the grant from
uncertain to consumed. This changes only the ledger and never tries the
reservation again.

The nine-step sequence compares complete expected mock inventory, service
receipt and session ledger after each action. This is synchronous and
in-memory; the trusted lookup is a fixture dependency, not a credential,
authentication scheme or production delivery/reconciliation guarantee.

### Invalid fixture configuration and receipt outages

The shared-session constructor rejects duplicate case IDs (even identical
grants), malformed grant types, empty or non-string case IDs, unknown events
and seat counts outside the allowed integer range before any request runs.
It does not resolve conflicting grants by order. An empty grant set still
allows reads but denies reservations. A deliberately injected `TimeoutError`
in the trusted mock receipt lookup leaves the original grant uncertain and
blocks retry; only a later matching applied receipt consumes it. The unit
tests check nine invalid registry inputs and a timeout/recovery sequence with
unchanged inventory and receipt throughout reconciliation. The four CLI
fixtures remain unchanged. This is fixture-configuration validation and a
modeled timeout, not durable or distributed authorization.
