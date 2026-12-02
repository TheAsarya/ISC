These are synthetic contract fixtures, with no bundled artwork or network activity.
None is game-ready. `template.toml` and the project's embedded snapshot describe the
same definition. TOML comments annotate authored settings; this file annotates JSON.

`example_project_01.json` contains two sets using one snapshot. Alpha inherits the project's
`{set_id}` subfolder policy; beta uses `characters/beta`. The alternative
`{"mode":"root"}` uses the shared output root directly (covered by tests).
Inactive output format settings reserve future conversion preferences; preserve is
the default. No format setting performs conversion.

Both sets share assets. Two unrelated assets have the original name `image.png`.
`local-a` references an external original relative to the project file's directory.
`browser-a` demonstrates durable project-managed, content-addressed storage and URL
provenance. Its digest is illustrative, not a claim about real bytes.
`missing-a` deliberately points to `missing/lost.png`. All paths are intentionally
unresolved; these files must validate without image existence checks.

`known_metadata` is retained knowledge, not verified current file state. A missing
state is derived when resolving references later, rather than persisting a stale
boolean. No examples are downloaded, decoded, exported, or cleaned up in Stage 1.
