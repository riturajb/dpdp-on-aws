"""The stop worker: after a withdrawal, stops the processing everywhere it happens, and records it.

What:        An AWS Lambda function fed by an SQS queue. Each message is one withdrawal of one
             purpose, announced by the consent service on the consent events bus. For every
             place where that purpose's processing happens (the withdrawal plan, built from the
             register), the worker:
               - inside Fernleaf: sets the field the plan names in the store, for example
                 marketing_opt_in to false in the customer's row, so Fernleaf's systems stop;
               - at a Data Processor: sends the instruction to stop and waits for its
                 acknowledgement (here, to a stand-in for the processors, services/
                 processor_standin; a company calls each processor's own interface);
             and keeps a stop record for each: a locked copy in the records bucket and a ledger
             row, with the time it stopped and the time by which it had to stop.
             A place already stopped for this withdrawal is skipped, so a message delivered
             twice, or sent again after a failure, does no harm. If any place fails, the
             message is returned to the queue and tried again; after three failures it moves to
             the failed queue, where it waits, visible, until someone sends it again.
Why:         DPDP Act, Section 6(6): after a withdrawal, the company must stop processing, and
             cause its Data Processors to stop, within a reasonable time, unless a law requires
             the processing. Section 8(1): it answers for its processors. Section 6(10): the
             records show when each stop happened, so the company can prove it.
Who runs it: AWS, for each message on the queue.
When:        Release 5 onwards. Deployed by terraform/modules/consent-service.
Reads:       The withdrawal plan packed with the code; the customer's ledger rows.
Writes:      The field named by the plan in the customer's row (UpdateItem on that field only);
             one locked copy and one ledger row per place stopped. Its role cannot change or
             delete a record, and can change no other field.
Changes AWS: Yes, as above.

What it logs: the message reference, the purpose, each place and its outcome. Never the
customer number.

Settings come from environment variables set by Terraform: RECORDS_BUCKET, LEDGER_TABLE,
CUSTOMERS_TABLE and STANDIN_FUNCTION.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import consent_rules as rules

# The withdrawal plan, packed next to this file in the Lambda package. In the repository it is
# kept once, in services/consent, and read from there.
_HERE = Path(__file__).parent
_PLAN_FILE = next(p for p in (_HERE / "withdrawal_plan.json",
                              _HERE.parent / "consent" / "withdrawal_plan.json") if p.exists())
PLAN = json.loads(_PLAN_FILE.read_text(encoding="utf-8"))
STORE_TABLES = {"customers-db": "CUSTOMERS_TABLE"}


class AwsStore:
    """The worker's access to AWS. The offline test (T25) uses a stand-in with the same
    methods, so the logic is tested without AWS."""

    def __init__(self):
        import boto3
        self.s3 = boto3.client("s3")
        self.ddb = boto3.client("dynamodb")
        self.lam = boto3.client("lambda")
        self.records = os.environ["RECORDS_BUCKET"]
        self.ledger = os.environ["LEDGER_TABLE"]

    def rows(self, customer: str) -> list[dict]:
        out, kw = [], {"TableName": self.ledger, "ConsistentRead": True,
                       "KeyConditionExpression": "customer_id = :c",
                       "ExpressionAttributeValues": {":c": {"S": customer}}}
        while True:
            page = self.ddb.query(**kw)
            out += [{k: v["S"] for k, v in item.items()} for item in page["Items"]]
            if "LastEvaluatedKey" not in page:
                return out
            kw["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    def set_fields(self, store: str, customer: str, fields: dict) -> str:
        """Set the plan's fields in the customer's row. The condition refuses to create a row
        for a customer who is not there: then there is nothing to stop in this store, and the
        record says so. Returns a short description for the record."""
        names = {f"#f{i}": k for i, k in enumerate(fields)}
        values = {f":v{i}": {"BOOL": bool(v)} for i, v in enumerate(fields.values())}
        sets = ", ".join(f"#f{i} = :v{i}" for i in range(len(fields)))
        try:
            self.ddb.update_item(
                TableName=os.environ[STORE_TABLES[store]],
                Key={"customer_id": {"S": customer}},
                UpdateExpression=f"SET {sets}",
                ExpressionAttributeNames=names, ExpressionAttributeValues=values,
                ConditionExpression="attribute_exists(customer_id)")
        except self.ddb.exceptions.ConditionalCheckFailedException:
            return f"no row in {store}; nothing to set"
        return ", ".join(f"{k}={str(v).lower()}" for k, v in fields.items())

    def tell_processor(self, vendor: str, instruction: dict) -> str:
        """Send the instruction to stop to a processor, and return its acknowledgement.
        Here the processors are played by one stand-in function; a company calls each
        processor's own interface, as its contract sets out."""
        resp = self.lam.invoke(FunctionName=os.environ["STANDIN_FUNCTION"],
                               Payload=json.dumps({"vendor": vendor, **instruction}).encode())
        answer = json.loads(resp["Payload"].read() or b"{}")
        if resp.get("FunctionError") or not answer.get("acknowledgement"):
            raise RuntimeError(f"{vendor} did not acknowledge")
        return answer["acknowledgement"]

    def put_receipt(self, key: str, body: bytes) -> str:
        resp = self.s3.put_object(Bucket=self.records, Key=key, Body=body,
                                  ContentType="application/json", ChecksumAlgorithm="SHA256")
        return resp["VersionId"]

    def put_ledger(self, item: dict) -> None:
        self.ddb.put_item(TableName=self.ledger, Item={k: {"S": str(v)} for k, v in item.items()},
                          ConditionExpression="attribute_not_exists(record_key)")


