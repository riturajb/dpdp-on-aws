# DPDP on AWS

**A working compliance system for India's Digital Personal Data Protection Act, 2023 and the DPDP Rules, 2025, built on Amazon Web Services and released free.**

Most organisations still meet their DPDP obligations through policies, spreadsheets and manual processes. Those documents describe what should happen. They do not check whether it happened.

This project turns the obligations of the Act and the Rules into controls that run in an AWS account, act automatically, and retain evidence of what they did. Every part is published here with the legal provision it addresses and the steps to run it.

> **Status:** Release 1 (Foundations, and know what you hold), Release 2 (Find), Release 3 (Prevent), the operating model, Release 4 (Notice and consent), AI governance and Release 5 (Withdrawal) are available. Next: Release 6 (Who gives consent), expected in January 2027. The main DPDP obligations apply from **13 May 2027**.

---

## What the system will do

| Part | What it will do | Main DPDP provisions |
|---|---|---|
| **Find** | Scan databases, storage buckets, logs and backups daily for personal data, including Aadhaar and PAN numbers, and flag any location the register does not list. | Act s.8(5); Rule 6(1)(a) |
| **Notice and consent** | Publish a notice in English and Hindi only after it is checked against the register and Rule 3. Record consent only when it is specific, by a clear affirmative action and limited to the data needed, and keep a locked copy of every consent as proof. Give the notice to customers who consented earlier. | Act s.5(1), s.5(2), s.6(1), s.6(10); Rule 3 |
| **Prevent** | Check every infrastructure change before release. Block data stores that do not say whether they hold personal data, public buckets, personal data that cannot be recovered, logs kept for less than one year, and resources outside Mumbai. Detect changes made outside the process. | Act s.8(1); Rule 6(1)(b), (d), (e), (g) |
| **Enforce** | Keep consent as a tamper-evident record that systems check before using personal data. When consent is withdrawn, stop marketing, SMS, WhatsApp and call-centre feeds automatically. Exclude children's accounts from tracking, profiling and targeted advertising. | Act s.6(4), s.6(6), s.6(10), s.9 |
| **Erase** | Delete what can be deleted. Seal what a law requires to be kept: restricted, every read logged, each record with its own expiry date. Keep backups for weeks, not years, and re-apply every erasure after any restore. Verify by searching for a deleted test customer. | Act s.8(7), s.12(3); Rule 8(3) |
| **Respond** | Draft customer communications from system records and send them only after human approval. Start the breach clock from a security alert, identify affected customers, and draft the 72-hour report to the Data Protection Board. | Act s.8(6), s.13; Rule 7, Rule 14 |
| **AI assistant** | Add an assistant for borrowers, governed like every other control: it tells people they are talking to an AI, its model runs in India, its tools are limited by policy, a person approves any high-risk action, every action is recorded, and attacks on it are tested. It makes no credit decisions. | Act s.5, s.6, s.8(1), s.8(5); Rule 6 |
| **Prove** | Test controls daily. Protect results against alteration, map them to DPDP and ISO/IEC 27001, and make them reproducible by auditors. Give management a single view of open gaps, penalties and deadlines. | Act s.8(1), s.8(5); Rule 6(1)(g) |

Every decision remains with a named person. No control, and no AI, makes a compliance decision on its own.

---

## The model company: Fernleaf Finance

The system is built and tested on **Fernleaf Finance**, a fictional Indian lending and wallet company running on AWS in the Mumbai region (ap-south-1). It has the complexity of a real one:

- Aadhaar and PAN-based customer verification (KYC) through a third-party provider
- Credit bureau checks
- Teen wallet accounts opened with verifiable parental consent
- Outsourced collection calls through a call centre
- SMS, WhatsApp and email communication vendors
- Regulation by the Reserve Bank of India as well as under DPDP, where retention and reporting rules differ

Fernleaf Finance does not exist. Any resemblance to a real company is unintended.

**All customer data in this project is synthetic.** No real personal data is used, stored or published. Sample Aadhaar and PAN numbers are generated so that they cannot belong to a real person; the Aadhaar numbers deliberately fail the Aadhaar check digit.

