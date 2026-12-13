"""T26: a withdrawal sent to the live service stops the processing everywhere, within the time
decided, and the company can show it with read-only access.

Control:          DPDP-Act-S6(6)
What is checked:  Against the services in the target account, for C-TEST-0001 (synthetic):
                    1. a withdrawal without an AWS signature is refused by API Gateway (403);
                    2. a withdrawal of a purpose processed under Section 7 is refused (400),
                       naming Section 6(4);
                    3. she consents to offers, and the campaign rule puts her on the list;
                    4. she withdraws offers through the signed API (201); the answer tells her
                       what changes;
                    5. within five minutes, the withdrawal proof (read-only) shows every place
                       in the plan STOPPED before its deadline: her marketing_opt_in field in
                       the customers table, and the SMS and WhatsApp provider;
                    6. the campaign rule now leaves her off the list;
                    7. her marketing_opt_in field reads false.
Pass means:       A withdrawal reaches every place the register names, in time, and is proved.
Fail means:       Processing could continue after a withdrawal, or the company could not show
                  that it stopped.
Evidence stored:  The evidence bucket for the target account.
Who runs it:      The author or reader: pytest --live. The proof is read with the Auditor profile
                  (read-only) in the workload account, PlatformEngineer in the sandbox.
When:             Release 5, Step 8; the clean-room run.
Changes AWS:      Yes: one consent and one withdrawal record for C-TEST-0001, two stop records,
                  all locked for 365 days; her marketing_opt_in set to false; one evidence
                  record. The notice is published first if it is not yet current.
"""
import time

import pytest

from tests.consent.live import CUSTOMER
from tools import consent_client, consent_proof, marketing_campaign, withdrawal_proof

pytestmark = pytest.mark.live

PURPOSE = "marketing-offers"


def _on_list(session) -> bool:
    row = session.resource("dynamodb").Table(marketing_campaign.CUSTOMERS).get_item(
        Key={"customer_id": CUSTOMER}, ConsistentRead=True).get("Item", {})
    return marketing_campaign.may_receive(row, consent_proof.ledger_rows(session, CUSTOMER)), row


def test_t26_withdrawal_stops_processing(record, target_session, scan_session, published):
    s1, a1 = consent_client.withdraw(target_session, CUSTOMER, [PURPOSE], sign=False)
    s2, a2 = consent_client.withdraw(target_session, CUSTOMER, ["complaint-handling"])
    s3, a3 = consent_client.give(target_session, CUSTOMER, [PURPOSE])
    on_before, _ = _on_list(target_session)
    s4, a4 = consent_client.withdraw(target_session, CUSTOMER, [PURPOSE])
    ref = a4.get("request_ref")
    told = (a4.get("withdrawn") or [{}])[0].get("consequence", "")

    places, result = {}, None
    for _ in range(30):                      # up to five minutes
        p = withdrawal_proof.prove(scan_session, CUSTOMER)
        w = next((x for x in p["withdrawals"] if x["request_ref"] == ref), None)
        if w:
            places = {x["target"]: x["status"] for x in w["places"]}
            if places and all(v == "STOPPED" for v in places.values()):
                result = "ALL STOPPED"
                break
        time.sleep(10)
    on_after, row = _on_list(target_session)

    ok = (s1 == 403
          and s2 == 400 and any(x.startswith("[s.6(4)]") for x in a2.get("refused", []))
          and s3 == 201 and on_before and s4 == 201 and told
          and result == "ALL STOPPED"
          and set(places) == {"customers-db", "sms-whatsapp-provider"}
          and not on_after and row.get("marketing_opt_in") is False)
    response = (f"unsigned: {s1}; Section 7 purpose: {s2} {(a2.get('refused') or [''])[0][:60]}; "
                f"consent: {s3}, on the list {on_before}; withdrawal: {s4}, told "
                f"'{told[:50]}'; places {places}; on the list after {on_after}; "
                f"marketing_opt_in {row.get('marketing_opt_in')}; request {ref}")
    record("DPDP-Act-S6(6)", "t26-withdrawal-stops-processing",
           "Withdraw consent to offers through the API and follow it to every place that "
           "processes it", response, "PASS" if ok else "FAIL", session=target_session)
    assert ok, response
