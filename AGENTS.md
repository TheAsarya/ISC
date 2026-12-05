# ISC implementation instructions

Read `README.md`, `docs/requirements.md`, `docs/architecture.md`,
`docs/configuration.md`, `docs/stages.md`, and `docs/decisions.md` before implementing
a stage. These are the canonical repository reference. Requirement IDs are stable;
add or explicitly supersede them when behaviour changes.

- Inspect the working tree and preserve existing user work.
- Keep work within the requested stage. Never silently renumber stages or expand
  scope to make the skeleton appear complete.
- Keep core domain logic independent of Qt, filesystem operations, and GUI state.
  Services own external I/O; desktop owns presentation and interaction.
- Update canonical documentation and decision history when behaviour or contracts
  change. Distinguish requirements, selected designs, proposals, and deferred work.
- Use uv, the local `.venv`, src layout, pytest, and Ruff. Keep `uv.lock` current.
  Run the commands in README and the checks appropriate to the change.
- Do not duplicate JSON Schema rules in a hand-written structural validator.
  Semantic validation belongs in the core and should explain domain errors. Keep
  structural, integrity and readiness results distinct; incomplete fields/slots must
  remain serialisable. Core plans never authorise filesystem writes.
- Never claim codec support or external application compatibility without recording
  the environment, input/source, operation, and result actually tested.
- Report deviations, verification evidence, remaining limitations, and blockers.
  Do not call a stage implemented unless its applicable checks pass.
- Do not add a licence without an owner decision. Do not download artwork for
  bootstrap fixtures. Do not implement later runtime features as test helpers.

- Require configuration and blocking checks only where necessary for correct interpretation
  or safe operation. Prefer inferred behaviour over redundant settings. Support manual
  authoring, incomplete work and unconventional values. Use advisory feedback where an
  operation remains possible, and document the concrete reason for blocking restrictions.

- For GUI changes, inspect the running native application whenever that helps verify
  labels, layout, interaction or implementation accuracy. Automated tests supplement this.
  If direct inspection is unavailable, state that limitation explicitly.
- ISC-owned code is MIT by owner decision (DEC-047); preserve third-party notices and
  distinguish dependency/model/user-artwork terms from ISC's licence.