---

## AI governance

Fernleaf Finance (fictional) plans a borrower assistant, built in Release 12 and attacked in Release 13. This companion release governs it before anything is built. It contains no AWS resources.

| File | What it is |
|---|---|
| [`register/ai-register.yaml`](register/ai-register.yaml) | The AI register: the assistant, its tools and controls; the model inventory entry; the AI tools staff use |
| [`tools/ai_register_check.py`](tools/ai_register_check.py) | The check, run on every pull request and before every commit that changes a register |
| [`ai-governance/impact-assessment-borrower-assistant.md`](ai-governance/impact-assessment-borrower-assistant.md) | The impact assessment of the assistant, including what it may do and how it is stopped |
| [`ai-governance/decisions.md`](ai-governance/decisions.md) | Ten decisions to take before the build, each with one decider: five decided, five open |
| [`ai-governance/ai-use-policy.md`](ai-governance/ai-use-policy.md) | The policy on the use of AI, for staff and for AI systems |
| [`operating-model/raci.xlsx`](operating-model/raci.xlsx), sheet `AI` | One accountable role for each AI activity, including the Chief Risk Officer as independent validator |

The check fails when an AI system would use personal data the personal data register does not know, call a tool that changes something without an approval rule, log unmasked prompts, be validated by its own owner, or send data outside India. Two offline tests (T21, T22) show it passing on the register and stopping six unsafe changes, including building the assistant before its purpose is recorded.

No Indian law is specific to AI; the DPDP Act applies to it as to any processing. RBI's draft guidance on model risk management (June 2026, not final) is followed as if final: a model inventory, risk tiers, independent validation, human oversight, the ability to suspend, and telling customers they are dealing with AI. Start with [`ai-governance/README.md`](ai-governance/README.md).

---

## Release 5, Withdrawal

Release 4 recorded each consent and proved it. Release 5 deals with the moment a person changes her mind: how easily she can withdraw, what she is told, and whether the processing really stops, everywhere it happens, including at the company's processors.

### What it proves

| DPDP provision | What the system does | Test |
|---|---|---|
| Section 6(4), with Rule 3(c)(i) | A person can withdraw any consent at any time, on every channel where consent is taken, with no reason and no notice version asked for; in the app, withdrawing takes no more steps than consenting did | T23, T24 |
| Section 6(5) | She is told what changes for her, and what continues because a law requires it | T23 |
| Section 6(6) | Processing stops within the time decided: 1 hour inside Fernleaf, 24 hours at a processor. Each processor is told and acknowledges; a stop that fails is retried, held where it can be seen, and completed | T25, T26, T27 |
| Section 8(1) | Every Data Processor of a purpose is told to stop, taken from the register, so a new processor cannot be left out | T23, T25 |
| Section 6(10) | Each withdrawal and each stop is kept as a locked copy and a ledger row, and proved with read-only access | T26, T27 |
| Section 17(1)(a), with Section 5(1) | Recovering overdue instalments rests on enforcing the claim under the loan agreement, not on consent: the notice says so instead of asking, and a withdrawal of it is refused with the reason | T16, T23 |

### How it works

- **Withdrawal through the consent service** ([`services/consent/`](services/consent/)): a fourth route, `POST /withdrawals`, signed requests only. It accepts a withdrawal on every channel where consent is taken, for one purpose or all of them, and asks for no reason. It refuses only what cannot be a withdrawal, such as a purpose processed under Section 7, and says why. Each withdrawal is kept as a locked copy and a ledger row, like a consent, and the answer tells her what changes, in English or Hindi.
- **The withdrawal plan** ([`tools/withdrawal_plan.py`](tools/withdrawal_plan.py)) is built from the register: for each purpose on consent, what she is told, what continues by law, and every place its processing must stop. The check fails when the plan in the code differs from the register, so a new processor cannot be left out.
- **A stop worker** ([`services/withdrawal/`](services/withdrawal/)): each withdrawal is announced on an EventBridge bus and queued in SQS. An AWS Lambda function sets the field Fernleaf's own systems read and tells each Data Processor to stop, keeping its acknowledgement; each stop is recorded with the time it happened and the time it was due. A stop that fails is tried three times, then held in a failed queue until it is sent again. One stand-in function answers for the processors in this build.
- **Systems read the ledger** ([`tools/marketing_campaign.py`](tools/marketing_campaign.py)): the campaign decides from the ledger, so a withdrawal takes effect at the moment she makes it, whatever a stored preference says.
- **Proof** ([`tools/withdrawal_proof.py`](tools/withdrawal_proof.py)): for any customer, each withdrawal and each place, STOPPED, LATE, PENDING or OVERDUE, with read-only access.
- **As easy as consenting**: a browser test (Playwright) walks the consent and the withdrawal in an [app stand-in](app-standin/index.html), counts every tap and every character typed, and judges a harder design not easy.

