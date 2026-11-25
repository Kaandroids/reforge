# Approving a phase

Runs on `/reforge:approve`, typed by the user, when the current phase is
`in review`. The gate accepts an approval only within 30 minutes of that
command, in the session it was typed in, and for one phase only; if it
expires, ask the user to run it again. The phase
file says what its handoff contains.

If an earlier `/reforge:approve` was interrupted, check which steps below are
already done (the documents' status, the commit, `APPROVAL.md`, `HANDOFF.md`,
`STATUS.md`, the history entry) and continue from the first one that is not.

0. **Lint.** Run the lint. If it reports errors, list them, do not approve,
   and offer to fix them; the phase stays in review.
1. **Collect answers.** If the review page has questions the user has not
   answered in this conversation, ask them now, one question per item, with
   the recommendation from the review page as the first option. Record
   each answer as a history entry.
2. **Apply the answers.** Update the documents the answers affect. An answer
   that decides something about the new system becomes a project ADR from
   the Architecture phase on (`templates/adr.md`, status `proposed`, listed
   in the ADR index and on the review page), and the history entry links
   it.
3. **Mark the documents approved.** Set `status: approved` on the review page,
   on every document the phase produced, and on every project ADR its review
   page lists (`accepted`, also in the ADR index).
4. **Commit the documents.** Approval refers to commits, so the approved
   documents must be committed: the workspace's `docs_dir`, and the project
   ADRs in the new project, on the branches set in `.reforge.yml`. When the
   new project is its own repository these are two commits. Tell the user
   which files go into which repository before committing. If they refuse, stop: the phase stays in review.
5. **Write `phases/<phase>/APPROVAL.md`** from `templates/approval.md`, with
   the full hash of the workspace commit, and of the new project commit when
   the phase changed project ADRs in a separate repository, today's date, the git user name, the review
   revision, the user's answers and their comments verbatim.
6. **Write `phases/<phase>/HANDOFF.md`** from `templates/handoff.md`, as the
   phase file describes.
7. **Update `STATUS.md`:** the phase is `approved` with its date and commit
   hash; the current phase is the next one, `not started`.
8. **Record the approval** as a history entry linking `APPROVAL.md` and the
   history entries of this phase's answers.
9. **Commit** `APPROVAL.md`, `HANDOFF.md`, `STATUS.md` and the new history
   entries. **Push** the workspace, and the new project when its ADRs were
   committed and it has a remote. If a push fails, say so; the approval
   stands, but it exists only on this disk until pushed.
10. Tell the user the phase is approved and that `/reforge:start` starts the next
   one. Recommend starting it in a new session: the next phase reads only
   the handoff, so a clean context loses nothing.
