"""T25: after a withdrawal, processing stops everywhere the register says it happens, each stop
is recorded, and a stop that fails is retried, not lost.

Control:          DPDP-Act-S6(6), with Section 8(1)
What is checked:  The stop worker's own code (services/withdrawal/stop.py), with a stand-in for
                  AWS and for the processors:
                    1. a withdrawal of offers: the customer's marketing_opt_in becomes false,
                       the SMS and WhatsApp provider acknowledges, and one stop record is kept
                       for each, whose ledger fields match its locked copy;
                    2. the same message delivered again: nothing is done twice;
                    3. a withdrawal of account messages while the email service is down: the
                       SMS provider is stopped and recorded; the email service is not; the
                       message is handed back to the queue (partial batch response);
                    4. the same message once the email service answers: only the email
                       service is told, and recorded;
                  and the campaign rule (tools/marketing_campaign.py): a withdrawal in the
                  ledger takes a customer off the list even when her row still says yes; a
                  later consent puts her back; with no ledger record, her row decides (consent
                  given before the ledger, Section 5(2)).
Pass means:       Every place named in the register is told to stop, each stop can be proved,
                  and a failure is retried until it succeeds.
Fail means:       Processing could continue somewhere after a withdrawal without anyone seeing.
Evidence stored:  Locally (offline test, also run in GitHub Actions).
Who runs it:      Anyone, with no AWS access; also GitHub Actions on every pull request.
When:             Release 5, Steps 1 and 8; after every change to services/withdrawal.
Changes AWS:      No.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "consent"))
sys.path.insert(0, str(ROOT / "services" / "withdrawal"))
sys.path.insert(0, str(ROOT / "services" / "processor_standin"))

import consent_rules as rules  # noqa: E402
import stop  # noqa: E402

import standin  # noqa: E402  (services/processor_standin/standin.py)
from tools import marketing_campaign  # noqa: E402

CUSTOMER = "C-TEST-0001"


class Store:
    """Stands in for AWS (ledger, records bucket, customers table) and, through the real
    stand-in's code, for the processors."""

    def __init__(self):
        self.ledger, self.receipts = {}, {}
        self.customers = {CUSTOMER: {"customer_id": CUSTOMER, "marketing_opt_in": True}}
        self.failing: set[str] = set()
        self.told: list[str] = []

    def rows(self, customer):
        return [r for r in self.ledger.values() if r["customer_id"] == customer]

    def set_fields(self, store, customer, fields):
        assert store == "customers-db" and customer in self.customers
        self.customers[customer].update(fields)
        return ", ".join(f"{k}={str(v).lower()}" for k, v in fields.items())

    def tell_processor(self, vendor, instruction):
        self.told.append(vendor)
        return standin.handle({"vendor": vendor, **instruction}, self.failing)["acknowledgement"]

    def put_receipt(self, key, body):
        self.receipts[key] = body
        return f"v{len(self.receipts)}"

    def put_ledger(self, item):
        assert item["record_key"] not in self.ledger
        self.ledger[item["record_key"]] = item


def message(purpose: str, ref: str, mid: str) -> dict:
    """One SQS message as the stop worker receives it: the EventBridge event in its body."""
    at = rules.now_ist()
    p = stop.PLAN["purposes"][purpose]
    detail = {"customer_id": CUSTOMER, "purpose_id": purpose, "request_ref": ref,
              "withdrawn_at": at,
              "stop_by": rules.stop_deadlines(at, p, stop.PLAN["stop_within_hours"])}
    body = {"source": "fernleaf.consent", "detail-type": "Consent withdrawn", "detail": detail}
    return {"Records": [{"messageId": mid, "body": json.dumps(body)}]}


def stops(store, ref):
    return {r["target"]: r for r in store.rows(CUSTOMER)
            if r["record_type"] == "stop" and r["request_ref"] == ref}


def test_t25_stop_worker(record):
    store = Store()
    outcomes, ok = [], True

    # 1. Offers: Fernleaf's own flag, and one processor.
    m1 = message("marketing-offers", "w-offers", "m1")
    r1 = stop.handle(m1, store)
    s1 = stops(store, "w-offers")
    proved = all(
        all(str(row[f]) == str(json.loads(store.receipts[row["receipt_key"]])[f])
            for f in rules.STOP_MATCHED_FIELDS)
        and rules.fingerprint(json.loads(store.receipts[row["receipt_key"]]))
        == row["receipt_sha256"] for row in s1.values())
    good = (r1 == {"batchItemFailures": []}
            and set(s1) == {"customers-db", "sms-whatsapp-provider"}
            and store.customers[CUSTOMER]["marketing_opt_in"] is False
            and s1["sms-whatsapp-provider"]["outcome"] == "acknowledged" and proved)
    outcomes.append(f"offers: stopped at {sorted(s1)}, opt-in now "
                    f"{store.customers[CUSTOMER]['marketing_opt_in']}, records match {proved}")
    ok &= good

    # 2. Delivered again: nothing twice.
    n = (len(store.ledger), len(store.told))
    r2 = stop.handle(m1, store)
    good = r2 == {"batchItemFailures": []} and (len(store.ledger), len(store.told)) == n
    outcomes.append(f"same message again: {len(store.ledger) - n[0]} new records, "
                    f"{len(store.told) - n[1]} processors told again")
    ok &= good

    # 3. A processor is down.
    store.failing = {"email-provider"}
    m3 = message("account-messages", "w-messages", "m3")
    r3 = stop.handle(m3, store)
    s3 = stops(store, "w-messages")
    good = (r3 == {"batchItemFailures": [{"itemIdentifier": "m3"}]}
            and set(s3) == {"sms-whatsapp-provider"})
    outcomes.append(f"email service down: stopped at {sorted(s3)}, message handed back "
                    f"{bool(r3['batchItemFailures'])}")
    ok &= good

    # 4. It answers again: only the email service is told.
    store.failing = set()
    told_before = len(store.told)
    r4 = stop.handle(m3, store)
    s4 = stops(store, "w-messages")
    good = (r4 == {"batchItemFailures": []} and set(s4) == {"sms-whatsapp-provider",
                                                            "email-provider"}
            and store.told[told_before:] == ["email-provider"])
    outcomes.append(f"after it answers: stopped at {sorted(s4)}, told again "
                    f"{store.told[told_before:]}")
    ok &= good

    # The campaign rule.
    def row(kind, at):
        return {"record_type": kind, "purpose_id": "marketing-offers", "record_key": at}
    yes = {"marketing_opt_in": True}
    cases = [
        ("withdrawn, row still says yes", yes, [row("consent", "1"), row("withdrawal", "2")],
         False),
        ("consented again", yes, [row("consent", "1"), row("withdrawal", "2"),
                                  row("consent", "3")], True),
        ("no ledger record, row says yes", yes, [], True),
        ("no ledger record, row says no", {"marketing_opt_in": False}, [], False),
    ]
    for name, cust, rows, expect in cases:
        got = marketing_campaign.may_receive(cust, rows)
        outcomes.append(f"campaign, {name}: {'on' if got else 'off'} the list")
        ok &= got == expect

    response = "; ".join(outcomes)
    record("DPDP-Act-S6(6)", "t25-stop-worker",
           "Run the stop worker's code on withdrawals, a repeat and a processor that is down",
           response, "PASS" if ok else "FAIL", account="offline")
    assert ok, response
