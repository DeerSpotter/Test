# Comparing reviewed engineering revisions

Prepared for review. Runtime checks and benchmarks remain pending. These Python helpers operate inside a trusted service. The Hub's native Creo decoder is outside this repository.

## Compare approved selections

Use two v3 stores opened against trusted archive IDs and expected revisions. Obtain fresh grants independently from the policy service. Never accept a client-supplied grant list. Call the following inside the operator process.

```python
from regionvault.revisions import compare, approved_text

changes = compare(old, new, selected_old, selected_new, grants_old, grants_new)
public_lines = approved_text(new, selected_title_and_bom, grants_new)
```

Each selection contains opaque handles. The caller must verify the intended source digests and complete selection. Both dependency closures must pass before either group is read. Comparison output includes approved source locations. Keep it with reviewers authorized to see those locations.

For each measurement, include the usual reviewed field ID, alias, page, bounds and value. Set kind to measurement and include stable part, sheet, view and feature strings. Attach five direct leaf dependencies with distinct role strings named label, unit, condition, lower_offset and upper_offset. Use signed decimal strings for offsets relative to the nominal in the stated unit. Record identity must survive decoder renumbering. Native slot numbers and display aliases are unsuitable.

Results retain both revisions and evidence locations. Decimal comparison distinguishes representation changes from numeric changes. A precision change can affect implied tolerances. Review it. Changed units and conditions require interpretation. No unit conversion is assumed. A translated bounding box describes field placement only. It cannot prove unchanged geometry.

Denied means no release. ReviewRequired means resolve ambiguity, missing context or unmatched selections. Do not turn either outcome into an unchanged result. Duplicate detection covers selected roots only. Additions, deletions, moved sheet identities, nested dependencies and automatic matching remain manual. Verify source coverage separately.

For a restricted text response, mark each independently reviewed title or BOM leaf with the Boolean standalone_approved flag before sealing. The projection returns only approved string values in request order. Review the strings themselves for embedded sensitive content. This opt-in helper does not change other APIs. Restrict broader broker routes separately.

## Decoder integration

SectionCache accepts a deterministic decoder, version string and entry limit. Its read method takes whole section bytes, serialized incoming state, absolute offset and serialized external inputs. Include field tables, options, referenced component versions and interpretation settings. It returns immutable result bytes and outgoing state bytes. Restore the outgoing state before continuing. Use bypass=True when complete state cannot be captured. Recreate the cache on decoder upgrades.

Keep one instance per trusted worker and security domain. Entries are plaintext in memory, bounded by count only. Clear them when appropriate. Always authorize downstream release again. No cross-revision record splicing, native decoder changes or speed improvements are claimed.

## Pending validation

The synthetic cases in tests/test_revisions.py cover renumbering, context changes, movement, duplicate identities, denied dependencies, restricted output and cache state. When correctness testing is authorized, run python -m pytest -q tests/test_revisions.py from this directory. For later native validation compare cold, repeated and new revision reads against reviewed answers and full decoding, including outgoing state. Track missing fields independently of speed. Follow [agent instructions](AGENTS.md).
