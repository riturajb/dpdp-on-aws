"""T27: when a processor does not answer, the stop is held where it can be seen, completes when
the processor returns, and the withdrawal cannot be deleted.

Control:          DPDP-Act-S6(6), with Section 8(1) and Section 6(10)
What is checked:  The fire drill (tools/withdrawal_drill.py), for C-TEST-0001 (synthetic) and the
                  purpose account-messages, whose processing stops at two processors:
                    1. with the email service not answering, the SMS and WhatsApp provider is
                       STOPPED, the email service is PENDING, and the failed queue holds the
                       message, after three tries;
                    2. once the email service answers and the message is sent back, the email
                       service is STOPPED;
                    3. deleting the locked copy of the withdrawal is refused.
                  The proof is read with read-only access throughout.
Pass means:       A processor that is down delays the stop but does not lose it, and the delay
                  is visible to the company before the deadline passes.
Fail means:       A stop could fail silently, and processing continue at a processor.
Evidence stored:  The evidence bucket for the target account.
Who runs it:      The author or reader: pytest --live. Takes about five minutes.
When:             Release 5, Step 8; the clean-room run.
Changes AWS:      Yes: one consent and one withdrawal record for C-TEST-0001, two stop records,
                  all locked for 365 days; the processor stand-in's setting, changed and put
                  back; one evidence record.
"""
import pytest

from tools import withdrawal_drill

pytestmark = pytest.mark.live


def test_t27_processor_down(record, target_session, scan_session, published):
    out = withdrawal_drill.run(target_session, scan_session)
    response = " ".join(out["steps"]) + f" Request {out.get('request_ref')}."
    record("DPDP-Act-S6(6)", "t27-processor-down",
           "Withdraw while a processor is down; send the held stop again once it answers; try "
           "to delete the withdrawal", response, out["result"], session=target_session)
    assert out["result"] == "PASS", response