A fire drill makes a processor stop answering: the stop is held, visible, then completed when the processor returns, and the withdrawal's locked copy cannot be deleted.

### Collections and the loan agreement

Recovering an overdue instalment enforces the lender's claim under the loan agreement. Section 17(1)(a) takes such processing outside the consent rules, while Fernleaf still answers for its collections call centre and keeps the data secure (Sections 8(1) and 8(5)). From Release 5, `loan-collections` rests on Section 17(1)(a), marked for General Counsel to confirm, and the notice describes it instead of asking for it. A withdrawal of it is refused with the reason. How recovery is done follows the RBI directions on recovery of loans and recovery agents.

### Beyond the code

The [Release 5 Guide](docs/RELEASE_5_GUIDE.md) also covers what the code cannot show: who decides the reasonable time and what the person is told, what continues by law and who confirms it, processor contracts and acknowledgements, watching failed stops, withdrawals by phone, at branches and on paper, copies of data that a withdrawal must reach, and what withdrawal means for the AI assistant Fernleaf plans for borrowers.

### Limitations

- Processing stops; the data is erased or sealed in Release 8.
- One stand-in function answers for all processors. Its acknowledgement shows the instruction was received, not that a processor's own systems stopped; contracts and audits show that (Release 11).
- Only the campaign reads the ledger in this build; a company makes every system that processes for a purpose on consent do the same.
- What continues by law is marked for General Counsel to confirm.
- Withdrawal through a Consent Manager, and by a parent for a child, are Release 6.

---

## Release 4, Notice and consent

Releases 1 to 3 recorded what Fernleaf Finance (fictional) holds and kept it safe. Release 4 deals with the moment a person is asked for her consent: what she is told, what she agrees to, and how the company proves it later.

### What it proves

| DPDP provision | What the system does | Test |
|---|---|---|
| Section 5(1), with Section 5(3), Section 6(3) and Rule 3 | The notice is complete on its own: itemised data, each purpose, what it enables, the links to withdraw consent, exercise rights and complain to the Board, and the contact, in English and Hindi. A consent can only cite the current notice | T16, T17 |
| Section 6(1) | Only consent that is specific, by a clear affirmative action, informed by the notice, and limited to the data the purpose needs is recorded; anything else is refused, whole | T17, T18 |
| Section 6(10) | The company can prove each consent from a locked copy nobody can change; producing the proof needs only read-only access, a change to the ledger is found, and the locked copy cannot be deleted | T19 |
| Section 5(2) | Every customer who consented before the notice existed is given it, and the company can show who has been | T20 |
| Rule 6(1)(b), (c) | The consent service accepts signed requests only, and every request is in an access log kept for a year, with the same reference as the record it made | T18 |

### How it works

