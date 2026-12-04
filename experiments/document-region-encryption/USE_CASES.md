# RegionVault use cases

RegionVault explores how an AI assistant or document viewer can retrieve the smallest useful part of an authorized document. A useful answer often needs several regions. For example, a measurement may require a row label, column heading, unit, test condition and revision on different pages.

These are proposed applications. Existing experiments demonstrate individual components on limited workloads. No production integration, customer deployment or industry compliance is implied.

## Recommended first pilot

Start with engineering change review in a read-only PLM sandbox. It combines a common business question, a measurable manual baseline and a realistic reason to jump between distant document regions.

**Example request.** Which inspection characteristics changed between revisions B and C, and which work instructions cite the old limits?

1. Resolve the exact part, revisions and release status. Disambiguate reused identifiers before retrieving values.
2. Locate changed dimensions and follow reviewed references to units, tolerances, applicable variants and inspection instructions.
3. Check authorization for each dependency. When a required region is unavailable, mark the comparison incomplete without revealing restricted content.
4. Return old and new values with page references and revision identifiers. Flag uncertain OCR or conflicting records for review.
5. Let an engineer confirm the result. Keep source records and release decisions under the existing PLM workflow.

A useful acceptance test includes unchanged dimensions, a unit conversion, a superseded instruction, a missing revision and a denied dependency. Compare with an independently reviewed change list. Report missed changes, false changes, unsupported conclusions, review time and regions disclosed.

## Application catalog

| Use case | What the reader needs | What to leave outside the response | Main validation |
|---|---|---|---|
| Engineering change impact | Changed characteristics, applicability and linked instructions | Unrelated assemblies and commercial terms | Missed affected records and false matches |
| Supplier drawing extracts | Approved dimensions, datums, tolerances and relevant notes | Other suppliers’ features and internal costs | Completeness of the manufacturing context and unintended disclosure |
| First article inspection | Balloon ID, nominal value, limits, measured result and units | Unrelated inspection rows | Exact signs, decimal places, units and row alignment |
| Quality investigations | Lot, defect location, test condition and applicable specification | Unrelated lots and personnel details | Correct revision and traceable supporting evidence |
| Test report comparison | Curve, legend, axis units, scale and operating condition | Unrequested curves when separable | Correct series, scale and interpolation uncertainty |
| Enterprise AI search | Authorized evidence for a specific question with citations | Other search hits, snippets and restricted metadata | Answer support and cross-role disclosure |
| Invoice reconciliation | Purchase order, line item, quantity, currency and total | Bank details and unrelated vendor lines | Exact amounts, credits and duplicate invoice detection |
| Contract review | Requested clause, definitions, amendments and exceptions | Unrelated negotiations and privileged notes | Missed exceptions and stale amendments |
| Clinical record abstraction | Requested result, collection date, units and reference range | Unrelated history and identifiers | Patient and specimen matching, critical transcription errors |
| Insurance claims | Relevant damage photos, estimate lines and applicable policy terms | Unrelated personal information | Correct claim linkage and omitted exclusions |
| Audit evidence packages | Approved control evidence, source revision and verification data | Unrelated workpapers | Evidence authenticity, completeness and reproducibility |
| Large drawing viewers | Visible encrypted tiles and explicitly requested detail | Off-screen plaintext | First useful view, tail wait, wasted bytes and early share issuance |
| Collaborative approval | Specific regions requiring two independent approvals | Regions outside the approved transaction | Independent custody, withdrawal timing and decision audit |
| Revision distribution | Updated authorized regions and associated key material | Unchanged payloads where safe to reuse | Actual update bytes, stale access and recipient rekey cost |

Clinical, legal, financial and quality examples assume qualified human review. A cropped region can still contain neighboring or identifying content. Withhold it when permitted information cannot be isolated reliably.

## How divergent tasks change the design

| Task pattern | Example | Strategy to compare with demand |
|---|---|---|
| Sequential | Read consecutive inspection rows | Prefetch ciphertext after consistent movement |
| Branching | Follow a failed measurement to a corrective action | Rank reviewed document links and wait for the selected branch |
| Spatially distant | Match a chart point to a legend on another page | Retrieve the approved semantic dependency group |
| Cross-document | Follow a part through an ECN, BOM and work instruction | Resolve references and check each source policy independently |
| Revisiting | Alternate between two revisions | Compare bounded caching with fresh authorization |
| Bulk | Export every authorized row | Compare batching or a complete authorized export against tile retrieval |

A prediction is a scheduling hint. It grants no permission. A linked field can be essential to interpretation and still be restricted. If access is denied, return a safe incomplete result. Never expand a grant automatically to satisfy a dependency.

## Evidence and gaps

- [Extraction and archive findings](FINDINGS.md) support targeted reading, persistent field storage and context checks. Blind discovery on unfamiliar layouts remains open.
- [RSA distribution](benchmarks/spatial-rsa.md) motivates selective revision delivery. The measured update was one modeled grant edit. Arbitrary revisions and large recipient groups need separate evaluation.
- [On-demand TCP retrieval](benchmarks/demand.md) supports sparse viewing on synthetic documents. Independent hosts, authenticated transport and real user traces remain open.
- [Measurement corrections](benchmarks/prepared.md) supersede earlier release and cancellation claims. The revised protocol awaits authorization.
- Cross-system connectors, automatic semantic linking, independent approval services and domain-specific review interfaces are proposed work.

## Instructions for the next agent

Choose one question and one authorized role before designing a pilot. Record the source revision, expected answer, minimum required context, prohibited regions and expected abstentions. Use synthetic or approved fixtures. Include a second role that lacks one required dependency.

Compare manual review, ordinary authorized retrieval and RegionVault on identical tasks. Include a bulk control where selective retrieval may lose. Count correct complete answers, incorrect releases, withheld answers, restricted disclosures, early share decisions, latency, bytes and human review time. Record indexing and setup costs separately.

Stop promotion if restricted material is released, a critical value silently changes or a result cites the wrong revision. Report denominators and failures alongside gains. Estimate savings only from measured task volumes and review times.

The standing [agent instructions](AGENTS.md) apply. These scenarios authorize no data access, integration, deployment or benchmark execution.