def _log(ref: str, purpose: str, target: str, outcome: str) -> None:
    print(json.dumps({"request_ref": ref, "purpose": purpose, "target": target,
                      "outcome": outcome}))


def stop_one(w: dict, store) -> list[str]:
    """Stop the processing of one withdrawal everywhere the plan names. w is the event detail:
    customer_id, purpose_id, request_ref, withdrawn_at and stop_by.

    Returns the targets that failed (empty when all stopped). A target stopped earlier for the
    same withdrawal is skipped."""
    purpose = PLAN["purposes"][w["purpose_id"]]
    done = {r["target"] for r in store.rows(w["customer_id"])
            if r.get("record_type") == "stop" and r.get("request_ref") == w["request_ref"]}
    failed = []
    for tgt in purpose["targets"]:
        if tgt["id"] in done:
            _log(w["request_ref"], w["purpose_id"], tgt["id"], "already stopped")
            continue
        try:
            if tgt["kind"] == "fernleaf":
                outcome = "set " + store.set_fields(tgt["id"], w["customer_id"], tgt["set"])
                reference = w["request_ref"]
            else:
                reference = store.tell_processor(tgt["id"], {
                    "instruction": "stop", "purpose_id": w["purpose_id"],
                    "customer_id": w["customer_id"], "reference": w["request_ref"]})
                outcome = "acknowledged"
        except Exception as e:  # noqa: BLE001 - one failed place must not stop the others
            _log(w["request_ref"], w["purpose_id"], tgt["id"], f"failed {type(e).__name__}")
            failed.append(tgt["id"])
            continue
        rec = rules.stop_record(w, tgt, outcome, reference, rules.now_ist())
        body, sha, key = rules.canonical(rec), rules.fingerprint(rec), rules.receipt_key(rec)
        version_id = store.put_receipt(key, body)
        store.put_ledger(rules.ledger_item(rec, key, version_id, sha))
        _log(w["request_ref"], w["purpose_id"], tgt["id"], outcome)
    return failed


def handle(event: dict, store) -> dict:
    """An SQS batch. Each message body is the EventBridge event; its detail is the withdrawal.
    A message whose stops did not all succeed is reported back, so SQS delivers it again
    (partial batch response); the others are deleted from the queue."""
    failures = []
    for msg in event.get("Records", []):
        try:
            w = json.loads(msg["body"])["detail"]
            if stop_one(w, store):
                failures.append({"itemIdentifier": msg["messageId"]})
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"message": msg.get("messageId"), "outcome": f"error {type(e).__name__}"}))
            failures.append({"itemIdentifier": msg["messageId"]})
    return {"batchItemFailures": failures}


_STORE = None


def lambda_handler(event, context):  # noqa: ARG001
    global _STORE
    if _STORE is None:
        _STORE = AwsStore()
    return handle(event, _STORE)
