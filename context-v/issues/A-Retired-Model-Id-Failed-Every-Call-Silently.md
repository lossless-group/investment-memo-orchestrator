---
title: "A Retired Model ID Failed Every Call, Mostly Silently"
lede: "claude-sonnet-4-5-20250929 was retired on 2026-11-30. The pipeline named it in .env and in about thirty hard-coded places, so every model call failed on both the Claude Code seat and the API, and most agents logged a warning and carried on with empty output until the validator raised."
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
tags: [Model-Retirement, LLM-Provider, Silent-Failure, Dataroom, Configuration]
authors:
  - Michael Staton
augmented_with:
  - "Claude Code on Claude Opus 5.5"
site_uuid: d8d6a7f8-0a2f-45e4-a78c-e922ee0df8da
hex_code: v6oqps
status: Open
severity: High
type: Issues
---

# A Retired Model ID Failed Every Call, Mostly Silently

## What happened

A re-run of an existing deal on 2026-11-30, with a dataroom newly added, ran 27
of 33 nodes and died at `validate`:

```
ValueError: Validation call failed: NotFoundError: Error code: 404 -
'model: claude-sonnet-4-5-20250929 was not found. It was retired on 2026-11-30.'
(provider=api)
```

The validator was only the first agent that raised. Before it:

- Every `llm_provider.complete()` call first tried the Claude Code CLI with
  `--model claude-sonnet-4-5-20250929`. The CLI exits 1 with zero tokens for a
  retired model, so each call retried once, then fell back to the API, which
  returned 404.
- The dataroom extractors (cap table, financial, traction, team) logged
  "LLM call failed" and returned empty results. The run carried on.
- Section research reported every section "regenerated" at three-second
  intervals: no synthesis actually happened.
- A `7-<deal>-v0.0.3.md` was assembled from whatever the writer produced on
  that footing.

## Why

- `.env` and `.env.example` set `DEFAULT_MODEL=claude-sonnet-4-5-20250929`.
- About thirty modules hard-code the same ID, either as the
  `os.getenv("DEFAULT_MODEL", ...)` fallback or as a literal `model=` (the four
  dataroom extractors, the deck analyst's `_VISION_MODEL`, the citation
  corrector, `llm_provider._via_api`). Four more name `claude-sonnet-4-20250514`.
- The API fallback also sent `temperature=0` and read `response.content[0].text`.
  The replacement Sonnet rejects non-default sampling values with a 400 and
  thinks by default, so its first content block is not text.

## Two defects, not one

1. **The model ID is scattered.** One retirement needs a thirty-file change.
   There should be one constant (or the env var alone), read everywhere.
2. **A failed model call is not a failed stage.** Extractors and researchers
   that get no completion log a warning and return empty data, so a run with
   *no working model at all* proceeds to assemble a memo. A provider error that
   is the same for every call (404 model not found, 401) should stop the run at
   the first call, not at node 28.

## Fix applied 2026-11-30

- Every `claude-sonnet-4-5-20250929` and `claude-sonnet-4-20250514` reference in
  `src/` and `cli/` now names `claude-sonnet-5-5`; `.env.example` likewise.
- `llm_provider._via_api` no longer sends `temperature`, and returns the first
  text block rather than block 0.

Defect 1 is reduced but not removed (the literal still appears in many files).
Defect 2 is untouched.
