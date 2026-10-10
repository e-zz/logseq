#!/usr/bin/env python3
"""Edit the published #22 closure comment to the current closure file, then verify readback."""
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = "e-zz/logseq"
ISSUE = 22
COMMENT_ID = 6100218311
ARCHIVE = Path(__file__).resolve().parent

PRIVATE_PATTERNS = [
    (r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]", "machine path"),
    (r"\bsk-[A-Za-z0-9_-]{20,}", "provider token"),
    (r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})", "github token"),
    (r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", "private key"),
]


def gh(*args):
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit(f"gh {' '.join(args[:3])} failed: {proc.stderr.strip()}")
    return proc.stdout


def main():
    body = (ARCHIVE / f"issue-{ISSUE}-closure.md").read_text(encoding="utf-8")
    for pattern, label in PRIVATE_PATTERNS:
        hit = re.search(pattern, body)
        assert not hit, f"private pattern '{label}' matched: {hit.group(0)!r}"
    print("[gate] private-pattern scan clean")

    current = json.loads(gh("api", f"repos/{REPO}/issues/comments/{COMMENT_ID}"))
    if current["body"] == body:
        print("[comment] already current, no edit needed")
    else:
        gh("api", "-X", "PATCH", f"repos/{REPO}/issues/comments/{COMMENT_ID}",
           "-f", f"body={body}")
        print("[comment] patched")

    readback = json.loads(gh("api", f"repos/{REPO}/issues/comments/{COMMENT_ID}"))
    assert readback["body"] == body, "comment readback body mismatch"
    (ARCHIVE / f"issue-{ISSUE}-comment-readback.json").write_text(
        json.dumps(readback, indent=2, sort_keys=True), encoding="utf-8")

    issue = json.loads(gh("issue", "view", str(ISSUE), "--repo", REPO,
                          "--json", "state,stateReason,closedAt,url"))
    assert issue["state"] == "CLOSED" and issue["stateReason"] == "COMPLETED", issue

    verification = json.loads((ARCHIVE / "verification.json").read_text(encoding="utf-8"))
    verification["issues"][str(ISSUE)].update({
        "body_match": True,
        "comment_updated": True,
        "updated_at": readback["updated_at"],
        "state": issue["state"],
        "state_reason": issue["stateReason"],
    })
    (ARCHIVE / "verification.json").write_text(
        json.dumps(verification, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"comment_url": readback["html_url"], "body_match": True,
                      "state": issue["state"], "updated_at": readback["updated_at"]}, indent=2))


if __name__ == "__main__":
    sys.exit(main())
