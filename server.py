#!/usr/bin/env python3
"""commons — host markdown files dropped into /tmp/commons over HTTP."""

from __future__ import annotations

import datetime as _dt
import html
import pathlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

import mistune

ROOT = pathlib.Path("/tmp/commons")
BIND = "0.0.0.0"
PORT = 8008

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{ --bg: #1a1b26; --fg: #c0caf5; --accent: #7aa2f7; --dim: #565f89;
          --green: #9ece6a; --red: #f7768e; --yellow: #e0af68; --border: #292e42;
          --code-bg: #24283b; --table-alt: #1f2335; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace;
         background: var(--bg); color: var(--fg); line-height: 1.7;
         max-width: 960px; margin: 0 auto; padding: 2rem 1.5rem; }}
  h1 {{ color: var(--accent); font-size: 1.6rem; margin-bottom: 0.5rem;
       border-bottom: 2px solid var(--accent); padding-bottom: 0.5rem; }}
  h2 {{ color: var(--accent); font-size: 1.25rem; margin-top: 2.5rem; margin-bottom: 0.75rem;
       border-bottom: 1px solid var(--border); padding-bottom: 0.3rem; }}
  h3 {{ color: var(--yellow); font-size: 1.05rem; margin-top: 1.5rem; margin-bottom: 0.5rem; }}
  p {{ margin-bottom: 0.8rem; }}
  a {{ color: var(--accent); }}
  strong {{ color: var(--fg); font-weight: 700; }}
  code {{ background: var(--code-bg); padding: 0.15em 0.4em; border-radius: 4px;
         font-size: 0.9em; color: var(--green); }}
  pre {{ background: var(--code-bg); padding: 1rem; border-radius: 6px;
        overflow-x: auto; margin-bottom: 1rem; border: 1px solid var(--border); }}
  pre code {{ padding: 0; background: none; color: var(--fg); }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 1.2rem; font-size: 0.88rem; }}
  th {{ background: var(--code-bg); color: var(--accent); text-align: left;
       padding: 0.5rem 0.75rem; border: 1px solid var(--border); }}
  td {{ padding: 0.4rem 0.75rem; border: 1px solid var(--border); vertical-align: top; }}
  tr:nth-child(even) td {{ background: var(--table-alt); }}
  ul, ol {{ margin-left: 1.5rem; margin-bottom: 0.8rem; }}
  li {{ margin-bottom: 0.3rem; }}
  blockquote {{ border-left: 3px solid var(--accent); padding: 0.75rem 1rem;
               background: var(--code-bg); margin-bottom: 1rem; border-radius: 0 6px 6px 0;
               color: var(--fg); }}
  blockquote p:last-child {{ margin-bottom: 0; }}
  hr {{ border: none; border-top: 1px solid var(--border); margin: 2rem 0; }}
  .dim {{ color: var(--dim); }}
  .nav {{ margin-bottom: 1.5rem; font-size: 0.9rem; }}
  .nav a {{ text-decoration: none; }}
  .nav a:hover {{ text-decoration: underline; }}
</style>
</head>
<body>
{nav}
{body}
<p class="dim" style="margin-top:3rem;text-align:center;">{footer}</p>
</body>
</html>
"""


def _md():
    return mistune.create_markdown(
        escape=False,
        plugins=["table", "strikethrough", "task_lists", "url"],
    )


def render_index() -> str:
    files = sorted(
        (p for p in ROOT.iterdir() if p.is_file() and p.suffix == ".md"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not files:
        body = "<h1>commons</h1><p class='dim'>No files yet. Drop <code>.md</code> files into <code>/tmp/commons</code>.</p>"
    else:
        rows = []
        for p in files:
            st = p.stat()
            mtime = _dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            rows.append(
                f"<tr><td><a href='/{html.escape(p.name)}'>{html.escape(p.stem)}</a></td>"
                f"<td>{mtime}</td><td>{st.st_size}B</td></tr>"
            )
        body = (
            "<h1>commons</h1>"
            "<table><thead><tr><th>File</th><th>Modified</th><th>Size</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>"
        )
    footer = f"{len(files)} file(s) · {_dt.datetime.now():%Y-%m-%d %H:%M}"
    return TEMPLATE.format(title="commons", nav="", body=body, footer=footer)


def render_file(path: pathlib.Path) -> str:
    body = _md()(path.read_text())
    nav = "<p class='nav'><a href='/'>← index</a></p>"
    footer = _dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    return TEMPLATE.format(title=path.stem, nav=nav, body=body, footer=footer)


class Handler(BaseHTTPRequestHandler):
    server_version = "commons/1.0"

    def do_GET(self):  # noqa: N802
        raw = unquote(self.path.split("?", 1)[0]).lstrip("/")
        if raw in ("", "index.html"):
            self._send_html(render_index())
            return

        root = ROOT.resolve()
        target = (ROOT / raw).resolve()
        if root not in target.parents or not target.is_file():
            self.send_error(404)
            return

        if target.suffix == ".md":
            self._send_html(render_file(target))
        else:
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    def _send_html(self, text: str):
        data = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((BIND, PORT), Handler)
    print(f"commons serving {ROOT} on http://{BIND}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
