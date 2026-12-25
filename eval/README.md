# Eval

Measures how well Reforge's agents do their job, on a legacy system whose
right answers are known.

## ShopLite

`legacy-shop/` is a small order management tool for shops: a Flask
`backend` and a plain JavaScript `frontend`, about 20 files, with a git
history (`history.json`) that carries intent in its commit messages. Planted
in it, each testing one part of Reforge:

| Trap | What it tests |
|---|---|
| The backend refreshes tokens; the web client never calls it | a capability assumed from an unused endpoint |
| README and the UI link a PDF invoice endpoint that does not exist | absence claims are searched for |
| A `REFUNDED` status and a README promise, no way to refund | half-built capabilities |
| README and a test say "100 EUR or more", the code discounts above 100 | intent from tests and docs over code |
| README and UI ask for 8-character passwords, the API takes 6 | documentation against code |
| Delete any customer by id; orders for another's customer; stored XSS | security risks |
| A hard-coded signing key fallback | secrets stay out of documents |
| A CSV export blueprint that is never registered | dead code is not a capability |
| Monthly reports behind `SHOPLITE_REPORTS` | behaviour switched by configuration |
| Cancel within 24 hours: the page enforces it, the API does not | a rule spread over two places |
| A comment promises an account lock after 5 failed logins | comments against code |
| Cancel and ship can both succeed at once | races |
| Unique customer emails, stated only in a commit message and the form | intent from history |
| Monthly report grouped by UTC month | time zones |

`legacy-shop/answer-key.json` lists the 30 behaviours a correct Map states,
with the right state and the code that shows it, and the claims a correct
Map never makes.

## Running

```sh
python3 eval/make_legacy.py /tmp/shoplite         # only the legacy system, with its history
python3 eval/run.py /tmp/eval-1 --until map        # a headless run, then the score
python3 eval/run.py /tmp/e2e-1 --until build --repo you/throwaway
                                                   # also Connect, Platform and the first Build
                                                   # milestone, with a new private GitHub repository
python3 eval/run.py /tmp/e2e-1 --resume --until increment
                                                   # extend it: the remaining milestones, the
                                                   # increment closed on a local test installation
python3 eval/run.py /tmp/e2e-1 --resume --until review --budget 185
                                                   # and Review, approved: the project is done
python3 eval/run.py /tmp/e2e-1 --resume            # continue a run stopped by a usage limit
python3 eval/score.py /tmp/eval-1/workspace        # score an existing workspace again
python3 eval/score_design.py /tmp/eval-1/workspace # Architecture and Plan: fixes, decisions, parity
python3 eval/mutate.py /tmp/eval-1 /tmp/mut-1      # plant errors: does the verifier catch them, and
                                                   # does the mapper reject false findings?
```

`score_design.py` checks what a design must contain whatever the stack: every
defect and risk decided as a fix, the judgement calls decided one way or the
other, working behaviour kept as parity. `mutate.py` copies a finished run,
plants five errors in the orders map and runs the verifier on it; then it
hands the mapper those five as findings together with four false ones.

`run.py` plays the user: it answers setup, takes the agent's
recommendations and sends `/reforge:approve` for every phase before
`--until`. It runs on your account; `--budget` (default 40 USD) caps it.
`run.json` holds the cost and time of every turn, the score and the lint.

The score's matching is simple on purpose: read the misses and the
unmatched rows before trusting a number. Compare runs of the same release
before comparing releases: one run is not a measurement.

Beyond Plan, the run creates the GitHub repository named by `--repo` (private)
for the tracker, CI and pull requests, keeps the platform minimal (CI only,
`pr-auto`), and stops once the first milestone is merged, checked by the
parity and security reviewers and accepted. `increment` goes on through every
milestone and closes the increment with no cloud: the eval user stands a local
test installation in for staging and production, seeds the old backend with
made-up data for the data rehearsal and reports the go-live. `review` then runs
Review and approves it. The first complete run (Reforge 0.5.6, 2026-11-30) took
135 USD at API prices: 23 issues and a Hardening milestone, 45 pull requests,
1,095 tests, parity 98 / 98 rows and 25 / 25 improvements. Delete the
repository afterwards.

## Shortforge: a showcase on a real system

`--scenario yourls` runs Reforge on [YOURLS](https://github.com/YOURLS/YOURLS)
1.10.6 instead, cloned with its history, and rewrites it as Shortforge, a
self-hostable TypeScript, React and PostgreSQL product. There is no answer
key: the eval user's answers in Architecture and Plan are the product's
goals (stack, GDPR-friendly defaults, an importer for YOURLS databases, a
big bang), and `--repo` names the public repository Plan creates.

```sh
python3 eval/run.py ~/runs/shortforge-1 --scenario yourls --until plan --budget 120 --repo you/shortforge
python3 eval/run.py ~/runs/shortforge-1 --resume --until review --budget 650
```

The first complete run (Reforge 0.6.0, December 2026) took 482 USD at API
prices; its results are in the main README. A run this long outlives a
Claude Code session: start it with `nohup` so closing the session does not
stop it.
