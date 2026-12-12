"""The runtime lives outside editable projects, including on installed systems."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import dstack_bundle
from dstack_bridges import _load_three_module_data_uri
from dstack_bundle import bundle_js


class OfflineBundleTests(unittest.TestCase):
    def test_stale_modules_require_explicit_reinstallation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "package.json").write_bytes((SKILL / "runtime/package.json").read_bytes())
            modules = root / "node_modules"
            (modules / ".bin").mkdir(parents=True)
            (modules / ".bin/esbuild").touch()
            (modules / "esbuild").mkdir()
            (modules / "esbuild/package.json").write_text('{"version":"0.0.0"}')
            with patch.multiple(dstack_bundle, _RUNTIME=root, _CACHE=root / "missing"), patch("subprocess.run") as run:
                with self.assertRaisesRegex(FileNotFoundError, "install.sh .*--with-runtime"):
                    bundle_js("window.value = 1")
                run.assert_not_called()

    def test_offline_exports_reject_external_imports(self):
        with self.assertRaisesRegex(ValueError, "external imports"):
            bundle_js('import "https://example.invalid/remote.js";')

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright is optional")
    def test_external_figure_and_standalone_three_module_run_offline(self):
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as folder:
            figure = Path(folder) / "editable figure.js"
            # The project's dependency must not take precedence over dstack's Three.
            shadow = figure.parent / "node_modules/three"
            shadow.mkdir(parents=True)
            (shadow / "index.js").write_text('throw new Error("wrong module");')
            figure.write_text(
                """
                import { Vector3 } from 'three';
                import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
                import { TrackingContext } from 'portalgl/track';
                const source = new TrackingContext();
                source.destroy();
                window.figure = [new Vector3(2, 3, 6).length(), new RoundedBoxGeometry().isBufferGeometry];
                window.label = '</sCrIpT >';
                """
            )
            inline = bundle_js(f"import {json.dumps(str(figure))};")
        self.assertNotIn("</script", inline.lower())
        for name in ("portalgl", "three", "tiny-emitter"):
            self.assertIn(f"/*! {name}\n", inline)

        with sync_playwright() as pw:
            chromium = os.environ.get("DSTACK_TEST_CHROMIUM")
            if not chromium and not Path(pw.chromium.executable_path).is_file():
                self.skipTest("Install Playwright Chromium or set DSTACK_TEST_CHROMIUM")
            browser = pw.chromium.launch(executable_path=chromium)
            page = browser.new_page(offline=True)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_content(f"<body><script>{inline}</script></body>")
            self.assertEqual(errors, [])
            self.assertEqual(page.evaluate("window.figure"), [7, True])
            self.assertEqual(page.evaluate("window.label"), "</sCrIpT >")
            # The offline import map needs both core and renderer exports from one data URL.
            page.goto("about:blank")
            exports = page.evaluate(
                "async url => { const m = await import(url); return [typeof m.Scene, typeof m.WebGLRenderer] }",
                _load_three_module_data_uri(),
            )
            self.assertEqual(exports, ["function", "function"])
            browser.close()
