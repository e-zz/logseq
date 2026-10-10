# Issue closure archive — #22

Closed: 2026-10-10T17:25:05Z, `state_reason: completed`.
Comment: https://github.com/e-zz/logseq/issues/22#issuecomment-6100218311

## Evidence attribution

| Claim | Evidence |
|---|---|
| Implementation | `priv` @ `1f36ff6044` (`feat(mcp): support controlled query block writes`), pushed to `e-zz/logseq` |
| Compile + package | `Build-Desktop-Release` run 38013876309; checkout SHA `1f36ff6044` read back from the `compile-cljs` job log |
| MCP create/update | Packaged Windows x64 artifact from that run, on a disposable test graph |
| Readback | `getBlock` on both new blocks: `logseq.class/Query` tag present, query value node present per mode |

## Verification level

| Item | Level |
|---|---|
| MCP create/update of simple + advanced query, receipts `verified`, independent `getBlock` readback | measured on the packaged build |
| Desktop rendering of both query panels | user-observed in the desktop session (not an instrumented UI measurement) |
| Close/reopen persistence | **not checked** — the blocks were created and rendered within a single session |

The closure comment states the persistence gap explicitly and invites a reopen if a query block
fails to survive a reopen. Do not read this closure as full acceptance.

## Files

- `issue-22-closure.md` — exact comment body as published.
- `issue-22-comment-readback.json` — comment readback (`body_match: true`).
- `states-before.json` / `states-after.json` — full issue-state snapshots around the action.
- `verification.json` — per-target result plus `non_target_state_changes` (empty).
- `close_verified.py` — idempotent publish script (scope gate, private-pattern scan,
  duplicate-comment reuse, body readback, state/state-reason assertion).

## Still open at closure time

#2, #5, #10, #12, #13, #14, #20, #21 — unchanged by this action (verified in `states-after.json`).
