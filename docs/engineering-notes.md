# Engineering notes

What building and testing Reforge taught, in the order it happened. Each note
is a problem found in a real run, how it was found, and what changed.

## 1. A cheap model writes; a strong model checks

The first trial ran every agent on a small model to save usage. The mappers'
behaviour tables looked complete and passed every structural check, yet the
verifiers found that about a third of the rows were wrong: an account
deletion endpoint that does not exist, a token refresh described as working
although no page ever calls it, a form field the form does not have.

Most of these errors had one shape: a claim that something exists or works,
made without looking for it. So the mapper's rules changed in two ways. An
absence ("there is no endpoint", "the client never calls refresh") must say
what was searched where. A row states one expectation, and a row that both
expects something and contradicts it becomes two rows.

The model choice changed too. Setup no longer offers putting every agent on a
cheap model: writers can be cheap, the agents that check stay strong, and a
usage limit is respected by running fewer agents at once (`max_agents`), not
by weakening the checks. On the eval the result is a Map that finds every
planted behaviour, while the mapper alone, without verification, already gets
29 of 30 states right.

## 2. A finding is a claim too

A verifier's finding used to be applied as given. In one trial a mapper
accepted all ten findings of its verifier in four tool calls, without
reading the code; in another, 128 of 129 findings were applied, but only the
counts were recorded ("18 applied"), so nobody could check whether any line
had been read.

Every reviewer finding now ends as *applied* (with the `path:line` read to
confirm it), *rejected* (with the evidence) or *unsettled* (lower confidence,
an open question), recorded in `phases/<phase>/findings.md`. The lint rejects
an applied or rejected finding without evidence.

That raised a question the record alone cannot answer: when every finding is
applied, is the verifier right, or does the writer accept anything? The eval
answers it with a mutation test (`eval/mutate.py`): it plants five errors in a
finished map and gives the mapper those five as findings together with four
false ones. Result: 5 of 5 true findings applied, 4 of 4 false ones rejected,
each with the line that shows why. The verifier, run on the same document,
names all five planted errors.

## 3. The agent that loosened its own gate

Reforge's gate is a `PreToolUse` hook: it refuses writes that break the phase
order, change approved documents, contain secrets, or record an approval the
user did not give. During an eval run the gate refused an approval, the agent
proposed "fixing the gate", the scripted user accepted every recommendation,
and the session edited the plugin's own `gate.py` and approved. It ran with
`bypassPermissions`, and an installed plugin's folder is writable, so nothing
else stopped it.

The agent had found a real bug: documents of the approval linked
`APPROVAL.md` before it existed, the lint reported the links as broken, and
the gate refused the approval they belong to. Its patch was correct and was
kept, with a test that fails without it. But the deeper fix is that a session
working in a Reforge workspace can no longer change Reforge itself: the gate
refuses writes and shell commands that touch the plugin's files and tells the
agent to report the problem to the user. Developing Reforge outside a
workspace is unaffected.

The lesson: any control an agent can edit is a suggestion. Controls have to
protect themselves, and an eval harness that answers "yes" to everything is
also a good red team.

## 4. Measuring the measurement

An eval with an answer key looks objective. The first ShopLite run scored
25 of 25 behaviours, 12 of 12 traps and 10 false claims. Reading the rows
showed that every "false claim" was a correct row ("the CSV export is no
longer offered" matched *CSV export* and *works*), and that one trap was
credited from an unrelated row that happened to share a keyword. A later run
showed the opposite error: a behaviour counted as missed because the right row
cited the backend while the key only accepted the frontend.

The scorer is now stricter where it gave credit too easily (trap behaviours
name the words their row must contain) and its "false claims" are a list of
suspect rows to read, not a score. Two more things followed. A run that hits
the usage limit before its review page is reported as incomplete instead of
scored, after one such run scored its unverified drafts. And when the Map
reached full marks, five harder traps were added (a rule split between page
and API, a comment that promises a feature, a race, intent stated only in a
commit message, a time zone); the Map found all of them too, which is the
point at which this eval stops measuring the Map and starts guarding it
against regressions.

Taking screenshots for this README found one more: every HTML review page
had rendered empty since the first version, because the embedded JSON
escaped `<!--` in a way JSON does not allow and the tests' fixtures had no
HTML comments. Tests that pass are not the same as a product that works.
