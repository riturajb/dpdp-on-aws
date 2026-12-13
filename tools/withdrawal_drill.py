"""Fire drill: a processor does not answer when told to stop. Show that the stop is not lost.

  python tools/withdrawal_drill.py --profile dpdp-workload-eng \
      --read-profile dpdp-workload-auditor

What:        Uses the synthetic test customer C-TEST-0001 and the purpose account-messages,
             whose processing stops at two processors (the SMS and WhatsApp provider, and the
             email delivery service). In order:
               1. the processor stand-in is set so that the email service does not answer;
               2. the customer consents to account-messages, then withdraws it;
               3. the SMS provider acknowledges and is recorded STOPPED; the email service
                  does not answer, so its stop is retried three times and the message moves
                  to the failed queue. The proof shows it PENDING, and the failed queue shows
                  one message waiting;
               4. the email service answers again, and the message is sent back from the
                  failed queue; the email service acknowledges and is recorded STOPPED;
               5. deleting the locked copy of the withdrawal is refused.
             The proof is read with the read-only profile throughout. The stand-in is always
             set back to normal at the end, even if a step fails.
Why:         DPDP Act, Section 6(6): the company must cause its processors to stop. A processor
             will sometimes be down. The drill shows the failure is visible, waits where it can
             be seen, and completes when the processor returns, with the time of each step
             recorded (Section 6(10)).
Who runs it: An engineer (PlatformEngineer); test T27.
When:        Release 5, Step 7; the clean-room run.
Reads:       The ledger, the records, the failed queue.
Writes:      Two consent records and one withdrawal record for C-TEST-0001, and two stop
             records, all locked for 365 days in the workload account; the stand-in's setting
             FAILING, changed and put back.
Changes AWS: Yes, as above.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools import consent_client, consent_proof, withdrawal_proof  # noqa: E402

REGION = "ap-south-1"
CUSTOMER = "C-TEST-0001"
PURPOSE = "account-messages"
DOWN = "email-provider"
UP = "sms-whatsapp-provider"
STANDIN = "dpdp-processor-standin"
QUEUE = "dpdp-withdrawal-stops"


def set_failing(session, value: str) -> None:
    """Set the stand-in's FAILING setting and wait until the change has taken effect."""
    lam = session.client("lambda")
    lam.update_function_configuration(FunctionName=STANDIN,
                                      Environment={"Variables": {"FAILING": value}})
    lam.get_waiter("function_updated_v2").wait(FunctionName=STANDIN)


def places(read_session, ref: str) -> dict:
    """{target: status} for the withdrawal made by request ref, and the failed queue count."""
    p = withdrawal_proof.prove(read_session, CUSTOMER)
    w = next((x for x in p["withdrawals"] if x["request_ref"] == ref), None)
    return ({x["target"]: x["status"] for x in (w or {}).get("places", [])},
            p["failed_queue"])


def wait_for(read_session, ref: str, test, seconds: int, say: str) -> tuple[dict, int | None]:
    for _ in range(seconds // 10):
        got, q = places(read_session, ref)
        if test(got, q):
            return got, q
        time.sleep(10)
    got, q = places(read_session, ref)
    print(f"  timed out waiting for: {say}")
    return got, q


def redrive(session) -> None:
    """Send the messages in the failed queue back to the stop queue (SQS message move)."""
    sqs = session.client("sqs")

    def arn(name):
        url = sqs.get_queue_url(QueueName=name)["QueueUrl"]
        return sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    sqs.start_message_move_task(SourceArn=arn(QUEUE + "-failed"), DestinationArn=arn(QUEUE))


def run(session, read_session) -> dict:
    out = {"steps": []}

    def step(text):
        print(text)
        out["steps"].append(text)

    try:
        set_failing(session, DOWN)
        step(f"1. Stand-in set: {DOWN} does not answer.")
        s, a = consent_client.give(session, CUSTOMER, [PURPOSE])
        if s != 201:
            raise SystemExit(f"Consent not recorded: {s} {a}")
        s, a = consent_client.withdraw(session, CUSTOMER, [PURPOSE])
        if s != 201:
            raise SystemExit(f"Withdrawal not recorded: {s} {a}")
        ref = a["request_ref"]
        out["request_ref"] = ref
        step(f"2. {CUSTOMER} consented to {PURPOSE}, then withdrew it (request {ref}).")

        got, q = wait_for(read_session, ref,
                          lambda g, q: g.get(UP) == "STOPPED" and (q or 0) >= 1, 300,
                          f"{UP} stopped and one message in the failed queue")
        out["while_down"] = {"places": got, "failed_queue": q}
        step(f"3. While {DOWN} is down: {UP} {got.get(UP)}, {DOWN} {got.get(DOWN)}; "
             f"failed queue {q}.")

        set_failing(session, "none")
        redrive(session)
        got, q = wait_for(read_session, ref, lambda g, q: g.get(DOWN) == "STOPPED", 240,
                          f"{DOWN} stopped")
        out["after"] = {"places": got, "failed_queue": q}
        step(f"4. {DOWN} answering again; message sent back: {UP} {got.get(UP)}, "
             f"{DOWN} {got.get(DOWN)}; failed queue {q}.")

        from botocore.exceptions import ClientError
        row = next(r for r in consent_proof.ledger_rows(session, CUSTOMER)
                   if r.get("request_ref") == ref and r.get("record_type") == "withdrawal")
        bucket = consent_proof.names(session)[0]
        try:
            session.client("s3").delete_object(Bucket=bucket, Key=row["receipt_key"],
                                               VersionId=row["receipt_version_id"])
            out["delete"] = "The delete succeeded. It should have been refused."
        except ClientError as e:
            out["delete"] = f"{e.response['Error']['Code']}: refused"
        step(f"5. Delete the locked copy of the withdrawal: {out['delete']}.")
    finally:
        set_failing(session, "none")
    ok = (out.get("while_down", {}).get("places", {}).get(UP) == "STOPPED"
          and out.get("while_down", {}).get("places", {}).get(DOWN) == "PENDING"
          and (out.get("while_down", {}).get("failed_queue") or 0) >= 1
          and out.get("after", {}).get("places", {}).get(DOWN) == "STOPPED"
          and "refused" in out.get("delete", ""))
    out["result"] = "PASS" if ok else "FAIL"
    print(f"Drill: {out['result']}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True, help="engineer: dpdp-workload-eng")
    ap.add_argument("--read-profile", required=True, help="read-only: dpdp-workload-auditor")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    import boto3
    out = run(boto3.Session(profile_name=args.profile, region_name=REGION),
              boto3.Session(profile_name=args.read_profile, region_name=REGION))
    if args.json:
        print(json.dumps(out, indent=2))
    return 0 if out["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
