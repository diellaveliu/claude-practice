---
name: pr-description
description: Writes a pull request description from the current branch's changes. Use when creating or writing a PR, or when the user asks to summarize their changes for a PR.
---

# PR Description

1. Run `git diff main...HEAD` to see all changes on the branch (and `git log main..HEAD --oneline` for the commit list).
2. Write the description using this template:

## What
One sentence saying what this PR does.

## Why
Brief context: the problem or need behind the change.

## Changes
- Bullet list of the changes, grouped by area (client / server / config).
- Mention any deleted or renamed files.
