"""Build the withdrawal plan from the register, or check that the plan in the code is current.

  python tools/withdrawal_plan.py            # check: exit 1 if the plan is out of date
  python tools/withdrawal_plan.py --write    # rebuild services/consent/withdrawal_plan.json
  python tools/withdrawal_plan.py --show     # the plan, purpose by purpose, in plain text
  python tools/withdrawal_plan.py --show --language hi   # the same, with the Hindi text

What:        For every purpose that rests on consent, the plan lists what the person is told
             when she withdraws, what carries on because a law requires it, and every place
             where the processing must stop: a field in one of Fernleaf's stores, and each Data
             Processor that receives the data for that purpose. It also lists the purposes that
             cannot be withdrawn because they do not rest on consent (Section 7, or Section
             17(1)(a) for recovering overdue instalments), and the
             record of consent itself, which is kept as proof. The consent service and the stop
             worker both read the plan; it is packed with their code.
Why:         DPDP Act, Section 6(4): the person may withdraw at any time. Section 6(5): she
             bears the consequences, so she is told them. Section 6(6): processing then stops
             within a reasonable time, at Fernleaf and at its processors, unless a law
             requires it. Section 8(1): Fernleaf answers for its processors. Taking the plan
             from the register means a new processor or purpose cannot be added without the
             withdrawal reaching it.
Who runs it: An engineer, after every change to the register; GitHub Actions and the
             pre-commit hook run the check, so an out-of-date plan cannot be merged.
When:        Release 5 onwards.
Reads:       register/personal-data-register.yaml.
Writes:      With --write only: services/consent/withdrawal_plan.json.
Changes AWS: No. The plan reaches AWS when the consent stack is applied.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools import register  # noqa: E402

PLAN_FILE = ROOT / "services" / "consent" / "withdrawal_plan.json"


def build(reg: dict) -> dict:
    """The plan, from the register. Raises SystemExit naming the provision if the register is
    missing something the plan needs, so the gap is fixed in the register, not in code."""
    vendors = {v["id"]: v for v in reg["vendors"]}
    hours = reg.get("withdrawal", {}).get("stop_within_hours")
    if not hours or "fernleaf" not in hours or "processor" not in hours:
        raise SystemExit("[s.6(6)] The register has no withdrawal.stop_within_hours "
                         "(fernleaf and processor). Record the decision first.")
    plan = {"stop_within_hours": hours, "purposes": {}, "not_on_consent": {},
            "kept_as_proof": []}
    problems = []
    for cat in reg["data_categories"]:
        for p in cat["purposes"]:
            pid = p["id"]
            if p["legal_basis"] != "consent":
                plan["not_on_consent"][pid] = {"basis": p["legal_basis"],
                                               "confirmed": p.get("basis_confirmed", True)}
                continue
            if p.get("separate_choice") is False:
                plan["kept_as_proof"].append(pid)
                continue
            ow = p.get("on_withdrawal") or {}
            if not ow.get("consequence") or not ow.get("consequence_hi"):
                problems.append(f"[s.6(5)] Purpose '{pid}' does not say, in English and Hindi, "
                                "what changes for the person when she withdraws.")
            if ow.get("continues") and not ow.get("continues_hi"):
                problems.append(f"[s.6(6)] Purpose '{pid}': what continues by law has no "
                                "Hindi text.")
            targets = []
            sis = ow.get("set_in_store")
            if sis:
                targets.append({"id": sis["store"], "kind": "fernleaf",
                                "set": sis["fields"]})
            for vid in p.get("shared_with") or []:
                if vendors[vid]["role"] == "Data Processor":
                    targets.append({"id": vid, "kind": "processor"})
            plan["purposes"][pid] = {
                "purpose_id": pid,
                "category_id": cat["id"],
                "consequence": {"en": ow.get("consequence"), "hi": ow.get("consequence_hi")},
                "continues": ({"en": ow["continues"], "hi": ow["continues_hi"],
                               "confirmed": bool(ow.get("continues_confirmed"))}
                              if ow.get("continues") else None),
                "targets": targets,
                # Other Data Fiduciaries (such as a credit information company) are not
                # Fernleaf's processors: Section 6(6) does not reach them. Listed for the record.
                "other_fiduciaries": [v for v in p.get("shared_with") or []
                                      if vendors[v]["role"] != "Data Processor"],
            }
    if problems:
        raise SystemExit("\n".join(problems))
    return plan


def render(plan: dict) -> str:
    """The plan as the exact text kept in the code: sorted keys, two-space indent, UTF-8."""
    return json.dumps(plan, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def show(plan: dict, language: str = "en") -> None:
    """The plan as people review it: for each purpose, what she is told, what continues by
    law, and where processing stops, by when."""
    h = plan["stop_within_hours"]
    def hours(n):
        return f"{n} hour" + ("" if n == 1 else "s")
    print(f"Processing stops within {hours(h['fernleaf'])} inside Fernleaf and "
          f"{hours(h['processor'])} at a processor (Section 6(6)).\n")
    for pid, p in sorted(plan["purposes"].items()):
        print(pid)
        print(f"  She is told:        {p['consequence'][language]}")
        if p["continues"]:
            mark = "" if p["continues"]["confirmed"] else "  [General Counsel to confirm]"
            print(f"  Continues by law:   {p['continues'][language]}{mark}")
        stops = ", ".join(f"{t['id']} ({'Fernleaf' if t['kind'] == 'fernleaf' else 'processor'})"
                          for t in p["targets"]) or "none outside the ledger"
        print(f"  Stops at:           {stops}")
        if p["other_fiduciaries"]:
            print(f"  Not a processor:    {', '.join(p['other_fiduciaries'])} (its own "
                  "licence; Section 6(6) does not reach it)")
        print()
    for pid, b in sorted(plan["not_on_consent"].items()):
        mark = "" if b["confirmed"] else "  [General Counsel to confirm]"
        print(f"{pid}: Section {b['basis'][1:]}, not on consent; cannot be withdrawn{mark}")
    for pid in plan["kept_as_proof"]:
        print(f"{pid}: the record of consent itself; kept as proof")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="rebuild the plan file")
    ap.add_argument("--show", action="store_true", help="print the plan for review")
    ap.add_argument("--language", choices=["en", "hi"], default="en",
                    help="with --show: the language of what she is told")
    args = ap.parse_args(argv)
    if args.show:
        show(build(register.load()), args.language)
        return 0
    text = render(build(register.load()))
    if args.write:
        PLAN_FILE.write_text(text, encoding="utf-8")
        print(f"Written: {PLAN_FILE.relative_to(ROOT)}")
        return 0
    current = PLAN_FILE.read_text(encoding="utf-8") if PLAN_FILE.exists() else ""
    if current != text:
        print("FAIL [s.6(6)] services/consent/withdrawal_plan.json does not match the register. "
              "Run: python tools/withdrawal_plan.py --write")
        return 1
    plan = json.loads(text)
    n_targets = sum(len(p["targets"]) for p in plan["purposes"].values())
    n = len(plan["not_on_consent"])
    print(f"Withdrawal plan: PASS ({len(plan['purposes'])} purposes on consent, {n_targets} "
          f"places where processing stops, {n} purpose{'' if n == 1 else 's'} not on consent)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