- **The notice is written by people and checked against the register** ([`tools/notice.py`](tools/notice.py)). The Privacy Lead writes the wording and General Counsel approves it. The lists the notice must itemise, the data each purpose uses, what it enables and who receives the data, are taken from the register, and a notice that differs from the register cannot be published. Every purpose that relies on consent is a separate choice. The version name comes from the notice's own SHA-256 fingerprint, so a version always means one exact text.
- **A consent service checks every request** ([`services/consent/`](services/consent/), deployed by [`terraform/modules/consent-service`](terraform/modules/consent-service)): an AWS Lambda function behind an API Gateway HTTP API that accepts signed requests only. It refuses a consent the app reports as ticked in advance, several purposes bundled into one choice, data the purpose does not need, a purpose processed under Section 7, and a notice that is not the current one. Each refusal names its provision, and a request is accepted whole or refused whole.
- **Every consent is kept twice**: as a locked copy in an S3 bucket with Object Lock in compliance mode, which nobody can change or delete for a year, and as a row in a DynamoDB ledger that points to it. With [`tools/consent_proof.py`](tools/consent_proof.py) the company proves any customer's consents using read-only access, so producing the proof can change nothing, and anyone checking it can be given the same access; a change made to the ledger shows up as a difference from the locked copy.
- **Earlier customers** ([`tools/old_consents.py`](tools/old_consents.py)): the open accounts whose consent predates the notice are given it, and a report shows who is still waiting.

A fire drill changes a consent in the ledger, shows the proof catching it, puts it back, and shows that deleting the locked copy is refused.

### Beyond the code

The [Release 4 Guide](docs/RELEASE_4_GUIDE.md) also covers what the code cannot show: who approves the notice text, how consent screens are reviewed for boxes ticked in advance and bundled choices, how long the proof is kept, the evidence to keep, effort, consent collected at branches, by call centres and on paper, and what notice and consent mean for the AI assistant Fernleaf plans for borrowers.

### Limitations

- There is no app or consent screen, and the service cannot see one. It records how consent was given as the app reports it: a consent reported as ticked in advance is refused, but an app that misreports a tick would not be caught by the service. Whether a box was empty when the screen opened, and whether the app reports it truthfully, is shown by reviewing every consent screen and testing the app.
- Withdrawal came in Release 5; children's accounts, with verifiable parental consent, come in Release 6.
- English and Hindi only; another language of the Eighth Schedule needs its text in the register and its wording in `tools/notice.py`.
- Anyone in the account who may call the API can record a consent for any customer number; in this build the engineer profile plays the app. A company lets only the app's back end call it.
- The ledger can be changed by engineers: such a change is found by the proof, not prevented. The locked copies cannot be changed by anyone.

---

## The operating model

Releases 1 to 3 built controls that run in an AWS account. Each ended with "Beyond the code": the decisions and owners the code depends on. The operating model brings them together: who is accountable for DPDP compliance, who decides what, and what reaches the board of directors. It contains no AWS code.

| File | What it is |
|---|---|
| [`operating-model/governance-charter.md`](operating-model/governance-charter.md) | Scope, accountability, the privacy committee, decision rights, escalation and reporting |
| [`operating-model/privacy-office-and-dpo-mandate.md`](operating-model/privacy-office-and-dpo-mandate.md) | The Privacy Lead's mandate, and what changes for a Significant Data Fiduciary |
| [`operating-model/raci.xlsx`](operating-model/raci.xlsx) | One accountable role for each of the 40 obligations in the Obligations Matrix |
| [`operating-model/board-report-template.md`](operating-model/board-report-template.md) | The one-page quarterly report to the board of directors |
| [`operating-model/policy-index.md`](operating-model/policy-index.md) | Which policy covers which obligation, and its owner |
| [`operating-model/dpia-template.md`](operating-model/dpia-template.md) | An impact assessment template, with the teen wallet account as a worked example |

It keeps what the law requires apart from what is a design choice. A Data Protection Officer, for example, is required only for a Significant Data Fiduciary (Section 10(2)(a)); every other company needs a published contact who can answer questions about its processing (Section 8(9), Rule 9). Start with [`operating-model/README.md`](operating-model/README.md).

---

## Release 3, Prevent

Release 2 found personal data after it had been stored in the wrong place. Release 3 stops that kind of change before it is made, and catches it if someone makes it anyway.

### What it proves

