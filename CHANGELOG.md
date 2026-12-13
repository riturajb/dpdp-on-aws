# Changelog

Every release of DPDP on AWS is listed here, newest first. Each entry states what was added or changed, and any change to the release plan.

---

## v0.6.0 · Release 5: Withdrawal · 13 December 2026

### Added

- **Withdrawal through the consent service** (`POST /withdrawals`): accepted on every channel where consent is taken (app, website, branch), for one purpose or several at once, with no reason and no notice version asked for; a reason sent by the app is never kept. Refused only for a purpose that does not rest on consent (Section 7: the answer says so and names Section 13), for the record of consent itself, or for a channel where consent is not taken, each naming its provision. A second withdrawal of the same purpose makes no new record. A withdrawal made within the same second as the consent before it is recorded in the next second, and if two choices ever share a second the withdrawal counts as the later one. Each withdrawal is kept as a locked copy and a ledger row, like a consent (Section 6(4), Section 6(10)).
- **What she is told** (Section 6(5)): each withdrawal answers with what changes for her and, where a law requires processing to continue, what continues, in English or Hindi.
- **The withdrawal plan** (`tools/withdrawal_plan.py`, `services/consent/withdrawal_plan.json`): built from the register; for each purpose on consent, what she is told, what continues by law, and every place its processing must stop. A check fails when the plan differs from the register; it runs in GitHub Actions and before every commit that changes the register.
- **The stop worker** (`services/withdrawal/stop.py`): each withdrawal is announced on an EventBridge bus and queued in SQS; the worker sets the field Fernleaf's systems read (`marketing_opt_in`) and tells each Data Processor of the purpose to stop, keeping its acknowledgement; each stop is kept as a locked copy and a ledger row, with the time it happened and the time it was due. A place already stopped is skipped; a customer with no row in the customers table is recorded as having nothing to set. A failed stop is tried three times, then held in a failed queue until sent again (Section 6(6), Section 8(1)).
- **A processor stand-in** (`services/processor_standin/standin.py`) that answers for the processors, and can be told not to answer for the drill.
- **The time to stop**: 1 hour inside Fernleaf, 24 hours at a processor, recorded in the register as the Privacy Lead's decision with the CISO's agreement.
- **Tools**: `tools/withdrawal_proof.py` (each place STOPPED, LATE, PENDING or OVERDUE, with read-only access); `tools/withdrawal_drill.py` (a processor that does not answer, the stop held and completed, the withdrawal's locked copy not deletable); `tools/marketing_campaign.py` (the campaign reads the ledger; a withdrawal always wins); `tools/consent_client.py withdraw`.
- **App stand-in** (`app-standin/index.html`) and a browser test with Playwright: withdrawal takes no more taps than consent and nothing typed, and a harder design is judged not easy.
- **Five tests** (T23 to T25 offline; T26 and T27 live), with evidence records. Thirty-four tests in total.
- **Release 5 Guide** (`docs/RELEASE_5_GUIDE.md`), including "Beyond the code", what withdrawal means for the planned AI assistant, and how a company would run it.

### Changed

- **Collections rest on Section 17(1)(a)**, instead of on consent: `loan-collections` rests on Section 17(1)(a), enforcing the claim for overdue instalments, with `basis_confirmed: false` until General Counsel confirms. The register accepts the basis `s17(1)(a)`. The notice describes collections under "What we use without asking for your consent" and has a new version, `N-2cdc700f55dc`, with seven choices. A withdrawal of collections is refused with the reason, the RBI rules on recovery and Section 13. The AI impact assessment and decision D-3 note what this means for the borrower assistant.
- **Register**: the `withdrawal` decision (time to stop); `on_withdrawal` for each purpose on consent; two new stores, the stop queue and the failed queue.
- **Consent service**: a fourth route; its role may read the ledger and announce withdrawals on the consent events bus. Its existing routes are unchanged, and the notice is unchanged (same version).
- **Consent proof** (`tools/consent_proof.py`) also proves withdrawals and stop records. The withdrawal proof takes each deadline from the withdrawal's own locked copy, so a later change to the plan does not change what was due.
- **GitHub Actions**: the register job checks the withdrawal plan and installs the browser for T24. Job names are unchanged.
- `requirements.txt`: `playwright`.
- README: Release 5 section and the release plan status.

---

## v0.5.1 · AI governance · 27 November 2026

A companion release to Release 4, with no AWS resources.

### Added

- **The AI register** (`register/ai-register.yaml`): the borrower assistant Fernleaf Finance (fictional) plans, with the personal data it may use, its tools (allowed, forbidden, and which changes a person approves), its controls and who can suspend it; the model inventory entry with the fields of the RBI draft guidance on model risk management; and the AI tools staff use at work.
- **The AI register check** (`tools/ai_register.py`, `tools/ai_register_check.py`): fails when an AI system would use personal data the personal data register does not know, call a tool that changes something without an approval rule, log unmasked prompts, keep traces for less than a year, be validated by its own owner, or send data outside India, or when a system moves into development while a purpose or category it needs is still missing from the personal data register (Section 4, Section 8(1), Section 8(5), Section 9, Rule 6(1)). Run in GitHub Actions and before every commit that changes a register.
- **Two tests** (T21 and T22, offline), with evidence records: the AI register passes; six unsafe changes are each stopped. Twenty-nine tests in total.
- **AI governance** (`ai-governance/`): the guide, the impact assessment of the borrower assistant, the ten decisions to take before the build (five decided, five open), and the policy on the use of AI.

### Changed

- **Operating model**: the RACI gains a sheet `AI`, with one accountable role for each of fourteen AI activities; the governance charter gains the Chief Risk Officer and six decision rights for AI; the policy index gains policy 19, the policy on the use of AI; the quarterly board report covers AI systems in section 8. The 40 rows of the RACI are unchanged.
- **GitHub Actions and pre-commit** run the AI register check.
- README: the AI governance section and the release plan status.

---

## v0.5.0 · Release 4: Notice and consent · 25 November 2026

### Added

- **The notice, checked against the register** (`tools/notice.py`): the wording is written by people; the data, purposes and recipients it itemises are taken from the register, and the notice cannot be published if the two differ. Every purpose that relies on consent is a separate choice, with its itemised data, what it enables and who receives the data; purposes under Section 7 are listed as such; the links to withdraw consent, exercise rights and complain to the Data Protection Board, and the contact who answers questions (Section 5(1), Rule 3, Section 6(3)). English and Hindi (Section 5(3)). The version name comes from the notice's own SHA-256 fingerprint.
- **The consent service** (`services/consent/`, `terraform/modules/consent-service`, stacks `workload/consent` and `sandbox/consent`): an AWS Lambda function behind an API Gateway HTTP API that accepts signed requests only (IAM authorisation). It refuses a consent the app reports as ticked in advance, bundled purposes, data a purpose does not need, a Section 7 purpose, a notice that is not current and a language not offered, each refusal naming its provision; a request with any part refused is refused whole (Section 6(1)). Each consent is kept as a locked copy in an S3 bucket with Object Lock (compliance mode in the workload account) and as a row in a DynamoDB ledger that holds the copy's fingerprint (Section 6(10)). The function can add records and never change or delete them; the API's access log is kept for a year (Rule 6(1)(b), (c), (e)).
- **Proof and fire drill** (`tools/consent_proof.py`, `tools/consent_drill.py`): the company proves any customer's consents using read-only access; a change to the ledger found; deleting a locked copy refused.
- **Earlier customers** (`tools/old_consents.py`): the Section 5(2) campaign and its report. No message is sent; the deliveries are recorded.
- **The app's stand-in** (`tools/consent_client.py`): signed requests to the API, including the kinds of request the law does not accept.
- **Plan-check rule**: every API route requires authorisation (`[R.6(1)(b)]`, `policies/rego/prevent.rego`, with unit tests).
- **Five tests** (T16 and T17 offline; T18 to T20 live), with evidence records. Twenty-seven tests in total.
- **Release 4 Guide** (`docs/RELEASE_4_GUIDE.md`), including "Beyond the code", what notice and consent mean for the planned AI assistant, and how a company would run it.

### Changed

- **Register**: a fixed id for each purpose; the Hindi text of each description, purpose and vendor; what each purpose enables; the notice's contact and links; two new stores (`consent-ledger`, `consent-records`) and the category "Notice and consent records".
- **Customer summary** (`tools/customer_summary.py`) reads the consent records; test T4 accepts them as a tenth category.
- **GitHub Actions**: the `plan` job also plans and checks the consent stack.
- `config/aws-config.example`: the profile `dpdp-sandbox-admin`, used only for the clean-room copy of the consent service.
- README: Release 4 section; the AI assistant in the description of the system; the release plan of 25 November 2026.
- `scripts/install_conftest.sh` shows a progress bar, retries a slow download, and does nothing when the pinned version is already installed.

---

## Release plan · 25 November 2026

- **AI governance** is added as a companion release with no AWS code, next after Release 4: how Fernleaf Finance (fictional) governs the AI assistant it plans for borrowers, before any agent code exists.
- The AI assistant becomes two releases: Release 12, built with limits, and Release 13, attacked and drilled. Prove moves to Release 14, so that the final release tests every control, including the assistant's. The assistant runs in the workload account, with its model called through Amazon Bedrock's India-only route.
- Releases 12 to 14 are now expected in February and March 2027. The complete system is still planned well before the main obligations apply on 13 May 2027.

---

## v0.4.1 · Operating model · 18 November 2026

### Added

- **Operating model** (`operating-model/`), a companion release with no AWS code: who is accountable for DPDP compliance, who decides what, and what reaches the board of directors. Each file is filled in for Fernleaf Finance (fictional).
- **Governance charter**: scope, accountability, a privacy committee, decision rights with one decider each, escalation and reporting.
- **Privacy office and Data Protection Officer mandate**: the Privacy Lead for every company, published under Section 8(9) and Rule 9; the Data Protection Officer only for a Significant Data Fiduciary (Section 10(2)(a)).
- **RACI** (`raci.xlsx`): one row for each of the 40 obligations in the Obligations Matrix, with one accountable role per row, checked by a formula.
- **Quarterly board report template**, **policy index** covering all 40 control identifiers, and a **Data Protection Impact Assessment template** with a worked example.

### Changed

- Exceptions to a Release 3 security rule now have one decider: the system owner decides and the CISO must agree. The Release 3 guide named both as accountable; its owners table is corrected to match.
- README: operating model section; release plan status.

---

## Release plan · 18 November 2026

- The operating model moves after Release 3 and is next, expected in late November 2026.
- Releases 4 to 13 move about one month later and are now given by month. The complete system is still planned well before the main obligations apply on 13 May 2027.

---

## v0.4.0 · Release 3: Prevent · 17 November 2026

### Added

- **Plan-check rules** (`policies/rego/prevent.rego`, with unit tests): every bucket and table carries `DataClass`, and a personal store names its register entry (Section 8(1)); every bucket has its public access block (Rule 6(1)(b)); personal buckets are versioned and personal tables have point-in-time recovery (Rule 6(1)(d)); log groups keep logs for at least a year (Rule 6(1)(e)); every stack stays in Mumbai. Each denial names its provision.
- **The gate** (`scripts/plan_check.sh`): plans a stack, checks the plan, and applies only a plan that passed, exactly as checked. conftest is pinned (`config/tool-versions.env`) and installed with a checksum check (`scripts/install_conftest.sh`).
- **Detective controls** (`terraform/modules/detective-controls`, stacks `workload/detective` and `sandbox/detective`): AWS Config records S3 buckets, DynamoDB tables and log groups and checks them with six managed rules matching the plan-check rules.
- **Fire drill** (`tools/drift_drill.py`): a bucket and a log group made by hand, flagged by AWS Config, then removed.
- **Four tests** (T12 offline; T13 to T15 live), with evidence records. Twenty-two tests in total.
- **Pull request check** (optional): the `plan` job in GitHub Actions, signed in through OpenID Connect with the read-only role `dpdp-github-plan` (`terraform/live/workload/ci-plan`). No access key is stored; pull requests from forks get no credentials.
- **Release 3 Guide** (`docs/RELEASE_3_GUIDE.md`), including "Beyond the code" (decisions, owners, the change procedure, evidence, effort) and how a company would run it.

### Changed

- **Guardrail** `buckets`: new statement `NoStoppingOrWeakeningDetection`; nobody in the workload account can stop, delete or change AWS Config. `policies/scp/README.md` gives the procedure for changing the detective controls.
- **Permission set** `PlatformEngineer`: gains `iam:PassRole` on the AWS Config service-linked role only, so an engineer can switch on the recorder. The role itself is created once with the AWS CLI.
- **Model company**: point-in-time recovery on the four tables; versioning on the two buckets.
- **State buckets** are tagged `DataClass = none` (`scripts/bootstrap_state_bucket.sh`, and Step 2 of the guide for existing buckets).
- The workload stacks accept an empty profile, so the same code runs in GitHub Actions.
- New setting `DPDP_PROFILE_WORKLOAD_ADMIN` in `config/local.env` (test T15).
- README: Release 3 section; the Prevent part of the system description now matches what is built.

---

## v0.3.0 · Release 2: Find · 7 November 2026

### Added

- **Personal data scanner** (`tools/discover.py`): reads every S3 bucket, DynamoDB table and CloudWatch Logs log group in the account, tagged or not, and compares every finding with the register. Each finding gets a verdict: expected, unexpected category or unregistered store. Reports hold masked values only, and no hashes of identifiers.
- **Detectors** (`tools/detectors.py`) for Aadhaar numbers, PANs, mobile numbers and email addresses, with two confidence levels: high when a value passes every validity check (the Verhoeff check digit for Aadhaar, the holder type for PAN), medium when it has the right format but fails a check.
- **Three planted problems, a fire drill** (`tools/plant_findings.py`), all synthetic: an Aadhaar number in support ticket notes, a marketing export in an untagged bucket, and PAN and mobile numbers in a debug log. The same script removes them.
- **Four tests** (T8 offline; T9 to T11 live), with evidence records. Eighteen tests in total.
- **Read-only access for the scanner**: the profile `dpdp-workload-auditor` (permission set `Auditor`) and the setting `DPDP_PROFILE_AUDITOR`.
- **Release 2 Guide** (`docs/RELEASE_2_GUIDE.md`), including "Beyond the code" (decisions, owners, the quarterly discovery procedure, evidence, effort, and discovery outside AWS) and how a company would run the scan.
- **Discovery plan template** (`templates/discovery-plan.xlsx`).

### Changed

- Every script and test opens with a header: what it does, why, who runs it, when, what it reads and writes, and whether it changes anything in AWS.
- Setup Guide, Part 5.2: the workload account id also goes into the new profile `dpdp-workload-auditor`.
- README: Release 2 section; the operating model added to the release plan.

---

## v0.2.0 · Release 1: Foundations, and know what you hold · 25 October 2026

### Added

- **AWS organisation** with five accounts in three organisational units: Security (log archive, audit), Workloads (workload) and Sandbox (sandbox), with the management account at Root. Sign-in through IAM Identity Center with multi-factor authentication; no IAM users or stored access keys; root credentials removed from member accounts and managed centrally.
- **Guardrails** (service control policies), attached in three stages and tested at each stage: Mumbai only; protection of the audit trail, the organisation and the root user; protection of the log and evidence buckets; denial of high-cost services.
- **Organisation trail** recording management events in every account and region, with log file validation.
- **Locked buckets** in the log archive account: logs kept for 365 days (Object Lock, governance mode); live test evidence in compliance mode; sandbox evidence for clean-room runs.
- **Account baseline** in each member account: account-level S3 public access block, default disk encryption, IAM Access Analyzer.
- **Model company** Fernleaf Finance (fictional): four DynamoDB tables and two S3 buckets, each tagged with its register entry, loaded with synthetic customers.
- **Personal data register** with checks that name the provision they enforce, run before every commit and on every pull request.
- **Customer summary**: one command lists every category of personal data held about a customer, with purpose, legal basis, vendors and retention, with Aadhaar and PAN masked.
- **Fourteen tests** (T1 to T7) with locked evidence records.
- **Pull request checks**: Terraform format, validation and lint; secret and misconfiguration scans; the register check and offline tests.
- **Guides**: the AWS and GitHub Setup Guide and the Release 1 Guide.
- **Demonstration**: a script that runs the checks live and produces the demonstration video from the results.

### Changed

- Release plan: Release 1 moved from 20 October 2026 to late October 2026, while AWS raised the organisation's account limit. Later releases moved by about one week. The plan now shows indicative timings instead of exact dates.
- README: Release 1 section added; release plan updated.
- Project standards (`docs/STANDARDS.md`): the commit message format now matches the trailers used in this repository (`Control`, `Release`, `Tested-by`, `Approved-by`), and the evidence record is described field by field as it is recorded.

### Security

- Third-party GitHub Actions are pinned to full commit identifiers, not version tags. The version tags of `aquasecurity/trivy-action` were taken over by an attacker in March 2026 and later deleted; the scan now uses v0.35.0 by commit identifier.

### Changed (26 October 2026)

- Setup Guide and Release 1 Guide rewritten for readers building in their own AWS account. Added: a "Before you start" section on account choice, cost, Free plan credits and what cannot be removed quickly; steps for starting from a standard AWS account, where Part 3.0 creates the organisation and IAM Identity Center in Mumbai; the code is now taken with `git clone`; removal steps for Release 1 (Release 1 Guide, Step 7) and for the whole build (Setup Guide, Part 11). Removed: steps that applied only to the author's own publishing.
- Removed the demonstration script and tool (`scripts/demo_release1.sh`, `tools/demo_release1.py`, `tools/assets/`) and the Pillow package they needed. They produced the author's announcement video and are not needed to run or test the release.
- README: how to run the release, cost and removal, and the IAM Identity Center limitation updated to match the guides.
- Comments in `config/local.env.example`, `notes/bootstrap-log.template.md`, `scripts/log_step.sh`, `tools/customer_summary.py` and two Terraform files updated to match the guides. Nothing the code does has changed, and no Terraform plan changes.

---

## v0.1.0 · Release 0: Blueprint · 14 October 2026

### Added

- **DPDP Obligations Matrix** (`blueprint/DPDP_Obligations_Matrix.xlsx`): a gap-analysis workbook covering the duties in the Act and the Rules, with the exact legal text, commencement dates, time limits, maximum penalties and ISO/IEC 27001:2022 Annex A references.
- **How to use the matrix** (`blueprint/HOW_TO_USE.md`).
- **Project standards** (`docs/STANDARDS.md`).

### Changed (15 October 2026)

- DPDP Obligations Matrix updated to version 3. Changes to control identifiers and rows are listed in its Identifier Change Log sheet.
