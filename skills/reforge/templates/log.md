---
status: log
---
# <Project>: decision log

<!-- What happened between the agent and the user, in order. One entry each time
     the agent asks the user something, the user corrects the agent, or a phase
     changes status. Entries are never edited or removed; a later decision that
     changes an earlier one is a new entry pointing back to it.

     This log says who decided what and when. The documents it links say what
     the decision means: ADRs for design decisions, improvements.md for keep or
     fix decisions, the feature documents for everything else. -->

### L001 · <YYYY-MM-DD> · <Phase> / <step>

- **Found:** what the agent observed, with references.
- **Proposed:** the options the agent offered and its recommendation.
- **User said:** the user's answer, verbatim or closely quoted.
- **Decided:** the outcome in one sentence.
- **Recorded in:** the documents, ADRs or improvement ids this changed, or
  `None.`
- **Supersedes:** an earlier entry this replaces, or `None.`
