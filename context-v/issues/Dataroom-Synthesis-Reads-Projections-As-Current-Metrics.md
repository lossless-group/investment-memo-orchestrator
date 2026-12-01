---
title: "Dataroom Synthesis Reads Projections as Current Metrics"
lede: "A seed-stage dataroom's plan slide and illustrative one-pager became the memo's traction: a future account target was reported as today's customer count, an illustrative landing deal as the average deal size, and an out-year ARR projection as current ARR, all flagged high confidence."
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
category: Issues
tags: [Dataroom, Traction-Extractor, Financial-Extractor, Projections, Hallucination, Synthesis]
authors:
  - Michael Staton
augmented_with:
  - "Claude Code on Claude Opus 5.5"
site_uuid: 4e92c28a-58f3-41b9-8864-8517a0838273
hex_code: a1hrk5
status: Open
severity: High
type: Issues
---

# Dataroom Synthesis Reads Projections as Current Metrics

## What happened

A seed-stage deal with a handful of design customers added a dataroom: appendix
slides, a financial model, a one-pager and case studies. The dataroom synthesis
(`6-synthesis-report.md`) then listed, as current key metrics with high
confidence:

| Metric | What the synthesis reported | What the source actually was |
|---|---|---|
| Customer Count | N customers | a plan slide: "$X raised takes us to N accounts by <future quarter>" |
| ARR | five years out | the financial model's final projected year |
| Headcount | a modeled figure | a projection in the model |
| Average deal size | $Y | an illustration on the one-pager ("a $Y land grows to ...") |

The writer stated these as current traction in the Executive Summary,
Opportunity and Closing Assessment, and the scorecard scored Traction and Proof
against them. The validator noticed the figures did not reconcile with the
model's near-year ARR, but read it as the company's inconsistency, not the
pipeline's.

## Why it matters

This is the worst kind of error for a memo: a plausible, specific, confidently
sourced number that the company never claimed. At seed stage most dataroom
numbers are forward-looking, so the failure is the norm, not an edge case.

## Where to look

- `src/agents/dataroom/extractors/traction_extractor.py` and
  `financial_extractor.py`: extraction does not carry an as-of / projected
  flag per value, or drops it before synthesis.
- `src/agents/dataroom/dataroom_analyzer.py` (around the key-metrics roll-up):
  takes the first or largest value for `customer_count`, ARR and headcount
  without checking whether it is actual or projected.
- The financial extractor already notes that its cash values are projections
  (`3-financial-analysis.md`), so the signal exists in one extractor and is lost
  in the roll-up.

## Direction

Every extracted metric carries `basis: actual | projected | illustrative` and
an as-of date. The synthesis key-metrics table shows only `actual` values as
current; projections go to a separate plan table the writer may cite only as
the company's plan. Illustrative figures (worked examples on a one-pager) are
never metrics.

## Workaround used

The affected memo's sections were corrected by hand per the
`adhoc-edits-workflow` skill and the scorecard re-run on the corrected sections.
The dataroom reuse gate will reuse this run's analysis on the next run, so the
bad `6-synthesis-report.json` must be fixed or the analysis forced to rebuild.
