# DocVault Playbook: driving the project from start to finish

> **Status:** Draft | **Owner:** Project lead | **Last updated:** 2026-12-14 | **Related:** repo docs; `docs/ROADMAP.md` is the source of truth for scope and order

## 0. How to use this playbook

- This is **your** operating guide: what to ask Claude Code, and what only you can do. It lives in the repository root and is registered in `docs/README.md`; reorder, tick boxes and add notes freely, but commit changes through a PR.
- **The repo docs always win.** Scope, order, requirements and decisions live in `docs/` (ROADMAP, REQUIREMENTS, ADRs, OPEN_QUESTIONS). If this file disagrees with them, fix this file.
- **Never record a decision only here.** Decisions go into the repo through Claude Code (ADR or OPEN_QUESTIONS), otherwise Claude cannot see them.
- If you ever move this file into the repo, it must be registered in `docs/README.md` and keep the header line above.

## 1. Golden rules

1. **One slice per session.** A slice is one item from `docs/ROADMAP.md`. Start a fresh Claude Code session for each.
2. **Plan, approve, then build.** Use plan mode. Read the plan before saying yes.
3. **Claude stops on open questions.** It must not guess anything listed in `docs/OPEN_QUESTIONS.md`.
4. **Every session ends the same way:** tests pass, `python scripts/check_markdown_index.py` passes, Claude lists the docs it changed, adds a CHANGELOG entry if scope changed, and gives you a "Your tasks" list.
5. **You apply cloud changes.** Claude writes Terraform and runs `terraform plan`; you read the plan and run `apply`. Never give Claude production credentials.
6. **Work on branches, merge through PRs, review the diff like code.**
7. **Cost check:** any new AWS resource must be checked against the $100/month budget (`docs/INFRASTRUCTURE.md` section 9, ADR-0007).
8. **Commit small and often.** A session's work should be one reviewable PR.

## 2. Prompt templates

### A. Start of project (read-only)

```text
Read CLAUDE.md and docs/README.md. Summarize the rules, the decisions made,
and what Phase 0 in docs/ROADMAP.md contains. Change nothing.
```

### B. Start of a slice

```text
Goal: <slice from docs/ROADMAP.md, with requirement IDs, e.g. FR-DOC-001 to 003>
Read the relevant docs first (REQUIREMENTS, ARCHITECTURE, DATA_MODEL, API_DESIGN, SECURITY).
Make a plan: files to create or change, tests, docs to update, AWS cost impact.
If you hit an open question or something ambiguous, stop and ask me.
Do not change anything until I approve the plan.
```

### C. Implement the approved plan

```text
Implement the plan. Backend, frontend and tests together (a vertical slice).
Every new endpoint needs permission tests (allowed and denied) and an audit event.
Update docs in the same change. Run tests and the Markdown check before you finish.
```

### D. End of session (always)

```text
Wrap up: confirm tests and scripts/check_markdown_index.py pass.
List every doc you changed and why. Add a CHANGELOG entry if scope or behavior changed.
Then give me a "Your tasks" list: each task with exact steps, where to do it
(console or CLI), the expected result, and what to tell you when done.
List anything you assumed or left undone.
```

### E. Fresh-eyes review (new session, before merging)

```text
Review the diff of this branch against main as a strict reviewer.
Check: permission enforcement via authorize(), audit events written, no secrets,
no file bytes through the API, tests cover denied cases, docs match code,
cost impact of any AWS change. Report problems; do not change files.
```

### F. Docs audit (every few slices)

```text
Compare docs/ with the code and infra as they exist now. List every place where
a doc is wrong, missing or stale (API_DESIGN, DATA_MODEL, INFRASTRUCTURE, TESTING,
DEVELOPMENT, CLAUDE.md commands). Fix them, run the Markdown check, and summarize.
```

### G. Record a decision

```text
We decided <decision>. Create the next ADR in docs/adr/, register it in
docs/README.md and docs/adr/README.md, update OPEN_QUESTIONS if it resolves one,
update any affected docs, and add a CHANGELOG entry.
```

### H. Bug fix

```text
Bug: <what happens, what should happen, how to reproduce>.
First write a failing test that reproduces it, then fix it. Check whether the same
flaw could exist elsewhere (especially permissions). Update docs if behavior changes.
```

