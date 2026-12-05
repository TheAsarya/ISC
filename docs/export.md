# Reviewed export contract

Current implementation reference, alongside requirements.md and architecture.md. Export
refinements remain pending owner review; this does not complete broader desktop/release work.

## Destination protection

Prepare the complete selected-set/project scope without rendering, then explicitly review
actions. Protection considers assignments in **all** sets, not just the selected scope:

- Protect the project file, every assigned asset's source, and its retained original.
- Protect active paths even when the file is missing; a missing assignment does not release
  its path for export.
- Protect project `assets/` storage, known owned-file aliases, links/reparse components,
  containment and Windows path rules. Compare resolved paths and existing filesystem identity.
- An unassigned historical external asset record does not reserve its former path. This
  neither prunes metadata nor deletes its physical files.

One validator is used at preparation, preflight and publication. Its narrow primary-output
exception identifies the owning asset and exact exported derivative path. Explicitly reviewed
replacement is possible for that derivative, but not its retained original, a hardlink alias,
managed storage, or a different actively assigned asset at the same path. A retained exported
source with no original can be verified/skipped identical, never overwritten by that exception.
Original-archive destinations receive no derivative exception.

Conflicts include category, full proposed destination, full conflicting path and applicable
asset/slot identities. Selected-entry details and guidance retain selectable/copyable paths
and diagnostics even when a proposed destination is blocked. Unresolved filenames are not
presented as guessed absolute destinations.

The reviewed project file, source content/identity and destination state are checked again
before work and immediately before publication. Source changes during copying and changed
project/destination states fail the affected operation. Copy into a sibling temporary file,
verify bytes, publish new files exclusively or explicitly authorized replacements atomically,
then verify the published bytes. Clean temporary files on failure/cancellation. These checks
cover tested ordinary concurrent changes, not a transaction against malicious namespace races,
all network-filesystem behaviors or sudden power failure.

## Review actions

**Bulk action** selects Copy, Replace or Skip independently of row actions. Every **Apply to
eligible entries** reevaluates the reviewed entries, including current available controls,
blockers, existing-output compatibility and duplicate destinations. Copy is for new/identical
outputs; Replace is explicit authorization for differing/unknown existing output. Skip can
exclude duplicate claims; bulk writing never chooses a duplicate winner. Resolve remaining
claims individually. Execution independently checks states, not just dropdown values.

Feedback counts entries actually changed, eligible entries already using the action, and
exclusions with reasons. Repeated application is safe; later individual edits remain available.
Row/details and horizontal/vertical position survive bulk edits. Individual edits select the
action cell on their row without jumping to column zero or resetting horizontal scrolling.
Keyboard access, overwrite confirmation, explicit partial export (initially enabled) and
duplicate-writer checks remain. No automatic counters repair required filenames.

## Observations, predictions and verified findings

Source inspection facts, including original dimensions/alpha and source recommendation
mismatches, are neutral **Source observation** information. During review, effective recipes,
`image_status` and shared integer geometry predict dimensions/aspect and transparency where
knowable. AI scale, manual crop/order, Fit/Crop/Pad, upscaling permission and output encoding
are considered without inference, cropping, resizing or encoding. Unknown alpha remains unknown;
enabling removal or selecting an alpha-capable format does not prove transparent pixels.

After execution, evaluate the actual encoded output's decoded dimensions, format and alpha;
untouched copies use inspection of the same state/content-verified source. Replace predicted
output advisories with actual output findings. A corrected oversized source is not an output
defect. Genuine dimension/aspect/alpha mismatches, unverifiable required alpha and unexpected
geometry remain advisory. Unrelated identifier/encoder concerns and effective working-resolution
enlargement warnings survive compliant final dimensions. Processing is not blanket warning
suppression. Image recommendations remain advisory; unavailable sources, unsafe paths,
unresolved substitutions/collisions, processing/write failures remain operational concerns.

Results retain full paths, copyable literal text, per-image outcomes and image-only totals:
written versus verified-identical; clean versus warning successes; skipped, omitted, failed,
cancelled. Green means clean success, amber actual nonfatal findings, red failure, neutral
source facts/routine choices. Archives/retention diagnostics are separate. A partial scope is
not reported complete. Existing save-before-managed-removal, shared-reference and local-source
safeguards remain unchanged. No new processing stage, persisted representation or schema change.

Evidence: [export reliability verification](verification/export-reliability.md).
