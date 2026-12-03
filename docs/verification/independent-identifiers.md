# Stage 3: independent placeholders and image-type descriptions

Verified 2026-12-03 on Windows x64, CPython 3.13.18, PySide6-Essentials/Qt 6.12.1
and Pillow 12.3.0 in the existing repository `.venv`. Stage 3 remains **implemented /
pending owner inspection**. Stage 4 is **not started**; no export is implemented.

## Final contract and cleanup

An optional `type_variable` definition provides an editable per-slot identifier.
`{index}` independently provides the existing padded sequence. Both may appear in
one filename; neither changes stable internal indices or image assignment identity.
The former exclusive selector was removed from schemas/models/operations/validation/
planning/GUI/examples/tests and current instructions, with no aliases or legacy readers.
The generic codec stores only current dataclass fields. All current project examples
use schema 5; templates annotate content revision 4 (still optional/informational).
Application settings remain schema 2. Standalone and embedded template schemas match.

A used placeholder without its definition, or an unused definition, reports one
`invalid_type_variable` integrity issue naming the image label/ID and needed correction.
Planner entries retain the template issue without inventing unknown-placeholder or
per-slot missing-value cascades. Strict definition/default checks remain unchanged.
Literal defaults, count protections, stable assignments and collisions remain covered.

The previous preview-only constraint gate conflicted with the specified advisory policy.
It is corrected: nonempty text and integer values can render even outside recommended
constraints, retaining `manual_constraint` readiness warnings. Such a warning alone does
not make an entry lexically blocked. Missing/empty/wrong-kind substitutions retain
`invalid_manual_value`/unresolved feedback. Unsafe components, traversal, missing sources,
extensions and collisions remain separate concerns; other readiness/integrity errors
are not ignored. Stage 6 must preserve advisory behaviour for export (REQ-EXP-05).
No export or changes to the constraint/default-definition rules were introduced.

Image types accept optional plain `description`. One expandable shared panel above the
active type's preview group avoids copying long text into every frame. It reuses the
wrapped, multiline, selectable/copyable information-box presentation, stays available
while assigning/inspecting images, and has no validation/readiness effect. Omission
creates no empty panel. Existing naming/variable per-card help remains beside Browse/Clear.
Wesnoth recipe revision 2.1.0 and its matching saved example demonstrate this description.
No external conventions were changed or newly verified by this GUI refinement.

## Verification

Runtime tests set `ISC_REQUIRE_RUNTIME_TESTS=1` and `QT_QPA_PLATFORM=offscreen`.

| Check | Command / evidence | Result |
| --- | --- | --- |
| Focused core/Qt | `.venv/Scripts/python.exe -m pytest -q tests/test_stage3_final.py tests/test_desktop.py --basetemp=.tools/declaration-focused --maxfail=4` | **90 passed**, 3 existing Qt drag-event constructor deprecation warnings |
| Full suite | `.venv/Scripts/python.exe -m pytest -q --basetemp=.tools/declaration-full-final --junitxml=.tools/declaration-full-final.xml` | **352 passed, 1 skipped**, same 3 warnings |
| Ruff | `.venv/Scripts/ruff.exe check .`; `.venv/Scripts/ruff.exe format --check .` | Passed |
| Examples | All six authored TOMLs and five project JSONs: structural/semantic validation, project round trips and authored/embedded equality | **11 passed** |
| Build | `.tools/uv.exe build --offline --cache-dir .tools/uv-cache` | Wheel and source distribution built |
| Packaged contracts | Inspected wheel: project 5, standalone/embedded equality, description support, retired property absent, template annotation optional; source-archive exclusions | Passed |
| Whitespace | `git diff --check` | Passed |

Checks cover existing index-only templates, editable variables without a selector,
both placeholders together, one contextual missing/unused-definition error, stable slots/
assignments, literal defaults/count increases, collisions, actual copying to the Qt
clipboard, one shared multiline type panel, absent empty panels, advisory unusual text/
integers including 15, and unsafe-path guards. Existing folder drafts, save-failure,
missing-source and worker protections remain in the full suite. The skip is the host's
Windows directory-symlink privilege; independent reparse/no-outside-write coverage remains.
No Qt/required-codec test skipped, dependency changed or personal editor setting altered.
Build hardlink warnings fell back to copying. No new packaged-runtime/codec/target-app
compatibility result is claimed.

## Native GUI inspection and owner walkthrough

An isolated copy of the current Wesnoth example was opened in the actual native Qt
application, using a separate INI preference store and `.tools` project. The shared
Javelin description was expanded and visually inspected above its three frame controls.
The native screenshot below records that state. User activity was detected during further
text-input attempts; native input stopped. Do not treat this as a completed native input/
save/reopen session: those operations and actual clipboard copying were exercised by
real offscreen Qt regression tests instead. Source examples and owner settings were untouched.

![Native shared image-type description above the practical frame controls](independent-identifiers-native.png)

Try the current practical recipe:

```powershell
.\.venv\Scripts\isc.exe examples/wesnoth-1.18/spearman_artwork.json
```

1. Save a personal copy outside `examples/`. Find **Javelin frames 1–3** and open the
   information button in its shared heading. Read/select/copy the full two-paragraph
   description once; it is not repeated in each frame's help. Other per-slot help remains
   on the existing information buttons beside Browse/Clear.
2. Edit a frame identifier while that shared help is open. The sample's 1/2/3 values
   match the pinned WML. Try `12345`: the filename retains that value with an advisory
   length warning; save/assignment remain possible. Other values need corresponding
   WML edits and are not a claim that the game discovers arbitrary frames.
3. Assign your own image through Browse. Review content/dimension/transparency feedback
   separately from identifier warnings. Missing sources remain saveable. Defaults and
   count-reduction protections retain their existing behaviour.
4. For a personally authored recipe, `frame-{index}-{type_variable}.{ext}` combines both
   substitutions without reordering slots. Repeated variable values can then be distinct
   because the index differs. A variable-only pattern still detects duplicate destinations;
   no counters or automatic renaming are added. Research-verified game recipes must not
   gain arbitrary suffixes without matching application definitions.

The template schema revision annotation does not select a reader. Current projects use
schema 5, and current examples were replaced directly without migration machinery.
Stage 3 remains pending owner inspection; no acceptance or Stage 4 work is claimed.
