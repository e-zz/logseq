Closing as implemented, with one acceptance item explicitly left unverified.

## Implementation

`priv` @ `1f36ff6044` — `feat(mcp): support controlled query block writes`, pushed to this repo.

Controlled query authoring goes through the existing `upsertNodes` path. The caller supplies an explicit envelope on the query property; the backend attaches the Query class, creates the query property-value node, and writes display/language metadata on that value node for advanced mode.

```json
{"logseq.property/query": {"mode": "simple",   "content": "(task Todo)"}}
{"logseq.property/query": {"mode": "advanced", "content": "{:query [...]}"}}
```

Hidden-property rejection for every other property is unchanged; no `hide?` flag was modified.

## CI

`Build-Desktop-Release` run 38013876309 built commit `1f36ff6044` — checkout SHA read back from the job log, not inferred from the run metadata:

- `compile-cljs`: success, including the bundled db-worker-node and CLI checks.
- `build-windows-x64`: success, including the packaged-CLI and embedding-sidecar checks.
- `build-windows-arm64`: success, including the embedding-sidecar check.

## Verified on the packaged build

Windows x64 artifact from that run, on a disposable test graph:

- A simple query block and an advanced query block were created through MCP `upsertNodes` against an existing page. The previously reported `Property :logseq.property/query is hidden and is not writable` rejection no longer occurs.
- Independent readback of both new blocks shows the `logseq.class/Query` tag and a query value node.
- The simple value node stores the query text; the advanced value node stores the EDN query.
- Both blocks render as query panels in the GUI on this build and return the expected block. This part is a user observation from the desktop session, not an instrumented UI measurement.

## Not verified — acceptance criterion 8 (persistence half)

Close/reopen persistence was **not** checked. The blocks were created and rendered within a single session; no reopen pass was run. Rendering itself is confirmed above.

If a query block fails to survive a reopen, reopen this issue with the error text.

## Scope boundaries

- Hidden properties other than `logseq.property/query` remain rejected.
- Query evaluation is not performed by the write path; content is validated for shape only.
- Page/tag/property targets and recycled targets are rejected before any write, as before.
