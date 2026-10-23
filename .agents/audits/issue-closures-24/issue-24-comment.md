Fixed in `8746365630` on `priv` (local commit, not pushed yet).

**The gap.** `upsertNodes` could write block and page property values but had no way to clear one: `null` and `[]` were both rejected and the schema had no unset operation. Agent-side property writes were therefore append-only in practice, and repairing a mis-written value took a human in the UI.

**The fix.** Send `null` as a property value on an **edit** block or page operation:

```json
{"operation":"edit","entityType":"block","id":"<block uuid>",
 "data":{"properties":{"<property uuid or exact qualified ident>": null}}}
```

Why not a raw retract: the import EDN path merges attribute maps and cannot emit `:db/retract` — that limitation is exactly why the gap existed. The removal instead runs through the outliner's `remove-block-property!`, the same path the UI's own unset uses, on the batch connection. It therefore commits in the same transaction as the writes in the same call, and keeps the UI's cleanup: orphaned property value nodes are deleted, default values fall back to the shared empty placeholder, closed values and Task status are handled (removing the status drops the Task tag when no other task property remains), and `db-attribute-properties` are retracted.

Contract:

- Applies to edit block and page operations, for text, number, URL, checkbox, datetime, date, node/reference, asset, closed-value and cardinality-many properties. `null` removes the whole property; dropping a single value from a many-valued property is a separate capability that is still missing.
- Rejected on `add` (nothing to remove), for the built-in query property (its value node is coupled to the Query class), and an empty JSON array is still rejected so many-value writes stay unambiguously additive.
- Removing an already-unset property is an accepted no-op.
- `dry-run` validates removals and still writes nothing; `receipt: true` verifies a removal by post-transaction readback and reports the property as absent.

Verification (measured, Node test build, `-e fix-me`):

| suites | result |
|---|---|
| `logseq.api.db-based.property-write-test` (11 removal tests) | 57 tests / 321 assertions, 0 failures, 0 errors |
| plus `electron.mcp-server-test`, `logseq.api.db-based*`, `frontend.worker.{db-listener,db-listener-mcp-search,recycle-persistence,undo-redo}-test` | 229 tests / 1272 assertions, 0 failures, 0 errors |
| `logseq.db.sqlite.{export,build}`, `logseq.db-test`, `frontend.worker.{db-sync,db-sync-sim,db-validate,db-core}-test` | 415 tests / 4314 assertions, 0 failures, 0 errors |

Compile: 0 warnings. Not run: `clj-kondo` (not installed on this machine).

Limitations:

- Not verified against a packaged desktop build over the HTTP MCP transport; the tool description and adapter have unit coverage only.
- Tag removal (`block/tags`) is unrelated to this fix and still unsupported.
- The commit is local on `priv`; no release build carries it.