| DPDP provision | What the system does | Test |
|---|---|---|
| Section 8(1) | No data store can be created without saying whether it holds personal data, and a personal store must be in the register | T12, T13, T14 |
| Rule 6(1)(b) | No bucket can be created without its public access block | T12, T13 |
| Rule 6(1)(d) | Personal stores can be recovered: versioning on buckets, point-in-time recovery on tables | T12, T13 |
| Rule 6(1)(e) | No log group can keep logs for less than one year | T12, T13, T14 |
| Rule 6(1)(g) | Changes made outside the process are detected, and detection cannot be stopped, even by an administrator | T14, T15 |

### How it works

- **Before a change.** Every Terraform plan is checked against written rules ([`policies/rego/`](policies/rego/), run by conftest) by [`scripts/plan_check.sh`](scripts/plan_check.sh). A plan that breaks a rule is stopped, and each message names its provision, such as `[R.6(1)(e)] ... keeps logs for 7 days`. A plan that passes is applied exactly as checked.
- **After a change.** AWS Config records the S3 buckets, DynamoDB tables and log groups and checks them against the same rules. A bucket created by hand in the console is flagged within minutes.
- **Detection cannot be switched off.** A guardrail stops anyone in the workload account, including its administrator, from stopping or changing AWS Config.
- **Every pull request** can be planned and checked in GitHub Actions, signed in through OpenID Connect with a read-only role. No access key is stored.

Two fire drills show it working: a deliberately non-compliant stack is stopped at the plan, once for each provision, and a bucket and a log group made by hand are flagged by AWS Config, then removed.

### Beyond the code

The [Release 3 Guide](docs/RELEASE_3_GUIDE.md) also covers what the code cannot show: the change process, who approves changes and exceptions, how drift is dealt with, the evidence to keep, effort, and the same idea for SaaS and systems outside AWS.

### Limitations

- Changes are still applied from the laptop, through the plan check. An approval-gated pipeline without direct write access comes later.
- Encryption at rest is not checked: S3 and DynamoDB encrypt by default. Customer-managed keys are a later question.
- AWS Config runs in the workload account only, for three resource types. Findings are reported, not corrected automatically, and there are no alerts yet.

---

## Release 2, Find

Release 1 compared the personal data register with the stores tagged as holding personal data. Tags show only what someone remembered to label. Release 2 adds a scanner that reads every bucket, table and log group in the account, tagged or not, finds Aadhaar numbers, PANs, mobile numbers and email addresses, and compares every finding with the register.

### What it proves

| DPDP provision | What the system does | Test |
|---|---|---|
| Section 8(1) | Personal data is found wherever it sits in the account, tagged or not, and each finding is compared with the register | T8, T9, T10 |
| Rule 6(1)(a) | Identifiers written into logs are found, so they can be removed, masked or replaced by tokens | T11 |

Three realistic problems, all synthetic, are planted as a fire drill and found: an Aadhaar number typed into a support ticket, a marketing export in a bucket nobody tagged, and PAN and mobile numbers in a debug log. The register check from Release 1 passes with all three in place, because none of them is tagged. The scanner finds each one and gives it a verdict: expected, unexpected category or unregistered store. The guide also shows how a company would run the same scan on a schedule, with Amazon Macie for large S3 estates.

### How it works

- **Two confidence levels.** An Aadhaar number that passes the Verhoeff check digit, a PAN with a valid holder type and a mobile number starting 6 to 9 are high-confidence matches. Values in the right format that fail those checks are medium-confidence matches, and are reported too: a mistyped Aadhaar number in a call-centre note is still personal data.
- **Read-only access.** The scanner runs as `Auditor`, which can read contents and change nothing.
- **Masked findings only.** Reports hold masked values, and no hashes of identifiers, because a 12-digit Aadhaar number can be recovered from its hash by trying every number.

### Beyond the code

The [Release 2 Guide](docs/RELEASE_2_GUIDE.md) also covers what the code cannot show: the decisions management takes, owners, the quarterly discovery procedure, the evidence to keep, effort, and how to find personal data in SaaS, core systems, email, laptops and vendors. The template [`templates/discovery-plan.xlsx`](templates/discovery-plan.xlsx) holds the system inventory, an interview questionnaire, the scan scope and the reconciliation log.

### Limitations

