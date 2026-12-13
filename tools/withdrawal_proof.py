"""Show, for one customer, each withdrawal and where the processing stopped, and when.

  python tools/withdrawal_proof.py --customer C-TEST-0001 --profile dpdp-workload-auditor
  python tools/withdrawal_proof.py --customer C-TEST-0001 --profile ... --compact
  python tools/withdrawal_proof.py --customer C-TEST-0001 --profile ... --json

What:        For each withdrawal in the customer's ledger, lists every place the withdrawal plan
             says the processing must stop (a field in Fernleaf's store; each Data Processor)
             and gives each one a status:
               STOPPED   a stop record exists, made before the time it was due
               LATE      a stop record exists, made after the time it was due
               PENDING   no stop record yet, and the time it is due has not passed
               OVERDUE   no stop record, and the time it was due has passed
             Every withdrawal and stop record is checked against its locked copy first (tools/
             consent_proof.py); an ALTERED or MISSING record is reported as such, whatever its
             time says. The tool also reports how many stop instructions are waiting in the
             failed queue, where a stop that failed three times is held.
Why:         DPDP Act, Section 6(6): processing stops within a reasonable time after a
             withdrawal, at the company and at its processors. Section 6(10) and Section 8(1):
             the company must be able to show that it did, for each place, with the time.
Who runs it: Anyone with read-only access (Auditor, profile dpdp-workload-auditor). Tests T26
             and T27 run it; the Privacy Lead runs it to answer a person or the Board.
When:        Release 5, Steps 6 and 7; whenever the company must show that a withdrawal took
             effect.
Reads:       The consent ledger, the records bucket, the notices bucket and the failed queue's
             message count.   Writes: nothing.
Changes AWS: No.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "services" / "consent"))

import consent_rules as rules  # noqa: E402

from tools import consent_proof  # noqa: E402

REGION = "ap-south-1"
FAILED_QUEUE = "dpdp-withdrawal-stops-failed"
PLAN = json.loads((ROOT / "services" / "consent" / "withdrawal_plan.json").read_text("utf-8"))
KINDS = {t["id"]: t["kind"] for p in PLAN["purposes"].values() for t in p["targets"]}


def timeline(proof: dict, now: str) -> list[dict]:
    """From the checked records of one customer, each withdrawal with the status of every place
    where its processing must stop. now: the current time in IST, ISO format."""
    recs = proof["records"]
    out = []
    for w in [r for r in recs if r["record_type"] == "withdrawal"]:
        ref, pid = w["request_ref"], w["purpose_id"]
        stops = {r.get("target"): r for r in recs
                 if r["record_type"] == "stop" and r.get("request_ref") == ref}
        # The places and deadlines come from the locked copy of the withdrawal itself: what
        # was due when she withdrew, even if the plan has changed since. The plan is used only
        # when the copy cannot be read (the record is then reported MISSING anyway).
        due_by = w.get("stop_by")
        if not isinstance(due_by, dict):
            purpose = PLAN["purposes"].get(pid)
            due_by = (rules.stop_deadlines(w["recorded_at"], purpose, PLAN["stop_within_hours"])
                      if purpose else {})
        rows = []
        for target, due in due_by.items():
            kind = KINDS.get(target, "processor")
            s = stops.get(target)
            if s is None:
                status = "OVERDUE" if now > due else "PENDING"
                rows.append({"target": target, "kind": kind, "status": status,
                             "due": due, "stopped_at": None})
                continue
            if s["status"] != "VERIFIED":
                status = s["status"]
            else:
                status = "STOPPED" if s["recorded_at"] <= due else "LATE"
            rows.append({"target": target, "kind": kind, "status": status,
                         "due": due, "stopped_at": s["recorded_at"], "outcome": s.get("outcome"),
                         "minutes": _minutes(w["recorded_at"], s["recorded_at"])})
        later = [r for r in recs if r["record_type"] == "consent" and r["purpose_id"] == pid
                 and r["recorded_at"] > w["recorded_at"]]
        out.append({"purpose_id": pid, "withdrawn_at": w["recorded_at"], "request_ref": ref,
                    "record": w["status"], "channel": w.get("channel"), "places": rows,
                    "consented_again_at": later[-1]["recorded_at"] if later else None})
    return out


def _minutes(a: str, b: str) -> float:
    return round((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60, 1)


def failed_waiting(session) -> int | None:
    """Messages in the failed queue: stops that failed three times and wait to be sent again."""
    try:
        sqs = session.client("sqs")
        url = sqs.get_queue_url(QueueName=FAILED_QUEUE)["QueueUrl"]
        attrs = sqs.get_queue_attributes(QueueUrl=url,
                                         AttributeNames=["ApproximateNumberOfMessages"])
        return int(attrs["Attributes"]["ApproximateNumberOfMessages"])
    except Exception:  # noqa: BLE001 - reported as unknown, never as zero
        return None


def prove(session, customer: str) -> dict:
    proof = consent_proof.verify(session, customer)
    items = timeline(proof, rules.now_ist())
    places = [p for w in items for p in w["places"]]
    bad = [p for p in places if p["status"] not in ("STOPPED", "PENDING")]
    pending = [p for p in places if p["status"] == "PENDING"]
    records_ok = all(w["record"] == "VERIFIED" for w in items)
    result = ("NO WITHDRAWALS" if not items else
              "PROBLEMS" if bad or not records_ok else
              "IN PROGRESS" if pending else "ALL STOPPED")
    return {"customer_id": customer, "withdrawals": items, "result": result,
            "failed_queue": failed_waiting(session)}


def print_full(p: dict) -> None:
    print(f"Withdrawals of {p['customer_id']} (synthetic data)\n")
    for w in p["withdrawals"]:
        print(f"{w['record']:<9} {w['withdrawn_at']}  withdrawal of {w['purpose_id']} "
              f"through {w['channel']}")
        if not w["places"]:
            print("          no place to stop: Fernleaf's systems check the ledger before "
                  "processing")
        for x in w["places"]:
            when = (f"stopped {x['stopped_at']} ({x['minutes']} min)" if x["stopped_at"]
                    else "not stopped yet")
            print(f"  {x['status']:<8} {x['target']:<24} {when}; due by {x['due']}")
        if w["consented_again_at"]:
            print(f"          consented again at {w['consented_again_at']}")
    q = p["failed_queue"]
    print(f"\nFailed queue: {'unknown' if q is None else q} waiting")
    print(f"Result: {p['result']}")


def print_compact(p: dict) -> None:
    """At most 46 characters a line, for the demonstration video."""
    print(f"Withdrawals of {p['customer_id']}")
    for w in p["withdrawals"][-3:]:
        print(f"{w['purpose_id'][:24]:<25}{w['withdrawn_at'][5:10]} {w['withdrawn_at'][11:16]}")
        for x in w["places"]:
            m = f"{x['minutes']} min" if x["stopped_at"] else "-"
            print(f"  {x['status']:<8}{x['target'][:22]:<23}{m}")
    q = p["failed_queue"]
    print(f"Failed queue: {'?' if q is None else q}   Result: {p['result']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--customer", required=True)
    ap.add_argument("--profile", required=True, help="read-only is enough: dpdp-workload-auditor")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--compact", action="store_true")
    args = ap.parse_args(argv)
    import boto3
    p = prove(boto3.Session(profile_name=args.profile, region_name=REGION), args.customer)
    if args.json:
        print(json.dumps(p, indent=2, default=str))
    elif args.compact:
        print_compact(p)
    else:
        print_full(p)
    return 0 if p["result"] in ("ALL STOPPED", "NO WITHDRAWALS") else 1


if __name__ == "__main__":
    sys.exit(main())
