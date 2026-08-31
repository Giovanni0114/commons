#!/usr/bin/env python3
"""commons — host markdown files dropped into /tmp/commons over HTTP."""

from __future__ import annotations

import datetime as _dt
import html
import json
import pathlib
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

import mistune

HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path("/tmp/commons")
BIND = "0.0.0.0"
PORT = 8008
MERMAID_ASSET_PATH = HERE / "static" / "mermaid.min.js"
MERMAID_ASSET_URL = "_assets/mermaid.min.js"


class FileMonitor:
    """Polls a directory for .md file changes, notifies listeners via SSE."""

    def __init__(self, root: pathlib.Path, interval: float = 2.0):
        self.root = root
        self.interval = interval
        self._prev: dict[str, float] = {}
        self._listeners: list[queue.SimpleQueue] = []
        self._lock = threading.Lock()

    def _snapshot(self) -> dict[str, float]:
        """Return {filename: mtime} for all .md files in root."""
        result = {}
        try:
            for p in self.root.iterdir():
                if p.is_file() and p.suffix == ".md":
                    try:
                        result[p.name] = p.stat().st_mtime
                    except OSError:
                        pass
        except OSError:
            pass
        return result

    def _detect_changes(self) -> dict | None:
        """Compare current state to previous. Return change info or None."""
        curr = self._snapshot()
        prev = self._prev

        # Files added or removed → index changed
        if set(curr.keys()) != set(prev.keys()):
            self._prev = curr
            return {"type": "index"}

        # Check for modified files (return first one found)
        for name, mtime in curr.items():
            if prev.get(name) != mtime:
                self._prev = curr
                return {"type": "file", "name": name}

        return None

    def subscribe(self) -> queue.SimpleQueue:
        """Register a new SSE listener. Returns a queue that receives events."""
        q: queue.SimpleQueue = queue.SimpleQueue()
        with self._lock:
            self._listeners.append(q)
        return q

    def unsubscribe(self, q: queue.SimpleQueue) -> None:
        """Remove a listener."""
        with self._lock:
            try:
                self._listeners.remove(q)
            except ValueError:
                pass

    def _notify(self, event: dict) -> None:
        """Push an event to all listeners."""
        with self._lock:
            for q in self._listeners:
                q.put(event)

    def _run(self) -> None:
        """Background loop: poll for changes, notify listeners."""
        self._prev = self._snapshot()
        while not self._stop_event.is_set():
            change = self._detect_changes()
            if change is not None:
                self._notify(change)
            self._stop_event.wait(self.interval)

    def start(self) -> None:
        """Start the monitor background thread."""
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the monitor background thread."""
        self._stop_event.set()
        self._thread.join(timeout=5)


_monitor: FileMonitor | None = None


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
  .mermaid-diagram {{ background: var(--code-bg); border: 1px solid var(--border);
                      border-radius: 6px; margin-bottom: 1rem; overflow-x: auto;
                      padding: 1rem; text-align: center; }}
  .mermaid-diagram svg {{ display: block; height: auto; margin: 0 auto; max-width: none; }}
  .mermaid-error {{ color: var(--red); font-size: 0.85rem; margin: -0.5rem 0 1rem; }}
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
{mermaid_script}
<script>
(function() {{
  if (window.mermaid) {{
    mermaid.initialize({{
      htmlLabels: false,
      startOnLoad: false,
      securityLevel: 'strict',
      suppressErrorRendering: true,
      theme: 'dark',
      secure: Object.keys(mermaid.mermaidAPI.defaultConfig)
    }});
  }}

  var mermaidDiagramId = 0;
  var mermaidRenderQueue = Promise.resolve();

  async function renderMermaidDiagramsNow() {{
    if (!window.mermaid) return;

    var blocks = document.querySelectorAll(
      'pre > code.language-mermaid:not([data-mermaid-processed])'
    );
    for (var i = 0; i < blocks.length; i++) {{
      var code = blocks[i];
      code.setAttribute('data-mermaid-processed', 'true');
      var priorError = code.parentElement.nextElementSibling;
      if (priorError && priorError.classList.contains('mermaid-error')) {{
        priorError.remove();
      }}

      try {{
        var renderSource = code.textContent.split('\\n').filter(
          function(line) {{ return !/^\\s*click\\s+/i.test(line); }}
        ).join('\\n');
        var NativeImage = window.Image;
        window.Image = function() {{
          throw new Error('Images are disabled in Mermaid diagrams.');
        }};
        var result;
        try {{
          result = await mermaid.render(
            'commons-mermaid-' + mermaidDiagramId++,
            renderSource
          );
        }} finally {{
          window.Image = NativeImage;
        }}
        var diagram = document.createElement('div');
        diagram.className = 'mermaid-diagram';
        diagram.innerHTML = result.svg;
        diagram.querySelectorAll('a').forEach(function(link) {{
          link.replaceWith.apply(link, Array.from(link.childNodes));
        }});
        var svg = diagram.querySelector('svg');
        if (svg && svg.viewBox.baseVal.width) {{
          // svg.style.width = svg.viewBox.baseVal.width + 'px';
        }}
        code.parentElement.replaceWith(diagram);
      }} catch (error) {{
        code.removeAttribute('data-mermaid-processed');
        var message = document.createElement('p');
        message.className = 'mermaid-error';
        message.textContent = 'Unable to render Mermaid diagram.';
        code.parentElement.after(message);
        console.error('Mermaid render failed:', error);
      }}
    }}
  }}

  function renderMermaidDiagrams() {{
    mermaidRenderQueue = mermaidRenderQueue.then(renderMermaidDiagramsNow);
    return mermaidRenderQueue;
  }}

  renderMermaidDiagrams();

  var es = new EventSource('/events');
  var currentFile = location.pathname.replace(/^\\//, '');
  var isIndex = currentFile === '' || currentFile === 'index.html';

  es.addEventListener('index', function(e) {{
    if (isIndex) {{
      fetch(location.href)
        .then(function(r) {{ return r.text(); }})
        .then(function(html) {{
          var parser = new DOMParser();
          var doc = parser.parseFromString(html, 'text/html');
          var newBody = doc.querySelector('body');
          if (newBody) {{
            document.body.innerHTML = newBody.innerHTML;
            renderMermaidDiagrams();
          }}
        }});
    }}
  }});

  es.addEventListener('file', function(e) {{
    var data = JSON.parse(e.data);
    if (!isIndex && data.name === currentFile) {{
      fetch(location.href)
        .then(function(r) {{ return r.text(); }})
        .then(function(html) {{
          var parser = new DOMParser();
          var doc = parser.parseFromString(html, 'text/html');
          var newBody = doc.querySelector('body');
          if (newBody) {{
            document.body.innerHTML = newBody.innerHTML;
            renderMermaidDiagrams();
          }}
        }});
    }}
  }});

  es.onerror = function() {{
    setTimeout(function() {{
      es = new EventSource('/events');
    }}, 3000);
  }};
}})();
</script>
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
    return TEMPLATE.format(
        title="commons", nav="", body=body, footer=footer, mermaid_script=""
    )


def render_file(path: pathlib.Path) -> str:
    body = _md()(path.read_text())
    nav = "<p class='nav'><a href='/'>← index</a></p>"
    footer = _dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    return TEMPLATE.format(
        title=path.stem,
        nav=nav,
        body=body,
        footer=footer,
        mermaid_script='<script src="/_assets/mermaid.min.js"></script>',
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "commons/1.0"

    def do_GET(self):  # noqa: N802
        raw = unquote(self.path.split("?", 1)[0]).lstrip("/")

        if raw == "events":
            self._handle_sse()
            return

        if raw == MERMAID_ASSET_URL:
            self._send_javascript(MERMAID_ASSET_PATH)
            return

        if raw in ("", "index.html"):
            self._send_html(render_index())
            return

        target = (ROOT / raw).resolve()
        if not target.is_file():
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

    def _handle_sse(self):
        """Stream Server-Sent Events to the client."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        if _monitor is None:
            return

        q = _monitor.subscribe()
        try:
            while True:
                try:
                    event = q.get(timeout=30)
                    event_type = event.get("type", "unknown")
                    payload = json.dumps(event)
                    self.wfile.write(
                        f"event: {event_type}\ndata: {payload}\n\n".encode()
                    )
                    self.wfile.flush()
                except queue.Empty:
                    # Send keepalive comment to detect dead connections
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            _monitor.unsubscribe(q)

    def _send_html(self, text: str):
        data = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_javascript(self, path: pathlib.Path):
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/javascript; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    global _monitor
    ROOT.mkdir(parents=True, exist_ok=True)
    _monitor = FileMonitor(ROOT)
    _monitor.start()
    server = ThreadingHTTPServer((BIND, PORT), Handler)
    print(
        f"commons serving {ROOT} on http://{BIND}:{PORT} (auto-refresh enabled)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _monitor.stop()
        server.server_close()


if __name__ == "__main__":
    main()
