---
title: "DDQ and DDQ Call Notes as a Paired Input"
lede: "A due-diligence questionnaire and the notes from the call where the founders answered it are one input, not two documents. The pipeline should treat them as a question-and-answer pair, not as an unanswered question list and a loose transcript."
date_created: 2026-11-30
date_modified: 2026-11-30
date_authored_initial_draft: 2026-11-30
date_authored_current_draft: 2026-11-30
date_authored_final_draft:
date_first_published:
date_last_updated: 2026-11-30
at_semantic_version: 0.0.0.1
usage_index: 1
publish: false
category: Specification
tags: [Due-Diligence-Questionnaire, DDQ, Founder-Answers, Call-Notes, Dataroom, Pipeline-Inputs]
authors:
  - Michael Staton
augmented_with:
  - "Claude Code on Claude Opus 5.5"
site_uuid: d8079aae-cf14-4aac-ad47-da6e523512fb
hex_code: o45xky
status: Draft
summary: >
  Flags a gap, not yet a design. Today the DDQ is a deal-config pointer
  (`diligence_questionnaire`) that no agent reads, and the call notes that answer
  it are dropped into the dataroom as an ordinary document. The pair should enter
  the pipeline together, with each answer tied back to its question and carrying
  founder-reported provenance.
---

# DDQ and DDQ Call Notes as a Paired Input

## Why care?

The DDQ is where the analyst writes down what the deck and the web could not
answer. The call that follows, and any written answers sent after it, is the
richest founder-sourced material a memo gets. The two only mean something
together: an answer is useless without the question it answers, and an
unanswered question is exactly the open item a memo should surface.

## What happens today

Seen on a recent deal:

- The final DDQ (as sent to the company) lands in `inputs/` and is referenced by
  `diligence_questionnaire` in the deal JSON. No agent reads that field.
- The call notes (Granola export) and the founders' written follow-up answers
  were moved into `inputs/<Deal>-Dataroom/` by hand, because the dataroom
  extractors are the only path by which `inputs/` material reaches the writer.
- The DDQ itself was kept *out* of the dataroom on purpose: a question list read
  as an ordinary document would be mined for "facts" that are only the
  analyst's hypotheses.

So the answers arrive without their questions, the questions never arrive, and
nothing records which questions are still open.

## What the pairing should mean

Not designed yet. Directions to weigh when this is picked up:

1. **One input, two halves.** A deal declares the pair together, e.g. a
   `diligence` block in the deal JSON naming the questionnaire and one or more
   answer sources (call notes, written answers, follow-up emails), each dated.
2. **Answer matching.** An agent maps each answer back to its question, and marks
   questions answered, partly answered, deferred ("premature to share"), or open.
3. **Provenance.** Everything from the answer half is founder-reported and should
   be cited as such, distinct from dataroom documents and web sources.
4. **Section routing.** DDQ sections usually line up with memo sections (round,
   team, GTM, competition, market timing). Answers should route to the section
   that asked, rather than through generic dataroom extraction.
5. **Open questions as output.** Unanswered questions are a diligence artifact in
   their own right: a list for the next call, and input to the Risks section
   under the firm's register rules.
6. **Scrubbing off-deal content.** Call notes drift into unrelated topics (other
   initiatives, personal follow-ups). The pairing step is the natural place to
   drop anything that answers no question, rather than relying on hand edits.

## Out of scope here

- Building it. This file exists so the pairing is not lost while the current
  workaround (answers in the dataroom, questions outside it) stands.
- DDQ authoring itself. See the `ddq-questions-self-contained` convention for how
  questions are written.

## Related

- [[Reuse-and-Augment-Research-Across-Runs]]: a new answer set should augment, not
  trigger a full re-run.
- [[Agent-Sequencing-For-Deals-We-Already-Have-Content-On]]: answers arriving
  after a draft exist is the common case for this pairing.
- [[Deals-With-Successive-Datarooms-Have-No-First-Class-Support]]: the same
  "material arrives in waves" problem, for dataroom documents.