- Backups and snapshots are not scanned yet (Release 8).
- Names, addresses and dates of birth are not detected; the scanner finds identifiers with a fixed format.
- Fernleaf Finance (fictional) keeps full Aadhaar numbers, all synthetic, in its customers table. A lender that authenticates Aadhaar through UIDAI must keep them in an Aadhaar Data Vault (UIDAI circular of 18 July 2025).
- Amazon Macie, AWS's managed option for S3, is not used: it reads S3 only and its Aadhaar and PAN identifiers need a keyword nearby. The guide explains the choice.

---

## Release 1, Foundations, and know what you hold

Release 1 builds the AWS foundation that every later release depends on, and the first DPDP controls on top of it: a register of personal data that checks itself, logs that no administrator can erase, and storage that cannot leave Mumbai.

### What it proves

| DPDP provision | What the system does | Test |
|---|---|---|
| Section 4; Section 7 | Every category of personal data has a recorded purpose and legal basis; a data flow without one is blocked before it is merged | T1, T3 |
| Section 8(1) | The company knows what it holds, where, why and who receives it, and the register matches the stores that exist in the account | T2, T4 |
| Rule 6(1)(b) | Nobody signs in with stored passwords or access keys | T7 |
| Rule 6(1)(c) | The organisation's audit trail cannot be stopped | T5f |
| Rule 6(1)(e) | Logs cannot be deleted, shortened or weakened, even by an administrator, and are kept for one year | T5a to T5e |
| Section 16 | Storage cannot be created outside Mumbai | T6 |

Section 16 does not require personal data to stay in India; it allows the Central Government to restrict transfers to notified countries. Keeping data in Mumbai is a design choice of this build, consistent with the Reserve Bank of India's requirement to store payment system data in India.

### What is included

| Folder | Contents |
|---|---|
| [`register/`](register/) | The personal data register of Fernleaf Finance (fictional): every category of personal data, its stores, purposes, legal basis, vendors, retention and legal reason |
| [`policies/scp/`](policies/scp/) | Four guardrail policies (service control policies), explained statement by statement |
| [`terraform/`](terraform/) | The AWS organisation, its accounts and staged guardrails; the organisation trail; locked log and evidence buckets; account baselines; the model company's data stores; budget alerts |
| [`tools/`](tools/) | The register check, the customer summary, the personal data scanner and its detectors, the synthetic data generator, the planted problems for Release 2, and the evidence recorder |
| [`tests/`](tests/) | Eighteen tests. Four run offline on every pull request; fourteen run live against AWS |
| [`scripts/`](scripts/) | State bucket set-up and the bootstrap log helper |
| [`templates/`](templates/) | Templates an organisation can use directly, starting with the discovery plan (Release 2) |
| [`docs/`](docs/) | The setup guide, the Release 1 guide and the project standards |
| [`.github/workflows/`](.github/workflows/) | Checks on every pull request: Terraform format, validation and lint; secret and misconfiguration scans; the register check and offline tests |

### How to run it

1. Read **Before you start** in the [Setup Guide](docs/SETUP_GUIDE.md). Use a new AWS account created only for this build: it creates an AWS organisation, and logs and evidence that stay locked after you finish.
2. Build the platform with the [Setup Guide](docs/SETUP_GUIDE.md): the AWS organisation, sign-in, guardrails, logging, evidence storage and cost alerts.
3. Build the release with the [Release 1 Guide](docs/RELEASE_1_GUIDE.md): the model company, the synthetic customers, the register and the tests.
4. Then follow the [Release 2 Guide](docs/RELEASE_2_GUIDE.md): read-only access for the scanner, the three planted problems, the scan and the four new tests.

Both guides give numbered steps, the result to expect after each step, and what to do if it differs. They work from a standard AWS account or from an account created with AWS's newer sign-up.

### How it is tested, and where the evidence is kept

Each test attempts something the law requires to be true, or requires to be impossible, and writes an evidence record: the control, the time, what was attempted, the response from AWS, the outcome, the Git commit of the test code, and a SHA-256 checksum. Live evidence is stored in an S3 bucket with Object Lock in compliance mode, where nobody, including the root user, can change or delete it before its retention date. An auditor with read-only access can read a record, confirm its lock and recompute its checksum.

