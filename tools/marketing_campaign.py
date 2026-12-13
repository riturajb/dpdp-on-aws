"""Choose who receives a marketing offer, as Fernleaf's campaign system would: only people who
may receive one today.

  python tools/marketing_campaign.py --profile dpdp-workload-eng
  python tools/marketing_campaign.py --profile dpdp-workload-eng --customer C-TEST-0001

What:        Builds the list for an offer campaign (purpose marketing-offers). A customer is
             on the list only if:
               - her latest record for marketing-offers in the consent ledger is a consent; or
               - she has no record for it in the ledger, her row says marketing_opt_in is
                 true, and so her consent was given before the ledger existed (Section 5(2):
                 processing may continue until she withdraws).
             A withdrawal in the ledger always takes her off the list, whatever her row says.
             The tool prints how many are on the list, and with --customer whether that one
             customer is. It sends nothing and prints no personal data.
Why:         DPDP Act, Section 6(6): after a withdrawal, processing for that purpose stops. A
             campaign system that reads only a preference field in the customer table would keep
             messaging someone whose withdrawal had not yet reached that field. Checking the
             ledger, which records the withdrawal itself, closes that gap. Every system that
             processes for a purpose on consent should make the same check; this tool shows it
             for one.
Who runs it: An engineer (PlatformEngineer). Tests T25 (offline) and T26 (live) use its rule.
When:        Release 5, Step 6.
Reads:       The customers table and the consent ledger.   Writes: nothing.
Changes AWS: No.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "services" / "consent"))

import consent_rules as rules  # noqa: E402

from tools import consent_proof  # noqa: E402

REGION = "ap-south-1"
PURPOSE = "marketing-offers"
CUSTOMERS = "dpdp-customers"


def may_receive(customer_row: dict, ledger_rows: list[dict]) -> bool:
    """The rule, as a pure function: the ledger decides when it has a record; the customer's
    own field decides only when the ledger has none (consent given before the ledger)."""
    last = rules.state(ledger_rows).get(PURPOSE)
    if last is not None:
        return last.get("record_type") == "consent"
    return bool(customer_row.get("marketing_opt_in"))


def build_list(session) -> list[str]:
    """Customer numbers that may receive the offer today."""
    table = session.resource("dynamodb").Table(CUSTOMERS)
    out, kw = [], {"ProjectionExpression": "customer_id, marketing_opt_in, account_type"}
    while True:
        page = table.scan(**kw)
        for row in page["Items"]:
            if row.get("account_type") == "teen":
                continue   # no marketing to children's accounts (Section 9(3))
            if may_receive(row, consent_proof.ledger_rows(session, row["customer_id"])):
                out.append(row["customer_id"])
        if "LastEvaluatedKey" not in page:
            return out
        kw["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--customer", help="say whether this customer is on the list")
    args = ap.parse_args(argv)
    import boto3
    names = build_list(boto3.Session(profile_name=args.profile, region_name=REGION))
    print(f"Offer campaign: {len(names)} customers may receive it today.")
    if args.customer:
        on = args.customer in names
        print(f"{args.customer}: {'ON the list' if on else 'NOT on the list'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
