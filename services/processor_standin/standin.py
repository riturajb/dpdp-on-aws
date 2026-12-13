"""A stand-in for Fernleaf's Data Processors, so that a withdrawal can be followed to the end.

What:        An AWS Lambda function that answers as a processor would: it receives an
             instruction to stop processing one purpose for one customer, and returns an
             acknowledgement with its own reference. It keeps nothing. A processor named in the
             setting FAILING does not answer, as a processor whose system is down would not;
             the fire drill (tools/withdrawal_drill.py) uses this to show that a stop that
             fails is retried, then held in the failed queue, and never lost.
Why:         DPDP Act, Section 6(6): the company must cause its processors to stop. A real
             processor is a separate company with its own system and contract; this build has
             none, so one function plays all of them. A company calls each processor's own
             interface, or sends the instruction the way its contract sets out, and keeps the
             acknowledgement as this build does.
Who runs it: The stop worker (services/withdrawal/stop.py), for each processor of a purpose.
When:        Release 5 onwards. Deployed by terraform/modules/consent-service.
Reads:       Nothing.   Writes: nothing but one log line per instruction, with the processor
             and the reference only.
Changes AWS: No.

Settings: FAILING, a comma-separated list of processor ids that do not answer (empty by
default). Only the fire drill changes it, and puts it back.
"""
from __future__ import annotations

import hashlib
import json
import os


def handle(event: dict, failing: set[str]) -> dict:
    vendor = event.get("vendor", "")
    if event.get("instruction") != "stop" or not vendor:
        raise ValueError("not an instruction to stop")
    if vendor in failing:
        print(json.dumps({"vendor": vendor, "reference": event.get("reference"),
                          "outcome": "no answer (drill)"}))
        raise ConnectionError(f"{vendor} is not answering")
    # The acknowledgement: the processor's own reference for this instruction.
    ack = "ACK-" + hashlib.sha256(
        f"{vendor}|{event.get('reference')}|{event.get('purpose_id')}".encode()).hexdigest()[:12]
    print(json.dumps({"vendor": vendor, "reference": event.get("reference"),
                      "outcome": "acknowledged"}))
    return {"vendor": vendor, "acknowledgement": ack}


def lambda_handler(event, context):  # noqa: ARG001
    failing = {v.strip() for v in os.environ.get("FAILING", "").split(",") if v.strip()}
    return handle(event, failing)
