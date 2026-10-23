# Issue #24 closure — MCP `upsertNodes` could not remove a property value

State at closure: fixed and committed on branch `priv` as `8746365630`, on top of
`e36afe2f36`. Local only — not pushed to `origin`. Summary kind: measured (unit and
integration tests in the Node test build). Not measured: a packaged desktop build driven
over the HTTP MCP transport.

## The defect

`upsertNodes` could write block and page property values but had no removal path: `null`
and `[]` were both rejected in `resolve-property-value`, and the schema had no unset
operation. The only repair for a mis-written value was a human clearing the property in the
UI, so agent-side property writes were append-only in practice.

## The fix (4 code files, 2 test files)

| file | change |
|---|---|
| `src/main/logseq/api/db_based/tools.cljs` | a `nil` value in `data.properties` is now an explicit removal for edit operations. `resolve-typed-properties` splits entries into writes and removals; the removals are carried to the executor instead of the importer attribute map. Removal-only block/page edits are accepted and no longer fabricate a title/parent write. Receipt verification treats a requested `nil` as "must be unset" and accepts the shared empty placeholder as unset. |
| `deps/outliner/src/logseq/outliner/op.cljs` | `import-edn-data` applies an import's `:remove-properties` on the batch conn through `outliner-property/remove-block-property!` — the same path the UI's unset uses. It runs only after the imported writes are staged, and its errors are never swallowed, so an error aborts the whole batch instead of committing a partial write. |
| `src/electron/electron/mcp_upsert.cljs` | shipped tool description: null-on-edit removes; null-on-add, empty array and query removal are rejected. |
| `src/main/logseq/api/db_based/cli.cljs` | receipt docstring covers removals. |
| `src/test/electron/mcp_server_test.cljs` | description assertions follow the new contract. |
| `src/test/logseq/api/db_based/property_write_test.cljs` | 11 removal tests; 4 pre-existing tests that asserted "nil is rejected" updated (nil is now a valid removal, covered by the new tests). |

## Why it reuses the outliner op instead of a raw retract

The import EDN path merges attribute maps and cannot emit `:db/retract` — the reason this
gap existed. Removing through `remove-block-property!` keeps the semantics the UI
guarantees: it retracts the attribute, deletes property value nodes that become orphans,
handles default values (falls back to the shared empty placeholder), closed values, task
status (including dropping the Task tag with the last task property), and
`db-attribute-properties`.

Same transaction, verified structurally rather than assumed: `apply-ops!`
(`deps/outliner/src/logseq/outliner/op.cljs:483`) wraps every op in
`ldb/batch-transact-with-temp-conn!`, so the import's `ldb/transact!` and each removal's
`ldb/transact!` accumulate on one temp conn and commit once. The
`property-removal-shares-the-write-transaction` test asserts this by counting tx reports.

## Verified contract

- `properties: {"<uuid or qualified ident>": null}` on an `edit` block/page removes that
  property. Applies to text, number, url, checkbox, datetime, date, node, asset,
  closed-value and cardinality-many properties (whole property, not a single value).
- Removal on an `add` operation is rejected before any write.
- An empty JSON array is still rejected (with a message pointing at the null removal) so
  many-value writes stay unambiguously additive.
- The built-in query property cannot be removed (its value node is coupled to the Query
  class).
- Removing an already-unset property is an accepted no-op (`remove-block-property!`
  short-circuits when the stored value is the empty placeholder).
- `dry-run` validates removals and writes nothing, including still rejecting null on an
  `add`.
- `receipt: true` verifies removals by post-transaction readback and reports the property
  as absent.

## Evidence (measured on the committed tree, Node test build, `-e fix-me`)

| namespaces | result |
|---|---|
| `logseq.api.db-based.property-write-test` | 57 tests / 321 assertions, 0 failures, 0 errors |
| `electron.mcp-server-test`, `logseq.api.db-based*`, `frontend.worker.{db-listener,db-listener-mcp-search,recycle-persistence,undo-redo}-test` | 229 tests / 1272 assertions, 0 failures, 0 errors |
| `logseq.db.sqlite.{export,build}`, `logseq.db-test`, `frontend.worker.{db-sync,db-sync-sim,db-validate,db-core}-test` | 415 tests / 4314 assertions, 0 failures, 0 errors |

Compile `pnpm cljs:test`: `[:db-worker-node] 441 files, 0 warnings`, `[:test] 1398 files,
0 warnings. The two newly added tests were also run individually by fully qualified var
(`node static/tests.js -v <ns>/<test>`) — 1 test / 3 assertions each, both green — so the
suite counts above do not rest on an unverified selection.

**Not measured:** `clj-kondo`. The binary is not on this machine's PATH and
`bb lint:kondo-git-changes` aborts with `Cannot resolve program: clj-kondo`, so no kondo
claim is made for this commit. Compile warnings are the only static signal recorded here.

## Limitations recorded with the closure

- Not verified in a packaged desktop build over the HTTP MCP transport; the tool
  description and adapter are covered by unit tests only.
- A single value cannot be dropped from a cardinality-many property; `null` removes the
  whole property. Per-value deletion would need the separate `delete-property-value` op.
- Tag removal (`block/tags`) is still unsupported — unrelated to this fix, still open.
- The fix exists on branch `priv` only; no release build contains it yet, and the commit
  is local (not pushed).
- A removal that fails *inside* the outliner op aborts the batch by throwing (established
  by reading the batch-conn wrapper, not by a dedicated failing-removal test); only
  preflight rejections are covered by "rejected batch leaves every datom unchanged" tests.