### Cost and removal

The build is designed to stay within a budget of USD 18 a month for the whole organisation (about INR 1,500), with alerts at one third, two thirds and the full amount. A guardrail blocks services with high fixed monthly charges. The model company's stores are removed in the last step of the [Release 1 Guide](docs/RELEASE_1_GUIDE.md). The log and evidence buckets are locked by design: they cannot be emptied early, and they are removed by closing the accounts, which AWS completes after 90 days. The [Setup Guide](docs/SETUP_GUIDE.md), Part 11, gives the steps.

### Limitations

- No notice or consent yet. They arrive in Release 4.
- Changes are applied from a laptop. The approval-gated pipeline arrives in Release 2.
- Guardrails do not apply to the AWS management account; that is how AWS Organizations works. The management account holds no workloads, is protected by multi-factor authentication, and any attempt to stop the trail is recorded.
- IAM Identity Center runs in one region that AWS cannot change later: US East (N. Virginia) for an organisation created through AWS's newer sign-up, or Mumbai when it is enabled as in the Setup Guide, Part 3.0. All personal data stays in Mumbai.
- One person holds every role. In a real organisation, a second person would approve changes.
- The retention periods for KYC, lending and wallet records are placeholders until confirmed against the anti-money-laundering record rules and the Reserve Bank of India's directions.
- Vendors are entries in the register; no data is sent to any real vendor.

---

## Release 0: the blueprint

[`blueprint/DPDP_Obligations_Matrix.xlsx`](blueprint/DPDP_Obligations_Matrix.xlsx) (version 3) is a gap-analysis workbook covering the duties in the Act and the Rules. It has 40 rows, one for each duty, and accounts for every section of the Act, every Rule and every Schedule.

| Sheet | Contents |
|---|---|
| Start Here | How to use the workbook, how the control identifiers are built, and when the Act applies (Section 3) |
| Obligations Matrix | One row per legal duty: plain-English requirement, main provision, the provisions the row covers, related rows, link to the exact text, ISO/IEC 27001:2022 Annex A reference, who it applies to, trigger, time limit, date in force, maximum penalty, actions for the governance team and for engineering, evidence to keep, and columns for your status, owner, gap notes and target date |
| Legal Text | The exact wording of each provision, as published in the Gazette of India, including the Illustrations under Rules 8(3) and 10 |
| Event Playbook | What must happen when a specific event occurs, such as a breach, a withdrawal of consent or an erasure request, and the time allowed |
| Timeline | Commencement dates and days remaining |
| Gap Summary | Counts by status and priority, calculated from the matrix |
| Penalties | Maximum penalties under the Schedule to the Act |
| Coverage | Every provision of the Act and the Rules (83 in all), with the row that covers it or the reason it does not apply to companies |
| Identifier Change Log | Changes to control identifiers and rows between versions |
| Sources | Primary sources and commentary used |

Control identifiers are taken directly from the law, for example `DPDP-Act-S8(7)` or `DPDP-Rule-6(1)(e)`, so any reader can trace a control back to the provision it meets.

See [`blueprint/HOW_TO_USE.md`](blueprint/HOW_TO_USE.md) for guidance on using the workbook for a gap assessment.

---

## Release plan

Each release is published here with release notes and announced on LinkedIn. Timings are indicative and may move as the work progresses; any change is recorded in the release notes and the [changelog](CHANGELOG.md).

