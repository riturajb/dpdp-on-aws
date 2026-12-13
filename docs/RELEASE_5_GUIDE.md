# DPDP in Practice: Release 5 Guide

**Release 5: Withdrawal.**

Edition for Release 5 (`v0.6.0`). Start this guide only when the **Release 4 Guide** is complete: the consent service in your workload account, the notice published, and the Release 4 tests passing. The commands follow the same layout as the other guides: one command per grey box, numbered in order, and a backslash `\` where a command continues on the next line. Account ids are read from your AWS sign-in; you never type one.

Release 4 recorded each consent and proved it. Release 5 deals with the moment a person changes her mind:

- **Withdrawing is as easy as consenting.** The app's withdrawal takes no more taps than its consent did, needs nothing typed, and asks for no reason. A browser test walks both journeys and counts every step, and is shown to fail on a design that hides withdrawal behind a form.
- **She is told what changes.** Each withdrawal answers with what changes for her, and what carries on because a law requires it, in English or Hindi. The wording comes from the register.
- **Processing stops everywhere it happens.** Each withdrawal is announced on an event bus. A stop worker sets the field Fernleaf's own systems read, and tells every Data Processor of that purpose to stop, keeping each acknowledgement. Every stop is recorded, with the time it happened and the time it was due.
- **A stop that fails is not lost.** If a processor does not answer, the stop is tried again; after three tries it waits in a failed queue, visible, until it is sent again. A fire drill shows it.
- **The company can show all of it** with read-only access: the withdrawal, each place it reached, and when.
- **Collections rest on the loan agreement, not on consent.** Recovering an overdue instalment moves to Section 17(1)(a): see "What changes from Release 4".

Start every working session with these two commands:

```bash
cd ~/work/dpdp-on-aws && source .venv/bin/activate
```
```bash
aws sso login --sso-session dpdp
```

## What Release 5 proves

| DPDP provision | What the system does | Test |
|---|---|---|
| Section 6(4), with Rule 3(c)(i) | A person can withdraw any consent at any time, on every channel where consent is taken, with no reason and no notice version asked for; in the app, withdrawing takes no more steps than consenting did | T23, T24 |
| Section 6(5) | Withdrawal does not undo what was lawfully done before; the person is told what changes for her, and what continues because a law requires it | T23 |
| Section 6(6) | Processing stops within the time Fernleaf decided: 1 hour inside Fernleaf, 24 hours at a processor. Each processor is told and acknowledges; a stop that fails is retried, held where it can be seen, and completed | T25, T26, T27 |
| Section 8(1) | Fernleaf answers for its processors: every Data Processor of a purpose is told to stop, taken from the register, so a new processor cannot be left out | T23, T25 |
| Section 6(10) | Each withdrawal and each stop is kept as a locked copy and a ledger row, like a consent, and proved with read-only access | T26, T27 |
| Section 17(1)(a), with Section 5(1) | Recovering overdue instalments rests on enforcing the claim under the loan agreement, not on consent: the notice says so instead of asking, and a withdrawal of it is refused with the reason | T16, T23 |

Section 6(4) says the ease of withdrawing must be "comparable to the ease with which such consent was given". Section 6(6) says that on withdrawal the company must, "within a reasonable time", stop processing and cause its processors to stop, unless a law requires or authorises the processing. The Act does not say what a reasonable time is: the hours in this build are Fernleaf's recorded decision.

## What changes from Release 4

Release 4 listed `loan-collections` as a consent choice. Withdrawal makes the question of its legal basis concrete. If collections rested on consent, a borrower could refuse it when taking the loan, and Fernleaf could not refuse her the loan for that (Section 6(1): consent must be unconditional); and by withdrawing it later she could stop the calls about instalments she owes. No lender works that way, and the law does not require it.

Recovering an instalment that is overdue enforces Fernleaf's claim under the loan agreement. Section 17(1)(a) says that Chapter II of the Act, which includes consent and withdrawal, does not apply where processing "is necessary for enforcing any legal right or claim". Two duties still apply: Fernleaf answers for its processors, here the collections call centre (Section 8(1)), and must keep the data secure (Section 8(5)). How recovery is done is governed by the RBI directions on recovery of loans and recovery agents, which apply from 1 January 2027: calls and visits between 8 am and 7 pm unless the borrower asks for another time, recovery calls recorded, and no talk of the debt with her family, friends or colleagues.

So, in this release:

- `loan-collections` rests on Section 17(1)(a), for instalments that are overdue. The notice describes it under "What we use without asking for your consent", and no longer asks for it. The notice has a new version, `N-2cdc700f55dc`, with seven choices instead of eight.
- A withdrawal of `loan-collections` is refused with the reason. The answer tells her she can ask to be contacted at another time or on another channel, and how to raise a grievance.
- Reminders before the due date are part of `account-messages`, which rests on consent and can be withdrawn.
- The Act does not say whether Section 17(1)(a) reaches recovery before a claim is filed in a court. The register marks the basis `[General Counsel to confirm]`, and the narrow reading applies meanwhile: only the data recovery needs, and no more contact than it needs.
- Earlier consents to `loan-collections` stay in the ledger as a record of what happened. Nothing relies on them.

## How it works

```
 app (here: tools/consent_client.py, or app-standin/ in a browser for T24)
   |  POST /withdrawals  (signed; no reason, no notice version)
   v
 consent service (Release 4 Lambda): checks it, records it, answers what changes
   |   +--> withdrawals/<customer>/...   locked copy      +--> ledger row
   v
 event bus dpdp-consent-events --rule--> queue dpdp-withdrawal-stops
                                            |  (3 tries)  --> dpdp-withdrawal-stops-failed
                                            v
                         stop worker (Lambda services/withdrawal)
                           |-- customers table: marketing_opt_in = false   (inside Fernleaf)
                           |-- each Data Processor: "stop" --> acknowledgement
                           |     (played here by dpdp-processor-standin)
                           +-- stops/<customer>/... locked copy + ledger row, one per place
