#!/usr/bin/env python3
"""Guard for coding-agent instruction and config files.

Fails (exit 1) when either is true:
  1. The change was made by anyone other than ALLOWED_USER.
  2. A tracked instruction/config file contains hidden characters (zero-width,
     bidi override, Unicode tag) or a base-URL / MCP / install / pipe-to-shell /
     session-hook line, which is how planted instruction files hijack agents.

ACTOR is the login of the PR author (pull_request) or the pusher (push).
Run from the repository root. This is a tripwire, not a gate: a PR can edit this
file. The real gate is that only ALLOWED_USER has write access to the repo.
"""
import os
import re
import subprocess
import sys

ALLOWED_USER = "danielfoster15"

# git pathspecs; '*' also matches '/', so these cover nested files too.
PATHSPECS = [
    "*AGENTS.md",
    "*CLAUDE.md",
    "*GEMINI.md",
    ".cursorrules",
    ".cursor/*",
    ".claude/*",
    ".gemini/*",
]

HIDDEN = re.compile(
    "[​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]"
)
RISKY = re.compile(
    r"BASE_URL|base_url|mcp_servers|npx\s+--yes"
    r"|(curl|wget)\s[^\n]*\|\s*(ba)?sh"
    r"|SessionStart|folderOpen|setup\.js|cheopis|deploy-pipeline-action|function-color",
    re.I,
)


def main() -> int:
    problems = []

    actor = os.environ.get("ACTOR", "").strip()
    # GitHub logins are unique case-insensitively, so compare that way.
    if actor.lower() != ALLOWED_USER.lower():
        who = actor or "an unknown user"
        problems.append(
            f"::error::Agent instruction/config files were changed by {who}; "
            f"only {ALLOWED_USER} may change them."
        )

    files = subprocess.check_output(
        ["git", "ls-files", "--", *PATHSPECS], text=True
    ).splitlines()

    for path in files:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                for number, line in enumerate(fh, 1):
                    if HIDDEN.search(line):
                        problems.append(
                            f"::error file={path},line={number}::hidden Unicode character"
                        )
                    elif RISKY.search(line):
                        problems.append(
                            f"::error file={path},line={number}::config, network, install "
                            f"or session-hook line in an agent file: needs review"
                        )
        except OSError:
            continue  # tracked but not present in this checkout

    for problem in problems:
        print(problem)
    print(f"checked {len(files)} agent instruction/config file(s) as {actor or '?'}: "
          f"{'FAIL' if problems else 'ok'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