| Release | Expected | Content | Status |
|---|---|---|---|
| 0 | October 2026 | Blueprint: the DPDP Obligations Matrix and project standards | **Available** |
| 1 | Late October 2026 | Foundations, and know what you hold: a register of personal data with its purpose and legal basis, logs that no administrator can erase, and a Mumbai-only guardrail | **Available** |
| 2 | Early November 2026 | Find: what the company actually holds, compared with what its register says, including Aadhaar and PAN numbers | **Available** |
| 3 | Mid-November 2026 | Prevent: security safeguards enforced before a change is released, and changes outside the process detected | **Available** |
| Operating model | Late November 2026 | Who runs it: the governance charter, the privacy office and the DPO's mandate, a RACI for every obligation, and board reporting | **Available** |
| 4 | Late November 2026 | Notice and consent: an itemised notice, specific consent, and proof of what each person agreed to | **Available** |
| AI governance | Late November 2026 | Governing an AI assistant before it is built: an AI register of the assistant, its tools and controls, checked like the personal data register; owners; an impact assessment; the model inventory entry; and the decisions to take first. No AWS resources | **Available** |
| 5 | December 2026 | Withdrawal: as easy as consenting, and processing stops, including at processors | **Available** |
| 6 | January 2027 | Who gives consent: verifiable parental consent, no tracking of children, and consent through a Consent Manager | Planned |
| 7 | January 2027 | Retention and conflicts with other laws: the legal reason and expiry date for every record | Planned |
| 8 | January 2027 | Erasure: delete, seal what must be kept, keep backups short, and verify | Planned |
| 9 | January 2027 | Breach response: the 72-hour clock, affected customers and draft notices | Planned |
| 10 | January 2027 | Rights and grievances: requests and grievances tracked against their deadlines | Planned |
| 11 | February 2027 | Vendors: which vendor holds which data, and their erasure confirmations | Planned |
| 12 | February 2027 | AI assistant, built with limits: a borrower assistant whose model runs in India, tools allowed or forbidden by policy, a person's approval for high-risk actions, and a record of every action | Planned |
| 13 | March 2027 | AI assistant, attacked: prompt injection, tool misuse and data leakage tested as controls, and drills to restrict or stop the assistant | Planned |
| 14 | March 2027 | Prove: daily control tests, auditor reperformance and a management view, covering every release including the assistant | Planned |

The complete system is planned to be tested end to end and tagged v1.0.0 well before the main obligations apply on 13 May 2027.

---

## How each release is documented

Every release states:

1. **The obligation**: the DPDP provision it addresses, quoted from the Gazette text.
2. **What was built**: the AWS services used and why.
3. **How to run it**: step-by-step instructions for your own AWS account.
4. **How to test it**: the test, what a pass looks like, and where the evidence is stored.
5. **What it costs**: the expected monthly cost and how to remove what it created.
6. **Limitations**: what the release does not cover.

Project conventions for commit messages, tests and evidence are set out in [`docs/STANDARDS.md`](docs/STANDARDS.md).

---

## Using this in your organisation

This is a reference implementation that any organisation on AWS can adapt. The controls, tests and evidence formats are designed to be reused, not only read.

Your own implementation will depend on your sector, your other regulators, your systems and your vendors. If your team needs help adapting it, I will be glad to guide them. Contact details are below.

---

## Important notes

- **This is not legal advice.** The mapping of controls to legal provisions reflects the author's professional interpretation. Your organisation should obtain its own legal opinion on how the Act and Rules apply to it.
- **Legal text** is reproduced from the Digital Personal Data Protection Act, 2023 and the Digital Personal Data Protection Rules, 2025 as published in the Gazette of India.
- **ISO/IEC 27001 references** give the control number with a description in the author's own words. The standard's text is not reproduced. Obtain the standard from ISO or the Bureau of Indian Standards.
- **No real personal data** is used anywhere in this project.
- **AWS** is a trademark of Amazon.com, Inc. or its affiliates. This project is not affiliated with or endorsed by Amazon Web Services.
- To report a security concern, see [`SECURITY.md`](SECURITY.md).

---

## Licence

Released under the [Apache License 2.0](LICENSE). You may use, adapt and redistribute the code and documents, including commercially, subject to the terms of the licence.

---

## Author

**Rituraj**
Principal Cybersecurity Consultant · Founder, Defenaar Consulting
CISA · CCSK · ISO/IEC 27001, 27701 and 22301 Lead Auditor · 22+ years in cybersecurity, governance, risk and compliance

LinkedIn: [linkedin.com/in/ritu-b](https://www.linkedin.com/in/ritu-b/)
