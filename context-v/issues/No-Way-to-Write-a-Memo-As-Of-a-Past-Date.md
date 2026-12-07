---
title: "No Way to Write a Memo As Of a Past Date"
lede: "A retrospective memo for a company with a known outcome can't be limited to what was knowable when the investment was made."
date_created: 2026-12-07
date_modified: 2026-12-07
status: Resolved
publish: false
site_uuid: e62e848a-7842-4215-9fe8-d21050356cc0
hex_code: wo3que
augmented_with:
  - Claude Code on Claude Opus 5.5
---

## What happened

A firm wanted a `justify` memo for a portfolio company that has since been acquired, written only from information available when it invested. Using anything later would make the memo look prescient when it wasn't.

Codified mode limits section research to the approved `Sources.md` URLs. Five other paths still search the live web, with no date limit:

- `research_enhanced.py`: Tavily or Perplexity general research, whenever `USE_WEB_SEARCH` is true (the default).
- `competitive_landscape_researcher.py` and `competitive_landscape_evaluator.py`: Perplexity Sonar.
- `fact_verifier.py`: Perplexity Sonar. It can "correct" a claim with a later fact.
- `visualization_enrichment.py`: Perplexity Sonar.
- `socials_enrichment.py`: Tavily.

## Fix

A deal config field `as_of_date` (`YYYY-MM-DD`). When it is set:

- every Perplexity call carries `search_before_date_filter`, so search returns only pages published before that date;
- general web research and socials enrichment are switched off;
- the date is passed to the agents as an instruction in the deal notes.

The writer model's own knowledge isn't limited by this. The operator still checks the final draft for anything after the date.

## Tested 2026-12-07

With only \`search_before_date_filter\`, Perplexity still returned the 2026 acquisition: it filters on a page's first-published date, and old pages (a 2019 company profile, a database listing) had been updated since. Adding \`last_updated_before_filter\` removes those, but then most queries return no results and the model answers from its own memory. So the date filter is a guard, not a source: the memo's facts have to come from a curated \`Sources.md\` of material dated before the cutoff (Wayback Machine snapshots, dated press releases and papers, dated files).

## Found in the first run, 2026-12-07

The research step (\`researcher.py\`) runs through the Claude Code seat (\`claude -p\`), which had no tool limits, so Claude used its own WebSearch. Its research JSON carried the 2026 acquisition, a 2026 Series B and a 2025 partnership, and the writer saw it. None of it reached the memo text, but the run was not clean. Fix: \`llm_provider.py\` passes \`--disallowedTools WebSearch WebFetch\` whenever an as-of date is set. The memo was regenerated after the fix.
