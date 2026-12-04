# What the GitHub ideas did and did not do for us (2026-12-04)

Two GitHub projects came up on 2026-12-04:

- DeerSpotter/Test PR 4 (the "RegionVault" experiment).
- vslavik/diff-pdf.

This note says what each one gave the hub, what it did not, and why. In short, PR 4's technique did not fit our data, but the ideas behind it led to the big speed-up of the native readers. Neither project could fix Harry's decoder problems, because those were wrong or missing readings, not slow ones.

## 1. DeerSpotter/Test PR 4 ("RegionVault")

### What the PR is

A CPU-only experiment. It cuts PDF pages into regions, keeps regions encrypted, and reads them with a simulated "gaze": OCR only where attention goes, caching what was read. It also measured prefetching (reading ahead on a predicted path).

### What we took and what it gave

| Idea from the PR | What we built | Result |
|---|---|---|
| Don't redo work you already did | Resumable search in natdec: snapshots instead of re-decoding the section for every candidate. Fast LZW that uses several cores. PyPy for feature_tree, pls and big GD&T reads. | 10186621c_r1-2.drw: GD&T 202 s → 3.9 s, tolerances 69 s → 2.5 s, identical output. This was the real gain of the day. |
| Cache by content | Section cache: a decoded section is stored under the SHA-256 of its bytes plus the decoder version (`speed/seccache.py`). | A repeat read of the same file: 1–4 s → 0.2–0.7 s, identical output. |
| Prefetch | Kept only for predictable paths: when a compare starts, fetch both iterations and their components at once. Not built yet (TODO). | Not measured yet. The PR itself showed that prefetching on guesses costs more than it saves. |

### What did not work, and why

**1. Region / record reuse between drawing iterations.** The PR's core trick is "this region did not change, so keep the old reading". We measured it on our files, and it doesn't hold for Creo native files:

- **Most bytes really do change.** Between 10186621c rev 1 and rev 3, only 14% of record bytes matched an old record anywhere in the file. Content-defined chunking gave the same picture: 13–19% shared.
- **The changes are content, not a save stamp.** The first difference sat at byte 107–316: a dimension count (50 → 64; Harry's file 46 → 66), or a tolerance format changed on most dimensions (10176959 r9-3 → r9-4).
- **Even unchanged records can't be reused.** The decoder numbers field types in the order it first meets them. When one early record changes, every later record starts from a different decoder state (the field tables split at field 51: 955 fields vs 751). A record with the same bytes decodes differently when the decoder arrives at it in a different state.
- **Where it could work, the gain is tiny.** 10176959 had 69% equal records and the same field table, but reuse could save at most about 0.3 s of a 1 s read. Getting identical output would also mean replaying each record's state changes at shifted positions. That's a lot of risk for 0.3 s.

So it wasn't built. The evidence is in docs/cad-gdt.md "Section cache".

**2. The section cache doesn't help a new iteration.** It hits only when the same bytes are read again. A new iteration has different bytes in DwgData, the section every reader needs, so it misses. It helps repeat reads (the same compare run twice, a report rebuilt, several tools on one file), not a first read of a new revision.

**3. The encryption and "gaze" parts solve a different problem.** They are about privacy and attention for OCR on PDFs. Our slow parts were native byte decoding, where there is no picture to look at. Region-level permissions may still be useful for the pilot later: share a title block and BOM without the geometry (TODO).

### Why none of it fixed Harry's problems

Harry's open items on 2026-12-04 were wrong or missing readings:

- rev 3 tables had no sheet;
- 9 dimension slots were unread;
- three wiring tables were not recognised.

Those came from decoder logic. One example: a byte pattern inside the data looked like a field definition, and it shifted every field number by one. A speed technique makes a wrong answer arrive faster; it can't make it right. They were fixed by finding and handling those cases (resync, the double scheme, column roles), checked with `native_regress` against the last commit on 557 drawings.

Speed did matter for Harry indirectly. Before the speed-up, one GD&T read of his drawing took over 3 minutes, so every debugging attempt was slow. At 4 s the agent could iterate.

## 2. vslavik/diff-pdf

### What it is

It renders each PDF page to a bitmap (Poppler and Cairo) and compares the bitmaps pixel by pixel. It has a colour tolerance and a per-page tolerance (a number of changed pixels allowed), marks changes in the page margin, writes an overlay PDF, and has a viewer for flipping between versions.

### Why it is mostly known to us

`drawing_visual_compare` already does the core of it, and from the native .drw (drawn with pview_batch) rather than only from PDFs: pixel diff, changed pixels grouped into regions, red and blue boxes, a zoom sheet.

### What we are taking (agent running on 2026-12-04)

- **Overlay picture:** old-only lines orange, new-only blue, unchanged grey.
- **Margin marks** next to each change, numbered.
- **A separate colour tolerance** for edge smoothing.
- **Not in diff-pdf:** line the sheets up before comparing (estimate the shift, cancel it), so a moved view is reported as "moved by (dx, dy)" instead of a delete plus an add. This is the biggest gain: without it, a shift of a few pixels flags everything.
- All image math on CUDA (PyTorch), then the Intel GPU, then numpy, with identical results across devices.

### What it can't do

It compares pictures, so it can only say "something changed here". Saying "dimension 2.50 became 2.55" needs the text and values with their positions, from the native decoders, matched between iterations. That is the next step after the decoder fixes.

## Lessons

1. Measure on our own files before adopting a technique. The reuse idea looked good and failed on Creo's decoder state; the measurement took an hour and saved building it.
2. Separate speed problems from correctness problems. Speed techniques help the agents iterate. Correctness needs decoder work and a regression check (`native_regress`).
3. Caching is only as good as how often the same bytes come back. It helps repeat reads, not new revisions.
4. Put the parallel parts on the GPU (image diffs, alignment, mesh distances, candidate scoring). Byte decoding stays sequential on the CPU and gets faster through PyPy and running files in parallel.
