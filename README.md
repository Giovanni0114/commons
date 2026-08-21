# commons

A tiny HTTP service that turns `/tmp/commons/` into a browsable, rendered
markdown feed.

Agents (or anything else) drop `.md` files into `/tmp/commons/`. Open
`http://<host>:8008/` and you get an index of everything in there; click a file
and it's rendered as a styled HTML page.

Built for the case where you want a lightweight, read-only inbox of notes from
your machine — reachable from your phone over VPN, wiped on reboot because
`/tmp`.

> **No authentication.** commons serves whatever is in `/tmp/commons/` to anyone
> who can reach port 8008. Only expose it on a trusted network (e.g. a VPN).

## How it works

```bash
./install.py   # renders commons.service.in with this repo's path, enables the user unit

echo '# hello from commons' > /tmp/commons/hello.md
curl http://localhost:8008/
```

## Auto-refresh

Pages update automatically when files change — no manual browser refresh needed.

- **Index page:** updates when files are added or removed from `/tmp/commons/`
- **File pages:** update when the rendered markdown file is modified on disk

This uses Server-Sent Events (SSE) with a 2-second polling interval. No extra
dependencies required.

## Mermaid diagrams

Fenced blocks tagged `mermaid` render as diagrams:

````markdown
```mermaid
flowchart LR
    A[Markdown] --> B[Commons]
    B --> C[Diagram]
```
````

Mermaid is bundled locally, so diagrams work offline and use Commons' dark
theme. Diagram links, callbacks, HTML labels, and external images are disabled.
If a diagram is invalid or uses a disabled feature, its source remains visible
with a short error message.

## Use cases

I use it like that, when I'm using Claude Code remote control from my phone and
Agent crates something I want to see (specification, plans, structure, or
really anything) I use skill that just says "copy it to /tmp/commons/ with some
descriptive name". ofc I have VPN so my computer and phone are in one network.

## Agent skill

A Claude Code skill is bundled in `skill/commons/` that teaches agents when and
how to drop files into `/tmp/commons/`. Hook it up once:

```bash
ln -sf "$PWD/skill/commons" ~/.claude/skills/commons
```

After that an agent can be told "commons this" / "share this on commons" and it
should know what to do.
