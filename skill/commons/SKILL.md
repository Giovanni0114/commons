---
name: commons
description: Share a markdown file with the user by dropping it into /tmp/commons, where the commons service renders it at http://<host>:8008/ (usually read from the user's phone over VPN)
user-invocable: true
allowed-tools:
  - Write
  - Glob
  - Bash(mkdir:*)
  - Bash(ls:*)
---

Share something with the user by writing a markdown file into `/tmp/commons/`. The user reads it in a browser (often from their phone over VPN) via the local `commons` service on port 8008.

## When to use

- The user says "share this", "put this on commons", "commons this", "copy it to commons", or similar.
- You've produced a document the user will want to read outside the terminal (a plan, spec, analysis, summary, reading list, error dump to triage later) and they're working remotely from their phone.
- The user isn't at the keyboard and asks to see something — commons is usually how.

Do NOT use this for ephemeral output the user is already reading in the current session. This is for things they want to look at later, elsewhere, on another screen.

## How to use

1. Pick a short, descriptive, lowercase-hyphenated filename ending in `.md`. Examples:
   - `auth-refactor-plan.md`
   - `slow-query-analysis.md`
   - `gerrit-review-notes.md`
2. Write the file directly to `/tmp/commons/<name>.md`. The directory always exists while the service is running; create it if missing (`mkdir -p /tmp/commons`).
3. Write good markdown: a single `#` title, `##` section headings, lists, fenced code blocks, tables where they help. The renderer supports GFM tables, task lists, strikethrough, blockquotes, fenced code, and Mermaid diagrams. Use a fenced block tagged `mermaid` when a diagram improves the shared document.
4. Tell the user the filename you used — that's how they find it in the index. One short sentence is enough; don't recap what you just wrote.

## Rules

- One topic per file. Don't stuff unrelated things together — the index is flat, so each file is its own entry.
- Don't overwrite an existing file in `/tmp/commons/` without checking with the user first. The filename is the handle; clobbering it loses their place.
- Don't write non-markdown files here. The service only renders `.md`; anything else is served as an opaque download.
- Don't add a "back to index" link yourself — the service injects one when rendering.
- Keep content tight. The user is reading on a phone. Long documents are fine when the content needs it; filler isn't.
