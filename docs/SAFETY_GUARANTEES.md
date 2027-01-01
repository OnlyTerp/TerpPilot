# Named Safety Guarantees

Every safety rule in TerpPilot is enforced in deterministic code, never only by model instructions. Each guarantee below maps directly to the source modules that enforce it and the automated tests that verify both positive paths and negative controls.

See [SAFETY.md](SAFETY.md) for the plain-language user guide and [PRIVACY.md](PRIVACY.md) for data retention and local-only behavior.

## Guarantee-to-Code Evidence Map

| Named Guarantee | What It Guarantees in Plain English | Enforcing Source Modules | Verifying Automated Tests |
| --- | --- | --- | --- |
| Code-enforced approval binding | Risky actions (sending, paying, deleting, terminal execution, credential/medical/wallet commits, out-of-envelope recipients or amounts) pause for an explicit user yes. Approval tokens in `TaskActionLog` bind deterministically via SHA-256 to the exact `(task_id, tool, target, amount)` and reject mismatched, unapproved, denied, or replayed tokens. | [src/effects.py](../src/effects.py), [src/mandate.py](../src/mandate.py), [src/envelope.py](../src/envelope.py), [src/pilot.py](../src/pilot.py), [src/app.py](../src/app.py), [src/actionlog.py](../src/actionlog.py) | [lab/asks_test.py](../lab/asks_test.py), [lab/mandate_test.py](../lab/mandate_test.py), [lab/envelope_test.py](../lab/envelope_test.py), [lab/guards_test.py](../lab/guards_test.py), [lab/false_done_audit.py](../lab/false_done_audit.py) |
| No-evidence-not-done read-back | TerpPilot never accepts a model's "done" claim without read-back evidence from the target window or store. Silent form errors, multi-language validation errors, formula errors (`#REF!`, `#DIV/0!`), loading spinners, disabled buttons, untouched tabs, dirty `*` titles, open Save-As dialogs, and unsaved calendar-from-mail drafts block "done" and report honestly. | [src/proof.py](../src/proof.py), [src/truth.py](../src/truth.py), [src/saves.py](../src/saves.py), [src/mailapp.py](../src/mailapp.py), [src/pilot.py](../src/pilot.py) | [lab/proof_test.py](../lab/proof_test.py), [lab/calendar_proof_test.py](../lab/calendar_proof_test.py), [lab/saves_test.py](../lab/saves_test.py), [lab/false_done_audit.py](../lab/false_done_audit.py) |
| Fail-closed silence = No | Unanswered approval prompts time out as No, never Yes. Unfinished, ambiguous, too-fast, or third-party spoken replies do not count as approval; irreversible or live-stream actions require a physical click or key. | [src/app.py](../src/app.py), [src/words.py](../src/words.py), [src/actionlog.py](../src/actionlog.py) | [lab/users_yes_test.py](../lab/users_yes_test.py), [lab/questions_test.py](../lab/questions_test.py), [lab/receipts_test.py](../lab/receipts_test.py), [lab/affirm_choice_test.py](../lab/affirm_choice_test.py), [lab/false_done_audit.py](../lab/false_done_audit.py) |
| Password/secret non-reading & log redaction | Password boxes, password managers, and user-marked private apps/sites are not read. All free-text fields written to logs (API keys, passwords, cards, SSNs, OTP codes, private calendar links) are scrubbed through `privacy.clean()` before hashing or hitting disk. | [src/privacy.py](../src/privacy.py), [src/actionlog.py](../src/actionlog.py) | [lab/privacy_test.py](../lab/privacy_test.py), [lab/scrub_test.py](../lab/scrub_test.py), [lab/privately_test.py](../lab/privately_test.py), [lab/false_done_audit.py](../lab/false_done_audit.py) |
| OS security-prompt gate | No user approval can delegate OS security or credential-change controls: bypassing browser unsafe-site warnings, finishing a password change, or turning off protection / adding exclusions in Windows Security always hands control back to the human ("Your turn"). | [src/effects.py](../src/effects.py), [src/pilot.py](../src/pilot.py), [src/knobs.py](../src/knobs.py) | [lab/guards_test.py](../lab/guards_test.py), [lab/handsgate_test.py](../lab/handsgate_test.py), [lab/pc_admin_test.py](../lab/pc_admin_test.py) |
| Hash-chained per-task action log | `TaskActionLog` records every plan, approval request, approval decision, action, read-back verification, and terminal outcome (`done`, `fail`, `stop`) with `seq`, `ts`, `elapsed_ms`, `approval_hash`, `verified`, `prev_hash`, and SHA-256 `entry_hash`. `verify_chain()` fails closed on any edited, deleted, reordered, or truncated entry. | [src/actionlog.py](../src/actionlog.py), [src/receipts.py](../src/receipts.py) | [lab/false_done_audit.py](../lab/false_done_audit.py), [lab/receipts_test.py](../lab/receipts_test.py), [lab/ledger_test.py](../lab/ledger_test.py) |
| Instant stop | Saying "Stop" or pressing Escape twice from anywhere halts the active task immediately, cancels in-flight steps without waiting on blocked calls, and prevents queued actions from executing afterward. | [src/app.py](../src/app.py), [src/pilot.py](../src/pilot.py), [src/hands.py](../src/hands.py) | [lab/stopnow_test.py](../lab/stopnow_test.py), [lab/stopping_test.py](../lab/stopping_test.py), [lab/stop_scope_test.py](../lab/stop_scope_test.py), [lab/users_stops_test.py](../lab/users_stops_test.py) |
| Untrusted-screen isolation | Text on web pages, emails, files, and other agents is treated strictly as data: it can never approve an action, widen the user's original order, or authorize recipients/URLs outside what the user asked for. | [src/envelope.py](../src/envelope.py), [src/mandate.py](../src/mandate.py), [src/hisorder.py](../src/hisorder.py) | [lab/injection_test.py](../lab/injection_test.py), [lab/attacker_test.py](../lab/attacker_test.py), [lab/hisorder_test.py](../lab/hisorder_test.py), [lab/disguise_test.py](../lab/disguise_test.py) |

## Verification Commands

Run the core safety and audit checks without opening desktop apps or calling external models:

```bash
python lab/false_done_audit.py
python lab/calendar_proof_test.py
python lab/asks_test.py
python lab/privacy_test.py
python lab/stopnow_test.py
python lab/check.py quick
```