## 3. The project, step by step

Legend: **Claude** = what Claude Code does. **You** = what only you can do. Always follow the order in `docs/ROADMAP.md` unless you change it as described in section 4.

### Step 0: Before writing code

**You**
- [ ] Extract the zip, add `.gitignore`, commit, push to GitHub (see the earlier instructions).
- [ ] Install: Docker, Git, Python 3.12, Node LTS, Terraform, AWS CLI, Claude Code.
- [ ] Decide on a **domain name** for production (see note below).
- [ ] Run prompt A.

> **Gap found after the question rounds:** production HTTPS on an ALB needs a certificate, which needs a domain you control. This was not asked earlier. Ask Claude Code to add it as the next open question (OQ-020) and record your answer: either buy or use an existing domain (Route 53 or elsewhere), or choose a different approach.

### Step 1: Phase 0, foundations

**Goal:** a deployable skeleton with working sign-in. Details in `docs/ROADMAP.md` Phase 0.

**You first (AWS safety and access)**
- [ ] Use or create the AWS account; enable MFA on the root user; do not use root for daily work.
- [ ] Set up AWS IAM Identity Center (SSO) or an admin IAM user with MFA, and an `aws sso login` profile for `ap-south-1`.
- [ ] Create **AWS Budgets** alerts manually at 80% and 100% of $100 before anything is built.
- [ ] Start the **SES production access request** in `ap-south-1` as early as possible (V-003); it can take days. You need a sender domain or address.

**Claude**
- Run the verification checks V-001 to V-005 and report which it could verify and which need you.
- Produce the monthly cost estimate (V-005); you compare it with the budget and answer OQ-019.
- Scaffold `backend/`, `frontend/`, `infra/`, `docker-compose.yml`, CI workflow, per-folder README files (registered in `docs/README.md`).
- Write Terraform for: state bootstrap, dev Cognito pool, then production network, RDS, S3, ECS, ALB, CloudFront, production Cognito pool.
- Implement sign-in end to end, `GET /me`, admin-invited users, and the audit event writer.

**You (apply and wire up)**
- [ ] Read each `terraform plan`; run `apply` yourself, one module at a time.
- [ ] Put the dev Cognito pool and client IDs into your local `.env` (never commit it).
- [ ] Create the GitHub branch protection rule on `main` (require CI to pass and a PR).
- [ ] Apply the GitHub OIDC role for CI and add the role ARN to GitHub settings as Claude instructs.
- [ ] Create the first Admin user in Cognito as Claude instructs.
- [ ] Review ADR-0005 and ADR-0007 results: promote to Accepted or supersede them (ask Claude Code, prompt G).

**Done when:** `docker compose up` works on a fresh clone; a signed-in user reaches an empty app through CI on an on-demand staging environment; budget alerts exist; V-001 to V-005 are recorded.

### Step 2: Phase 1, v1 release

**Goal:** all P1 requirements verified. Build in this order, one slice per session (prompts B, C, D, E):

1. **Folders and the permissions engine** (FR-ORG-001, FR-ACL-*). Insist on the full permission test matrix from `docs/TESTING.md`.
2. **Upload, download, versions, trash** (FR-DOC-*), including the S3, GuardDuty scan, SQS and worker pipeline.
3. **Tags, metadata fields, document types** (FR-ORG-003 to 005).
4. **Text extraction, Textract OCR, full-text search** (FR-SRCH-*).
5. **Admin screens (users, groups), hardening, performance pass.**

Each slice includes backend, frontend, tests and docs.

**You, during Phase 1**
- [ ] After slice 2: test uploading a harmless malware test file (the EICAR string) and confirm quarantine.
- [ ] After slice 4: try real scanned and digital documents; judge search quality.
- [ ] Before production: ask Claude to write `docs/RUNBOOK.md` (it is in the Planned table); read it and follow it once.
- [ ] Rehearse a database restore from backup (exit criterion).
- [ ] Time-boxed staging soak with real documents, then destroy staging to save cost.
- [ ] Approve the production release; apply production Terraform; check the first month's cost.

**Done when:** every exit criterion for Phase 1 in `docs/ROADMAP.md` is met.

### Step 3: Phase 2, preview, workflows, audit viewer

