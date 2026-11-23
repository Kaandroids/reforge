# Approving a phase

Runs on `/reforge approve` when the current phase is `in review`. The phase
file says what its handoff contains.

0. **Lint.** Run the lint. If it reports errors, list them, do not approve,
   and offer to fix them; the phase stays in review.
1. **Collect answers.** If the review page has questions the user has not
   answered in this conversation, ask them now, one question per item, with
   the recommendation from the review page as the first option. Log each
   answer.
2. **Apply the answers.** Update the documents the answers affect. An answer
   that meets the ADR criteria in `conventions.md` becomes an ADR
   (`templates/adr.md`, status `proposed`, listed in `adr/README.md`,
   linking its log entry).
3. **Mark the documents approved.** Set `status: approved` on the review page,
   on every document the phase produced, and on every ADR it proposed
   (`accepted`).
4. **Commit the documents.** Approval refers to a commit, so the approved
   documents must be committed. Tell the user which files will be committed
   and commit only `docs_dir`. If they refuse, stop: the phase stays in review.
5. **Write `phases/<phase>/APPROVAL.md`** from `templates/approval.md`, with
   the full hash of that commit, today's date, the git user name, the review
   revision, the user's answers and their comments verbatim.
6. **Write `phases/<phase>/HANDOFF.md`** from `templates/handoff.md`, as the
   phase file describes.
7. **Update `STATUS.md`:** the phase is `approved` with its date and commit
   hash; the current phase is the next one, `not started`.
8. **Log the approval:** append an entry linking `APPROVAL.md` and the log
   entries of this phase's answers.
9. **Commit** `APPROVAL.md`, `HANDOFF.md`, `STATUS.md` and `log.md`.
10. Tell the user the phase is approved and that `/reforge` starts the next
   one. Recommend starting it in a new session: the next phase reads only
   the handoff, so a clean context loses nothing.
