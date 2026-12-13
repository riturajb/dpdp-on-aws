"""T23: a person can withdraw any consent, on any channel where consent is given, with nothing
asked of her; she is told what changes; and the withdrawal is recorded and announced.

Control:          DPDP-Act-S6(4)
What is checked:  The consent service's own code (services/consent/handler.py), with a stand-in
                  for AWS so that nothing leaves the laptop:
                    accepted   a withdrawal of offers through the app: one locked copy and one
                               ledger row, whose fingerprints match; one event for the stop
                               worker; the answer tells her what changes (in English and, when
                               asked, in Hindi) and names each place where processing stops,
                               with its deadline (1 hour inside Fernleaf, 24 hours at a
                               processor, as the register records)
                    accepted   the same through the website and at a branch; several purposes
                               in one request; a request carrying a reason, which is not kept
                    once only  a second withdrawal of the same purpose makes no new record, and
                               sends the event again
                    refused    a purpose processed under Section 7, which has no consent to
                               withdraw (the answer says so, and names Section 13); the
                               recovery of overdue instalments, under Section 17(1)(a); the record
                               of consent itself; a purpose Fernleaf does not ask consent for;
                               a channel where consent is not taken; a mobile number in place
                               of a customer number
                    state      consent, then withdrawal, then consent again: active again;
                               a consent and a withdrawal in the same second: withdrawn
                    order      a withdrawal sent within the same second as the consent before
                               it is recorded in a later second, so the ledger shows the order
                    language   a language the service does not offer is recorded as English
                    plan       the withdrawal plan in the code matches the register, and every
                               purpose on consent says what changes, in English and Hindi
Pass means:       Withdrawal is as open as consent, needs no reason or notice version, is
                  proved like a consent, and reaches the stop worker.
Fail means:       A withdrawal could be refused, lost, or made harder than consent, or the person
                  would not be told what it changes.
Evidence stored:  Locally (offline test, also run in GitHub Actions).
Who runs it:      Anyone, with no AWS access; also GitHub Actions on every pull request.
When:             Release 5, Steps 1 and 8; after every change to services/consent or the register.
Changes AWS:      No.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "consent"))

import consent_rules as rules  # noqa: E402
import handler  # noqa: E402

from tests.consent.test_t17_consent_rules import FakeStore, event  # noqa: E402
from tools import notice, register, withdrawal_plan  # noqa: E402

CUSTOMER = "C-TEST-0001"


class Store(FakeStore):
    """The Release 4 stand-in, with the two methods a withdrawal needs."""

    def __init__(self, built):
        super().__init__(built)
        self.events: list[dict] = []

    def rows(self, customer):
        return [r for r in self.ledger.values() if r["customer_id"] == customer]

    def emit(self, detail):
        self.events.append(detail)


def withdrawal(*purposes, **over):
    body = {"customer_id": CUSTOMER, "purposes": list(purposes), "channel": "app",
            "language": "en", "action": rules.WITHDRAWAL_ACTION}
    body.update(over)
    return body


def _hours(a: str, b: str) -> float:
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600


def test_t23_withdrawal_rules(record):
    store = Store(notice.build(register.load()))
    outcomes, ok = [], True

    # Accepted, through the app.
    resp = handler.handle(event("POST /withdrawals", withdrawal("marketing-offers"),
                                "w-app"), store)
    ans = json.loads(resp["body"])
    w = (ans.get("withdrawn") or [{}])[0]
    rows = store.rows(CUSTOMER)
    copy = json.loads(store.receipts.get(w.get("receipt_key", ""), b"{}"))
    deadlines = w.get("stop_by", {})
    good = (resp["statusCode"] == 201 and len(rows) == 1
            and rules.fingerprint(copy) == rows[0]["receipt_sha256"]
            and copy.get("record_type") == "withdrawal" and len(store.events) == 1
            and w.get("consequence", "").startswith("You stop receiving offers")
            and set(deadlines) == {"customers-db", "sms-whatsapp-provider"}
            and _hours(ans["recorded_at"], deadlines["customers-db"]) == 1
            and _hours(ans["recorded_at"], deadlines["sms-whatsapp-provider"]) == 24)
    outcomes.append(f"app: {resp['statusCode']}, told '{w.get('consequence', '')[:40]}', "
                    f"stop at {sorted(deadlines)}")
    ok &= good

    # Accepted on the website and at a branch, several purposes at once, a reason not kept,
    # and the answer in Hindi when asked.
    resp = handler.handle(event("POST /withdrawals",
                                withdrawal("credit-check", "fraud-detection", channel="web",
                                           reason="too many messages", language="hi"),
                                "w-web"), store)
    ans = json.loads(resp["body"])
    kept = b"".join(v for k, v in store.receipts.items() if "w-web" in k)
    hindi = all(any("ऀ" <= ch <= "ॿ" for ch in x["consequence"])
                for x in ans.get("withdrawn", []))
    good = (resp["statusCode"] == 201 and len(ans.get("withdrawn", [])) == 2
            and b"too many messages" not in kept and b"reason" not in kept and hindi)
    outcomes.append(f"web, two purposes, a reason, Hindi: {resp['statusCode']}, "
                    f"{len(ans.get('withdrawn', []))} recorded, reason kept "
                    f"{b'too many messages' in kept}, Hindi {hindi}")
    ok &= good
    resp = handler.handle(event("POST /withdrawals",
                                withdrawal("kyc-verification", channel="branch"), "w-branch"),
                          store)
    ans = json.loads(resp["body"])
    good = (resp["statusCode"] == 201
            and "anti-money-laundering" in (ans["withdrawn"][0].get("continues") or ""))
    outcomes.append(f"branch: {resp['statusCode']}, what continues by law told "
                    f"{bool(ans['withdrawn'][0].get('continues'))}")
    ok &= good

    # Once only: the same purpose again makes no record, and sends the event again.
    before = (len(store.receipts), len(store.events))
    resp = handler.handle(event("POST /withdrawals", withdrawal("marketing-offers"),
                                "w-again"), store)
    ans = json.loads(resp["body"])
    good = (resp["statusCode"] == 200 and len(store.receipts) == before[0]
            and len(store.events) == before[1] + 1
            and ans["already_withdrawn"][0]["request_ref"] == "w-app")
    outcomes.append(f"again: {resp['statusCode']}, new records "
                    f"{len(store.receipts) - before[0]}, event sent again "
                    f"{len(store.events) - before[1]}")
    ok &= good

    # Refused.
    refused_cases = [
        ("Section 7 purpose", withdrawal("complaint-handling"), "[s.6(4)]", "Section 13"),
        ("collections of an overdue loan", withdrawal("loan-collections"), "[s.6(4)]",
         "Section 17(1)(a)"),
        ("record of consent", withdrawal("consent-proof"), "[s.6(10)]", ""),
        ("not a consent purpose", withdrawal("sell-data-to-partners"), "[s.6(4)]", ""),
        ("channel without consent", withdrawal("marketing-offers", channel="call-centre"),
         "[s.6(4)]", ""),
        ("mobile number as customer", withdrawal("marketing-offers", customer_id="9876543210"),
         "[input]", ""),
    ]
    before = (len(store.receipts), len(store.events))
    for i, (name, body, tag, also) in enumerate(refused_cases):
        resp = handler.handle(event("POST /withdrawals", body, f"w-refused-{i}"), store)
        lines = json.loads(resp["body"]).get("refused", [])
        named = any(x.startswith(tag) and also in x for x in lines)
        outcomes.append(f"{name}: {resp['statusCode']} {tag if named else 'no ' + tag}")
        ok &= resp["statusCode"] == 400 and named
    ok &= (len(store.receipts), len(store.events)) == before

    # Order: a consent recorded this very second (the ledger row is put in directly), then a
    # withdrawal of the same purpose. The withdrawal must carry a later second.
    now = rules.now_ist()
    store.ledger[f"{now}#zzz#account-messages"] = {
        "customer_id": "C-TEST-0003", "record_type": "consent", "purpose_id": "account-messages",
        "recorded_at": now, "record_key": f"{now}#zzz#account-messages"}
    resp = handler.handle(event("POST /withdrawals",
                                withdrawal("account-messages", customer_id="C-TEST-0003",
                                           language="fr"), "w-fast"), store)
    ans = json.loads(resp["body"])
    copy = json.loads(store.receipts.get((ans.get("withdrawn") or [{}])[0].get("receipt_key", ""),
                                         b"{}"))
    later = resp["statusCode"] == 201 and ans["recorded_at"] > now
    in_order = rules.is_withdrawn(store.rows("C-TEST-0003"), "account-messages")
    outcomes.append(f"same second: recorded later {later}, withdrawn {in_order}, "
                    f"language kept '{copy.get('language')}'")
    ok &= later and in_order and copy.get("language") == "en"

    # State: consent, withdrawal, consent again.
    rows = [{"record_type": "consent", "purpose_id": "p", "record_key": "2026-12-01T10:00:00"},
            {"record_type": "withdrawal", "purpose_id": "p", "record_key": "2026-12-02T10:00:00"},
            {"record_type": "stop", "purpose_id": "p", "record_key": "2026-12-02T10:01:00"}]
    withdrawn = rules.is_withdrawn(rows, "p")
    rows.append({"record_type": "consent", "purpose_id": "p", "record_key": "2026-12-03T10:00:00"})
    again = not rules.is_withdrawn(rows, "p")
    tie = [{"record_type": "withdrawal", "purpose_id": "q", "recorded_at": "2026-12-04T10:00:00",
            "record_key": "2026-12-04T10:00:00#a#q"},
           {"record_type": "consent", "purpose_id": "q", "recorded_at": "2026-12-04T10:00:00",
            "record_key": "2026-12-04T10:00:00#b#q"}]
    tie_withdrawn = rules.is_withdrawn(tie, "q")
    outcomes.append(f"state: withdrawn {withdrawn}, active after a new consent {again}, "
                    f"same-second tie withdrawn {tie_withdrawn}")
    ok &= withdrawn and again and tie_withdrawn

    # The plan in the code is the register's, and complete.
    current = withdrawal_plan.main([]) == 0
    plan = withdrawal_plan.build(register.load())
    complete = all(p["consequence"]["en"] and p["consequence"]["hi"]
                   for p in plan["purposes"].values())
    outcomes.append(f"plan current {current}, every purpose tells the consequence {complete}")
    ok &= current and complete

    response = "; ".join(outcomes)
    record("DPDP-Act-S6(4)", "t23-withdrawal-rules",
           "Send valid, repeated and invalid withdrawals to the service's code; check the plan",
           response, "PASS" if ok else "FAIL", account="offline")
    assert ok, response
