import pathlib
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import server


class MermaidPageTests(unittest.TestCase):
    def test_mermaid_fence_is_identifiable(self):
        rendered = server._md()("```mermaid\nflowchart LR\nA --> B\n```\n")

        self.assertIn('<code class="language-mermaid">', rendered)
        self.assertIn("flowchart LR", rendered)

    def test_other_fences_remain_ordinary_code(self):
        rendered = server._md()("```python\nprint('ok')\n```\n")

        self.assertIn('<code class="language-python">', rendered)
        self.assertNotIn('class="mermaid-diagram"', rendered)

    def test_file_page_loads_local_mermaid_and_render_hooks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "diagram.md"
            path.write_text("```mermaid\nflowchart LR\nA --> B\n```\n")
            page = server.render_file(path)

        self.assertIn('src="/_assets/mermaid.min.js"', page)
        self.assertNotIn("cdn.", page)
        self.assertIn("renderMermaidDiagrams", page)
        self.assertGreaterEqual(page.count("renderMermaidDiagrams();"), 3)
        self.assertIn("securityLevel: 'strict'", page)
        self.assertIn("theme: 'dark'", page)
        self.assertIn("htmlLabels: false", page)
        self.assertIn("suppressErrorRendering: true", page)
        self.assertIn("Object.keys(mermaid.mermaidAPI.defaultConfig)", page)
        self.assertIn("svg.viewBox.baseVal.width", page)
        self.assertIn("var NativeImage = window.Image", page)
        self.assertIn("window.Image = NativeImage", page)
        self.assertIn("var mermaidRenderQueue = Promise.resolve()", page)

    def test_index_page_does_not_load_mermaid_bundle(self):
        original_root = server.ROOT
        with tempfile.TemporaryDirectory() as directory:
            server.ROOT = pathlib.Path(directory)
            try:
                page = server.render_index()
            finally:
                server.ROOT = original_root

        self.assertNotIn('src="/_assets/mermaid.min.js"', page)


class MermaidAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.httpd.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)

    def test_fixed_mermaid_asset_is_served(self):
        with urllib.request.urlopen(
            self.base_url + "/_assets/mermaid.min.js"
        ) as response:
            body = response.read()
            self.assertEqual(response.headers.get_content_type(), "text/javascript")

        self.assertGreater(len(body), 1_000_000)
        self.assertIn(b"mermaid", body)

    def test_html_does_not_restrict_existing_resources(self):
        original_root = server.ROOT
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / "diagram.md").write_text("```mermaid\nflowchart LR\nA --> B\n```\n")
            server.ROOT = root
            try:
                with urllib.request.urlopen(
                    self.base_url + "/diagram.md"
                ) as response:
                    policy = response.headers["Content-Security-Policy"]
            finally:
                server.ROOT = original_root

        self.assertIsNone(policy)

    def test_asset_route_does_not_expose_other_files(self):
        with self.assertRaises(urllib.error.HTTPError) as context:
            urllib.request.urlopen(self.base_url + "/_assets/../server.py")

        self.assertEqual(context.exception.code, 404)


class MermaidDocumentationTests(unittest.TestCase):
    def test_readme_documents_mermaid_fences(self):
        readme = (server.HERE / "README.md").read_text().lower()

        self.assertIn("## mermaid diagrams", readme)
        self.assertIn("```mermaid", readme)
        self.assertIn("external images", readme)

    def test_agent_skill_mentions_mermaid(self):
        skill = (server.HERE / "skill" / "commons" / "SKILL.md").read_text().lower()

        self.assertIn("mermaid", skill)


if __name__ == "__main__":
    unittest.main()
