---
title: "Dataroom Extraction Drops a Cap Table and Reads Target ARR as Actual"
lede: "A null value stops cap table extraction, and a target ARR figure is reported as found revenue."
date_created: 2026-12-03
date_modified: 2026-12-03
status: Open
publish: false
site_uuid: 1f6ba9dd-6123-46c3-94ed-288dddeeed79
hex_code: x3x1hz
augmented_with:
  - Claude Code on Claude Opus 5.5
---

Seen on one justify run, 2026-12-03. Not fixed.

1. The cap table stage printed `unsupported operand type(s) for +: 'int' and 'NoneType'` and the run went on with no cap table. Likely cause, not confirmed with a traceback: `cap_table_extractor.py` sums `.get("shares", 0)` (line 592) and `.get("amount_invested", 0)` (line 731). The default does not apply when the key is present and null. An LLC list with unissued units has such nulls.
2. The traction stage reported a deck's future ARR target as found ARR.
3. The team stage listed fragments of bios as advisors.

Workaround used: correct figures in the deal JSON `notes`.
