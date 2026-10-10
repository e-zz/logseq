#!/usr/bin/env python3
"""Idempotent acceptance-close for e-zz/logseq issue(s).

Asserts, in order, before any write:
  * payload key set == authorized targets
  * every target currently OPEN
After writing:
  * comment body readback == payload (character-exact)
  * issue state == closed, state_reason == completed
  * no non-target issue changed state

Refuses to proceed on any assertion failure. Re-running reuses an existing
identical comment instead of posting a duplicate.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = "e-zz/logseq"
TARGETS = [22]
ARCHIVE = Path(__file__).resolve().parent

PRIVATE_PATTERNS = [
    (r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]", "machine path"),
    (r"\bsk-[A-Za-z0-9_-]{20,}", "provider token"),
    (r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})", "github token"),
    (r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", "private key"),
]


def gh(*args, check=True):
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if check and proc.returncode != 0:
        raise SystemExit(f"gh {' '.join(args[:3])} failed: {proc.stderr.strip()}")
    return proc.stdout


def issue_states():
    raw = gh("issue", "list", "--repo", REPO, "--state", "all", "--limit", "200",
             "--json", "number,title,state,url,closedAt")
    return {item["number"]: item for item in json.loads(raw)}


def main():
    payloads = {}
    for n in TARGETS:
        body = (ARCHIVE / f"issue-{n}-closure.md").read_text(encoding="utf-8")
        payloads[str(n)] = body

    assert set(payloads) == {str(n) for n in TARGETS}, "payload keys != authorized targets"

    for n, body in payloads.items():
        for pattern, label in PRIVATE_PATTERNS:
            hit = re.search(pattern, body)
            assert not hit, f"issue {n}: private pattern '{label}' matched: {hit.group(0)!r}"
    print("[gate] payload scope + private-pattern scan clean")

    before = issue_states()
    (ARCHIVE / "states-before.json").write_text(json.dumps(before, indent=2, sort_keys=True), encoding="utf-8")

    verification = {"repo": REPO, "targets": TARGETS, "issues": {}}

    for n in TARGETS:
        key = str(n)
        body = payloads[key]
        state = before[n]
        assert state["state"] == "OPEN", f"issue {n} is {state['state']}, refusing"

        comments = json.loads(gh("api", f"repos/{REPO}/issues/{n}/comments?per_page=100", "--paginate"))
        same = [c for c in comments if c["body"] == body]
        if len(same) > 1:
            raise SystemExit(f"issue {n}: {len(same)} identical comments already posted; needs manual review")
        if same:
            comment_id = same[0]["id"]
            print(f"[issue {n}] reusing existing comment {comment_id}")
        else:
            url = gh("issue", "comment", str(n), "--repo", REPO, "--body-file",
                     str(ARCHIVE / f"issue-{n}-closure.md")).strip()
            # gh prints the comment permalink, either .../issues/22#issuecomment-<id>
            # or .../issues/comments/<id>; accept both.
            tail = url.rsplit("/", 1)[-1]
            comment_id = int(tail.split("issuecomment-")[-1])
            print(f"[issue {n}] posted comment {comment_id}")

        readback = json.loads(gh("api", f"repos/{REPO}/issues/comments/{comment_id}"))
        body_match = readback["body"] == body
        assert body_match, f"issue {n}: comment readback body mismatch"
        (ARCHIVE / f"issue-{n}-comment-readback.json").write_text(
            json.dumps(readback, indent=2, sort_keys=True), encoding="utf-8")

        current = json.loads(gh("issue", "view", str(n), "--repo", REPO,
                                "--json", "state,stateReason,url"))
        if current["state"] != "CLOSED":
            gh("issue", "close", str(n), "--repo", REPO, "--reason", "completed")
        final = json.loads(gh("issue", "view", str(n), "--repo", REPO,
                              "--json", "state,stateReason,url,closedAt"))
        assert final["state"] == "CLOSED", f"issue {n} not closed"
        assert final["stateReason"] == "COMPLETED", f"issue {n} reason = {final['stateReason']}"

        verification["issues"][key] = {
            "comment_id": comment_id,
            "comment_url": readback["html_url"],
            "body_match": body_match,
            "state": final["state"],
            "state_reason": final["stateReason"],
            "closed_at": final.get("closedAt"),
        }

    after = issue_states()
    (ARCHIVE / "states-after.json").write_text(json.dumps(after, indent=2, sort_keys=True), encoding="utf-8")

    changed = {
        num: {"before": before[num]["state"], "after": after[num]["state"]}
        for num in set(before) | set(after)
        if num not in TARGETS and before.get(num, {}).get("state") != after.get(num, {}).get("state")
    }
    assert changed == {}, f"non-target state changes: {changed}"
    print("[gate] non-target issue states unchanged")

    verification["non_target_state_changes"] = changed
    verification["all_verified"] = all(v["body_match"] for v in verification["issues"].values())
    (ARCHIVE / "verification.json").write_text(json.dumps(verification, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    sys.exit(main())