**Claude**
- First write `docs/WORKFLOWS.md` (sequential approvals only, in-app and SES email notifications); you review and approve before any workflow code.
- Then implement preview (PDF, images, text; Office to PDF), workflows, notifications, audit viewer with CSV export, and duplicate warning.

**You**
- [ ] Confirm SES production access is granted (V-003) before email goes live.
- [ ] Define one or two real approval flows to test with.
- [ ] Re-check the cost estimate: Office-to-PDF conversion adds worker time.

### Step 4: Phase 3, retention and compliance

**You first**
- [ ] Get actual retention rules from the business and answer OQ-012 (who is the Records Manager, which periods, any legal drivers).

**Claude**
- Write `docs/RETENTION.md`, then implement retention policies, legal holds, disposition review queue and reports. Legal hold must block every deletion path, including Admin permanent delete.
- Write `docs/USER_GUIDE.md`.

### Step 5: Ongoing operations

- [ ] Monthly: review the AWS bill against the budget; ask Claude (prompt F) for a docs audit.
- [ ] Monthly: merge dependency updates; check scan results in CI.
- [ ] Quarterly: test a database restore; review IAM roles; revisit ADR-0007 upgrade path (Multi-AZ RDS first) if budget or usage grew.

## 4. If the order has to change

You are free to reorder. Do it this way:

1. Tell Claude Code what you want to change and why.
2. Ask it to check the hard dependencies below and propose the new order.
3. Have it update `docs/ROADMAP.md` and add a CHANGELOG entry (prompt G if it is a real decision). Then update this playbook.

**Hard dependencies (do not reorder)**
- Phase 0 verification checks before building the infrastructure they affect.
- Cognito sign-in before any protected endpoint.
- The permission engine (`authorize()`) before any endpoint that reads or changes documents.
- The audit event writer before any state-changing endpoint.
- The upload pipeline (slice 2) before extraction and search (slice 4).
- `docs/RUNBOOK.md`, backup restore rehearsal and budget alerts before production go-live.
- `docs/WORKFLOWS.md` before workflow code; `docs/RETENTION.md` and OQ-012 before retention code.

**Flexible**
- Order of slices 3 and 5 relative to others, and moving the Phase 2 audit viewer or preview earlier, as long as the dependencies above hold.

## 5. When things go wrong

| Situation | What to do |
| --- | --- |
| Claude guesses an answer to an open question | Stop it, point to `docs/OPEN_QUESTIONS.md`, answer it, and have it record the decision (prompt G) |
| The session gets long and Claude loses track | Finish the current step, commit, start a new session; the docs carry the context |
| Docs and code disagree | Run prompt F; fix the docs in the same PR as the code |
| CI fails | Paste the failing step output into the session and ask for a fix with a test |
| Claude asks for production credentials or to disable a guardrail | Say no. Ask for the exact commands and run them yourself, or review a plan |
| AWS cost spikes | Check AWS Budgets and Cost Explorer; ask Claude to find the cause in the Terraform and usage; destroy staging if left running |
| You are unsure whether a change is safe | Run prompt E in a fresh session before merging |

## 6. Progress tracker

- [ ] Repo created and first commit pushed
- [ ] Tools installed; prompt A run
- [ ] Domain decision recorded (OQ-020)
- [ ] AWS account, MFA, SSO, budget alerts
- [ ] SES production access requested
- [ ] V-001 to V-005 verified and recorded
- [ ] OQ-019 (budget scope) answered
- [ ] Phase 0 done
- [ ] Phase 1 slice 1: folders and permissions
- [ ] Phase 1 slice 2: upload, versions, trash, scan pipeline
- [ ] Phase 1 slice 3: tags, metadata, types
- [ ] Phase 1 slice 4: extraction, OCR, search
- [ ] Phase 1 slice 5: admin screens, hardening, performance
- [ ] RUNBOOK written and restore rehearsed
- [ ] Production live (Phase 1 done)
- [ ] WORKFLOWS.md approved; Phase 2 done
- [ ] OQ-012 answered; RETENTION.md approved; Phase 3 done
- [ ] USER_GUIDE written

## 7. My notes

(Free space for your own notes. Remember: decisions belong in the repo, not here.)