```

| Part | Where | What it does |
|---|---|---|
| Withdrawal plan | `tools/withdrawal_plan.py`, written to `services/consent/withdrawal_plan.json` | Built from the register: for each purpose on consent, what she is told, what continues by law, and every place its processing must stop. A check fails if the plan in the code differs from the register |
| Withdrawal route | `services/consent/handler.py` and `consent_rules.py` | `POST /withdrawals`. Refuses only what cannot be a withdrawal: a purpose that does not rest on consent (Section 7, or Section 17(1)(a) for collections), the record of consent itself, a channel where consent is not taken. A second withdrawal of the same purpose makes no new record |
| Stop worker | `services/withdrawal/stop.py`, deployed by `terraform/modules/consent-service` | Stops the processing at each place in the plan and records it. Skips any place already stopped, so a repeated message does no harm |
| Processor stand-in | `services/processor_standin/standin.py` | Answers for the processors with an acknowledgement. Can be told not to answer, for the drill |
| Campaign rule | `tools/marketing_campaign.py` | Who may receive an offer today: the ledger decides; a withdrawal always wins |
| Proof | `tools/withdrawal_proof.py` | For one customer, each withdrawal and each place: STOPPED, LATE, PENDING or OVERDUE. Read-only |
| Fire drill | `tools/withdrawal_drill.py` | A processor that does not answer; the stop held, then completed |
| App stand-in | `app-standin/index.html` | The consent and withdrawal screens, opened in a real browser by T24 |

Why the campaign reads the ledger: a system that reads only `marketing_opt_in` would keep sending offers in the minutes between a withdrawal and the stop worker setting that field, and for ever if the worker failed. The ledger records the withdrawal itself, at the moment she makes it.

## What Release 5 adds

| Item | Value |
|---|---|
| Changed stacks | `terraform/live/workload/consent` and `terraform/live/sandbox/consent`, from the module `terraform/modules/consent-service`: one event bus and rule, two queues, two functions with their roles and log groups, and a fourth API route |
| Function code | `services/withdrawal/stop.py`, `services/processor_standin/standin.py`; the consent service gains `POST /withdrawals` |
| Tools | `tools/withdrawal_plan.py`, `tools/withdrawal_proof.py`, `tools/withdrawal_drill.py`, `tools/marketing_campaign.py`; `tools/consent_client.py withdraw`; `tools/consent_proof.py` also proves withdrawals and stops |
| Register | The time within which processing stops; for each purpose on consent, what she is told and what continues by law; two new stores, the stop queue and the failed queue; `loan-collections` moved from consent to Section 17(1)(a) |
| Notice | A new version, `N-2cdc700f55dc`: seven choices; collections described as processed without consent |
| App stand-in | `app-standin/index.html`, for the browser test |
| Tests | T23 to T25 offline, T26 and T27 live; 34 in total: 12 offline, 22 live |
| New package | `playwright`, with its browser, for T24 |
| Who applies the stack | `BreakGlassAdmin` (`dpdp-workload-admin`), as in Release 4: the stack creates IAM roles |
| New settings | None |
| Cost | A few cents a month at this size: EventBridge, SQS and Lambda are charged per request |

---

## Step 1. Take Release 5

1. Bring the new code into your copy. If you made your own copy on GitHub (setup guide, Part 1.4), use `git pull upstream main` instead.
   ```bash
   git pull
   ```
2. Install the Python packages. `playwright` is new.
   ```bash
   pip install -r requirements.txt
   ```
3. Install the browser that test T24 drives. It downloads Chromium once, about 150 MB, into your home folder.
   ```bash
   python -m playwright install chromium
   ```
   If the test later reports missing system libraries, run `python -m playwright install-deps chromium` once; it uses `sudo`.
4. Check the register. It must end with `Result: PASS (0 failures, 7 warnings to review)`.
   ```bash
   python tools/register_check.py | tail -1
   ```
5. Check the changed notice. It must print `Notice N-2cdc700f55dc: 7 choices, 2 not on consent, languages en, hi` and `Result: PASS`.
   ```bash
   python tools/notice.py check
   ```
6. Check that the withdrawal plan in the code matches the register. It must print `Withdrawal plan: PASS (8 purposes on consent, 7 places where processing stops, 2 purposes not on consent)`.
   ```bash
   python tools/withdrawal_plan.py
   ```
7. Run the offline tests. They must report `12 passed, 22 skipped`.
   ```bash
   python -m pytest
   ```

---

## Step 2. Read the withdrawal plan

**Why:** The plan is what a withdrawal does. It decides what the person is told, and where Fernleaf must stop. It is built from the register, so it is reviewed there, by the people who own each decision.

```bash
python tools/withdrawal_plan.py --show
```

For each of the eight purposes on consent, it prints three lines:

- **She is told:** what changes for her. Section 6(5) says she bears the consequences of withdrawing, so she must know them.
- **Continues by law:** what carries on because another law requires it, for example KYC records kept under the anti-money-laundering rules. Each is marked `[General Counsel to confirm]` until General Counsel has confirmed the law named. This is the exception in Section 6(6).
- **Stops at:** each place where processing must stop. `customers-db (Fernleaf)` is a field Fernleaf's own systems read; each `(processor)` is a Data Processor from the register's vendor list.

Read four things in it:

- **Purposes with nowhere to stop.** `credit-check`, `fraud-detection` and `loan-assessment` stop only inside Fernleaf: no processor receives their data, and Fernleaf's systems read the ledger before processing.
- **Not a processor.** The credit information company receives data under its own licence. It is a Data Fiduciary, not Fernleaf's processor, so Section 6(6) does not reach it, and it is listed for the record only.
- **What cannot be withdrawn.** Complaint handling rests on Section 7(a), and recovering overdue instalments on Section 17(1)(a), not on consent. A withdrawal of either is refused with the reason, and the person is told how to raise a grievance; for collections, also that she can ask to be contacted at another time.
- **The record of consent.** The record of her own notices and choices is kept as proof, including the proof of this withdrawal.

The same plan, with what she is told in Hindi:

```bash
python tools/withdrawal_plan.py --show --language hi
```

To change what a withdrawal does, change the register, then rebuild the plan:

```bash
python tools/withdrawal_plan.py --write
```

---

## Step 3. Deploy the withdrawal parts, and publish the changed notice

**Why:** The stop worker, the queues and the stand-in are part of the consent stack, so one apply brings the whole service up to date. The stack creates IAM roles, so it is applied as `BreakGlassAdmin`, as in Release 4. The notice changed ("What changes from Release 4"), so it is published, and given to the customers who had the earlier one.

1. Plan and check. It must show `Plan: 17 to add, 3 to change, 0 to destroy.` and end with `PASS: the plan meets every rule.` The three changes are the consent function, its role and its policy: the function gains the withdrawal route, may read the ledger and may announce a withdrawal. Nothing may be destroyed.
   ```bash
   scripts/plan_check.sh terraform/live/workload/consent
   ```
2. Apply it. It must end with `Apply complete! Resources: 17 added, 3 changed, 0 destroyed.` and print seven outputs, three of them new: `event_bus`, `failed_queue` and `stop_queue`.
   ```bash
   scripts/plan_check.sh terraform/live/workload/consent --apply
   ```
3. Check the register against the account. The two queues are new stores, tagged as personal: it must end with `Result: PASS`.
   ```bash
   python tools/register_check.py --live --profile dpdp-workload-eng | tail -1
   ```
4. Publish the changed notice. It must print `Notice N-2cdc700f55dc published and made current.` From now on, a consent must cite this version.
   ```bash
   python tools/notice.py publish --profile dpdp-workload-eng
   ```
5. Give it to the customers who had the earlier notice, as in Release 4, Step 7. It takes about a minute. `Deliveries recorded in this run` must show the number that was waiting, and `Still waiting` must show `0`. No message is sent to anyone.
   ```bash
   python tools/old_consents.py --profile dpdp-workload-eng --send
   ```

The stop worker may change one field in the customers table, `marketing_opt_in`, and nothing else: its role's policy names the field. It may add records, never change or delete them.

---

## Step 4. Check that withdrawing is as easy as consenting

**Why:** Section 6(4) compares two journeys. The only way to compare them is to walk both. Test T24 opens the app stand-in in a real browser, walks the consent and the withdrawal from the home screen, and counts every tap and every character typed. It then walks a second design, with a form, a reason and an "are you sure" screen, and must judge it not easy. A check that cannot fail proves nothing.

1. Run the test:
   ```bash
   python -m pytest tests/withdrawal/test_t24_withdrawal_ease.py -v
   ```
   It must end with `1 passed`.
2. Read what it measured:
   ```bash
   ls -t evidence/local/*/"DPDP-Act-S6(4)"/t24-*.json | head -1 | xargs cat
   ```
   The `response` line must read: `shipped design: consent 3 taps, withdrawal 3 taps and 0 characters typed, request passes, consequence shown True; hard design: withdrawal 7 taps and 23 characters typed, judged not easy`.

The four rules: no more taps than the consent; nothing typed; the request the app sends passes the service's own check; and she is told what changes, on the same screen. Counting taps measures ease; it is not the whole of it. People still review every withdrawal screen: where the link sits, its wording, and whether it can be found ("Beyond the code").

---

## Step 5. Withdraw, and see what is refused

**Why:** A withdrawal needs almost nothing to be accepted, and the few refusals each name a reason. `tools/consent_client.py` plays the app, signed with your engineer profile.

1. Consent to offers first, so there is something to withdraw. It must print `HTTP 201` and `RECORDED marketing-offers`.
   ```bash
   python tools/consent_client.py give --customer C-TEST-0001 \
     --purpose marketing-offers --profile dpdp-workload-eng
   ```
2. Check that the campaign would send her an offer today. It must print `C-TEST-0001: ON the list`.
   ```bash
   python tools/marketing_campaign.py --profile dpdp-workload-eng --customer C-TEST-0001
   ```
3. A withdrawal nobody signed. It must print `HTTP 403`: API Gateway refuses it before it reaches the service.
   ```bash
   python tools/consent_client.py withdraw --customer C-TEST-0001 \
     --purpose marketing-offers --unsigned --profile dpdp-workload-eng
   ```
4. A purpose that does not rest on consent. It must print `HTTP 400` and `REFUSED [s.6(4)] Purpose 'complaint-handling' is processed under Section 7(a), not on consent`, and name Section 13.
   ```bash
   python tools/consent_client.py withdraw --customer C-TEST-0001 \
     --purpose complaint-handling --profile dpdp-workload-eng
   ```
5. Collections. It must print `HTTP 400` and `REFUSED [s.6(4)] Purpose 'loan-collections' is processed under Section 17(1)(a) (recovering amounts overdue under the loan agreement), not on consent`, with the RBI rules on recovery and Section 13 named.
   ```bash
   python tools/consent_client.py withdraw --customer C-TEST-0001 \
     --purpose loan-collections --profile dpdp-workload-eng
   ```
6. The withdrawal. It must print `HTTP 201`, `WITHDRAWN marketing-offers` with its locked copy under `withdrawals/C-TEST-0001/`, the line `told: You stop receiving offers. Your loans and wallet are not affected.`, and two `stop at` lines: `customers-db` within an hour and `sms-whatsapp-provider` within 24 hours.
   ```bash
   python tools/consent_client.py withdraw --customer C-TEST-0001 \
     --purpose marketing-offers --profile dpdp-workload-eng
   ```
7. The same withdrawal again. It must print `HTTP 200` and `ALREADY marketing-offers withdrawn at ...` with the time of item 6: no second record is made.
   ```bash
   python tools/consent_client.py withdraw --customer C-TEST-0001 \
     --purpose marketing-offers --profile dpdp-workload-eng
   ```

A withdrawal may name several purposes at once. That is the opposite of consent: consent bundled into one choice is refused (Section 6(1)), while withdrawing everything in one step is as easy as it should be.

---

## Step 6. Follow the withdrawal

**Why:** A withdrawal is only complete when every place that processes the data has stopped. The proof shows each place, when it stopped, and when it was due. It runs with the `Auditor` profile, which can read and change nothing.

1. Wait one minute, then read the proof. The withdrawal of `marketing-offers` must show `STOPPED` for `customers-db` and for `sms-whatsapp-provider`, each with the minutes it took, and the result must be `ALL STOPPED`. The failed queue must show `0 waiting`.
   ```bash
   python tools/withdrawal_proof.py --customer C-TEST-0001 --profile dpdp-workload-auditor
   ```
   If a place shows `PENDING`, wait another minute and run it again. `PENDING` means not stopped yet, with time left before it is due.
2. The campaign again. It must print `C-TEST-0001: NOT on the list`.
   ```bash
   python tools/marketing_campaign.py --profile dpdp-workload-eng --customer C-TEST-0001
   ```
3. The consent proof now includes the withdrawal and the two stops, each checked against its locked copy. The newest lines must be `VERIFIED ... withdrawal of marketing-offers` and two `VERIFIED ... stopped: marketing-offers at ...`, and it must end with `Result: VERIFIED`.
   ```bash
   python tools/consent_proof.py --customer C-TEST-0001 --profile dpdp-workload-auditor | tail -12
   ```

If she consents to offers again later, the new consent is the latest record, and the campaign puts her back on the list. Her earlier withdrawal stays in the ledger, locked, as a record of what happened.

---

## Step 7. Fire drill: a processor does not answer

**Why:** Processors are other companies, and their systems go down. Section 6(6) still requires the company to make them stop. The drill shows what happens when one does not answer: the stop is not lost, it is held where it can be seen before its deadline, and it completes when the processor returns. It takes about five minutes.

```bash
python tools/withdrawal_drill.py --profile dpdp-workload-eng \
  --read-profile dpdp-workload-auditor
```

It prints five numbered lines and must end with `Drill: PASS`:

1. `Stand-in set: email-provider does not answer.`
2. `C-TEST-0001 consented to account-messages, then withdrew it`, with the request reference.
3. `While email-provider is down: sms-whatsapp-provider STOPPED, email-provider PENDING; failed queue 1.` The worker tried three times, a minute apart; the message then moved to the failed queue.
4. `email-provider answering again; message sent back: sms-whatsapp-provider STOPPED, email-provider STOPPED; failed queue 0.` Only the email service was told again: the SMS provider had already stopped.
5. `Delete the locked copy of the withdrawal: AccessDenied: refused.`

The stand-in is set back to normal at the end, even if a step fails. In a company, a message in the failed queue raises an alert to the team on call, and someone sends it back once the processor is reachable; this build shows the queue's count in the proof instead.

---

## Step 8. Run the tests and check the evidence

Tests T9 to T11 of Release 2 need the planted problems of Release 2, so they are planted for the run and removed after it.

1. Offline tests. They must report `12 passed, 22 skipped`.
   ```bash
   python -m pytest
   ```
2. Plant the Release 2 problems:
   ```bash
   python tools/plant_findings.py --profile dpdp-workload-eng
   ```
3. All tests, including those against AWS. They take 15 to 30 minutes: T14 waits for AWS Config, T18 for the API's access log, T26 for the stop worker, and T27 runs the drill of Step 7. They must report `34 passed`.
   ```bash
   python -m pytest --live -v
   ```
4. Remove the Release 2 problems again:
   ```bash
   python tools/plant_findings.py --profile dpdp-workload-eng --remove
   ```

The five new tests:

| Test | Control | Account and role | What it checks | Pass means |
|---|---|---|---|---|
| T23 | DPDP-Act-S6(4) | none (offline) | The service's code with withdrawals through the app, the website and a branch, several purposes at once, a reason, a repeat, a withdrawal in the same second as the consent, and six that cannot be accepted, collections among them; the plan against the register | Accepted with what changes told and each deadline set; a reason never kept; a repeat makes no record; each refusal names its provision |
| T24 | DPDP-Act-S6(4), Rule 3(c)(i) | none (offline, real browser) | The consent and withdrawal journeys in the app stand-in, and a hard design | Withdrawal in no more taps than consent, nothing typed, the consequence shown; the hard design judged not easy |
| T25 | DPDP-Act-S6(6) | none (offline) | The stop worker's code: a withdrawal, a repeat, a processor that is down, then back | Every place stopped and recorded once; the failure handed back and completed; a withdrawal always takes her off the campaign |
| T26 | DPDP-Act-S6(6) | workload, PlatformEngineer and Auditor | An unsigned and a Section 7 withdrawal; a consent, then a withdrawal, followed to the end | 403, 400; on the list, then every place STOPPED in time, off the list, and `marketing_opt_in` false |
| T27 | DPDP-Act-S6(6), Section 8(1), Section 6(10) | workload, PlatformEngineer and Auditor | The fire drill of Step 7 | PENDING while the processor is down, the message held, then STOPPED; the delete refused |

5. Load your settings into the terminal:
   ```bash
   set -a; source config/local.env; set +a
   ```
6. List today's evidence records of the new live tests. At least one record must be listed for each of T26 and T27.
   ```bash
   aws s3 ls "s3://$DPDP_EVIDENCE_LIVE_BUCKET/dpdp-workload/$(date +%Y-%m-%d)/" \
     --recursive --profile dpdp-logarchive-auditor | grep -E "t26-|t27-"
   ```

---

## What stays

Everything stays, as in Release 4. The withdrawal and stop records are locked for 365 days in compliance mode, in the same bucket as the consents. Each test run adds a few records for `C-TEST-0001`, and sets its `marketing_opt_in` to false; all are synthetic. The queues hold nothing once the stops are done. To remove the service, follow "What stays" in the Release 4 Guide: the new parts are removed with it.

---

## Beyond the code

The code makes a withdrawal reach every place the register names. Whether the register names every place, whether the processors really stop, and whether the withdrawal screen can be found, are shown by people.

**1. The decisions management takes**

- **The reasonable time.** How quickly processing stops inside the company, and at each processor. Here: 1 hour and 24 hours, decided by the Privacy Lead with the CISO's agreement, and written into each processor's contract. A company sets its own, by what its systems can do and what a person would expect.
- **What she is told, and in which languages.** The Privacy Lead writes it; General Counsel agrees. It must be true: if withdrawing closes her wallet, it says so.
- **What continues by law.** For each purpose, General Counsel names the law that requires processing to continue, if any, and how far. The register marks each one unconfirmed until that is done. Every line of this kind is an exception to Section 6(6), and is read narrowly.
- **Erasure after withdrawal.** Section 8(7) requires erasure when consent is withdrawn, unless the law requires the data to be kept. This build stops the processing; erasing the data, and sealing what must be kept, is Release 8.
- **Collections.** General Counsel confirms that recovering overdue instalments rests on Section 17(1)(a), and how far it reaches before a claim is filed. The collections policy sets what is necessary: which data, which channels, how often.
- **Whom to tell outside the company.** Section 6(6) reaches Data Processors. Another Data Fiduciary that received the data, such as a credit information company, is not Fernleaf's processor; whether and how to tell it is a decision for General Counsel.

**2. Owners**

| Activity | Privacy Lead | General Counsel | CISO | CTO | Business owner | Procurement | Internal audit |
|---|---|---|---|---|---|---|---|
| Withdrawal journeys on every channel, as easy as consent | A | C | I | R | R | I | I |
| What she is told, and what continues by law | A | R | I | I | C | I | I |
| The time to stop, and stopping inside the company | A | C | C | R | R | I | I |
| Processors told, acknowledged, and bound by contract | A | C | C | R | I | R | I |
| Failed stops followed up before their deadline | A | I | R | R | I | I | I |
| Independent check that withdrawals take effect | I | I | I | I | I | I | A |

A: accountable. R: responsible. C: consulted. I: informed. As in the operating model's RACI, the Privacy Lead is accountable for withdrawal and its effect (row `DPDP-Act-S6(4)`, which covers Sections 6(4) to 6(6)).

**3. The procedure**

1. A new purpose, or a new processor for a purpose, starts in the register. The plan is rebuilt from it; the check fails until it is.
2. Every withdrawal journey, on every channel, is reviewed before release, and walked by a test like T24: the app, the website, a branch and the call centre. The person must find it where the notice says it is.
3. Each processor's contract requires it to stop within the agreed time, to acknowledge, and to keep the acknowledgement. Procurement checks this at every renewal (Release 11).
4. The failed queue is watched. Any stop that waits there is followed up before its deadline, and the reason recorded.
5. Every month, a sample of withdrawals is followed to the end with the proof, as in Step 6: every place `STOPPED`, none `LATE`.
6. Every system that processes for a purpose on consent reads the ledger before it does so, as the campaign rule here does. Reading a copy of the preference is not enough.

**4. The evidence**

- The withdrawal plan, as approved, and its history in Git.
- The review record of each withdrawal journey, with screenshots, and the T24-style test results for each release of the app.
- Each processor's contract clause on stopping, and its acknowledgements.
- The ledger, the locked copies, and the proof for any customer on request.
- The record of each stop that failed, and how it was completed.
- The test records of T23 to T27.

**5. Effort** (indicative, for a mid-sized company)

- Mapping every place a purpose is processed, including processors and copies: 2 to 4 weeks, more where data lakes and exports are common.
- The stop mechanism and its records, for the main systems: 3 to 6 weeks.
- Processor contracts and their interfaces to stop: depends on the vendors; often the longest part.

**6. Outside AWS**

Withdrawals arrive by phone, at branches, by email and through Consent Managers (Release 6). Each must reach the same ledger, at the moment the person asks, and trigger the same stops. Copies of the data are the hard part: spreadsheets, exports to analysts, a marketing tool's own audience list. Each copy is either listed in the register as a place to stop, or it should not exist.

**7. When the company adds an AI assistant**

The borrower assistant Fernleaf plans (Release 12) is one more system that processes for purposes on consent. Before each tool call that uses her data, the assistant's tool code reads the ledger, as the campaign rule does here, and refuses if the purpose is withdrawn. The assistant must not keep her data in its memory after a withdrawal; what it holds is listed in the register as a place to stop. The AI register check of the AI governance release already requires every purpose the assistant relies on to be in the personal data register; from here, a withdrawal of that purpose reaches the assistant like any other system.

## How a company would run this

| Part | In this release | In a company |
|---|---|---|
| The app | `tools/consent_client.py`, and `app-standin/` for the browser test | The real app, website, branch and call-centre systems, each sending the same request |
| Processors | One stand-in function answers for all of them | Each processor's own interface, or the method its contract sets; acknowledgements stored as here |
| Failed stops | Counted in the proof | An alarm on the failed queue, routed to the team on call, with a runbook to send the message back |
| Systems that read consent | The campaign rule only | Every system that processes for a purpose on consent: CRM, marketing, analytics, the AI assistant |
| Erasure | Not in this release | Release 8: erase or seal, at the company and the processors |
| Reasonable time | 1 hour and 24 hours | The company's decision, written into contracts |

## What Release 5 does not do

- **No erasure yet.** Processing stops; the data is erased or sealed in Release 8.
- **No real processors.** One stand-in function answers for all of them. Its acknowledgement shows the instruction was received, not that the processor's own systems stopped; that is shown by the contract, the processor's reports and audits (Release 11).
- **Only the campaign reads the ledger.** This build has one system that processes for a purpose; a company makes every such system read it.
- **One field inside Fernleaf.** Only marketing offers have a field to set. Other purposes stop inside Fernleaf because its systems read the ledger.
- **What continues by law is unconfirmed.** Each such line is marked for General Counsel to confirm.
- **No Consent Manager or children's accounts.** Withdrawal through a Consent Manager, and by a parent for a child, are Release 6.
- **The app stand-in is not an app.** T24 shows the method; a company runs it against its real screens.
- **No record of contact preferences.** The RBI rules let a borrower ask to be contacted at another time. A company records that preference, and its collections system and call centre follow it; this build only tells her she can ask.
- **No alarm on the failed queue.** The proof shows its count; a company adds an alarm and an owner.
- **Anyone in the account who may call the API can send a withdrawal for any customer number**, as for consent in Release 4. A company lets only its app's back end do so, after signing the customer in.
- One person holds every role. In a real organisation, the reasonable time and the consequences are approved by people other than the engineer who builds the stop.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `withdrawal_plan.py` prints `FAIL [s.6(6)] ... does not match the register` | The register changed. Run `python tools/withdrawal_plan.py --write`, read the change with `--show`, and commit both files |
| `withdrawal_plan.py --write` stops with `[s.6(5)] Purpose ... does not say ... what changes` | A purpose on consent has no `on_withdrawal.consequence` or `consequence_hi` in the register. Add both |
| T24 fails: `The browser is not installed` | Run Step 1, item 3 |
| T24 fails with missing libraries (`libnss3` or similar) | Run `python -m playwright install-deps chromium` once |
| Step 3 plan shows a different count, or anything to destroy | Do not apply. Check that you took the whole of Release 5 (Step 1) and that Release 4's consent stack is applied. Read the plan's lines marked `~` and `-` |
| Step 3 plan: `AccessDenied` on `iam:CreateRole` | `terraform/live/workload/consent/backend.hcl` names `dpdp-workload-eng`. Use `dpdp-workload-admin`, as in Release 4, Step 3 |
| `register_check.py --live` reports the queues missing | Step 3 was not applied in this account |
| A consent is refused: `Purpose 'loan-collections' is processed under Section 17(1)(a), not on consent` | Expected. Collections are no longer a consent choice. Leave it out of the consent |
| A consent is refused because its notice version is not current | The app cites the Release 4 notice. Use the current version, `N-2cdc700f55dc`: `consent_client.py` reads it from the service |
| A withdrawal answers `HTTP 500` | Read the consent function's log: **CloudWatch** → **Log groups** → `/aws/lambda/dpdp-consent-api`, and find the request reference. If the record was made but the event was not sent, send the same withdrawal again: it answers `ALREADY` and sends the event again |
| The proof shows `PENDING` for more than five minutes | Read the stop worker's log (`/aws/lambda/dpdp-withdrawal-stop`). If the failed queue shows a message, fix the cause first, then send it back: **Amazon SQS** → **Queues** → `dpdp-withdrawal-stops-failed` → **Start DLQ redrive** → **Redrive to source queue(s)** → **DLQ redrive**. The worker skips every place already stopped |
| The proof shows `OVERDUE` or `LATE` | A stop missed its deadline. Find why in the stop worker's log, complete the stop, and record the reason. This is what the monthly check looks for |
| The drill ends `FAIL` with `timed out waiting` | The stop worker waits a minute between tries; on a slow day the failed queue takes longer to fill. Run the drill again. The stand-in is always set back to normal |
| T2 fails after Step 3: queues in the register but not found | Step 3 was applied in another account, or not yet. Check the profile |
