"""Every brand in the registry is complete: its steps exist and every string it needs is translated."""
import importlib.util
import json
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "smart_scale"


@unittest.skipUnless(importlib.util.find_spec("homeassistant"), "requires Home Assistant Core")
class RegistryTest(unittest.TestCase):
    def test_brands_are_complete(self):
        from custom_components.smart_scale import PLATFORMS
        from custom_components.smart_scale.config_flow import SmartScaleFlow
        from custom_components.smart_scale.registry import BRANDS

        languages = [ROOT / "strings.json", *sorted((ROOT / "translations").glob("*.json"))]
        for name, brand in BRANDS.items():
            with self.subTest(brand=name):
                self.assertEqual(brand.model, name)
                self.assertLessEqual(set(brand.platforms), set(PLATFORMS))
                for step in filter(None, (brand.add_step, brand.reconfigure_step)):
                    self.assertTrue(hasattr(SmartScaleFlow, f"async_step_{step}"), step)
                for path in sorted((ROOT / "frontend" / "i18n").glob("*.json")):
                    labels = json.loads(path.read_text("utf-8"))["backend"]["sources"]
                    self.assertLessEqual(set(brand.sources), set(labels), path.name)
                for path in languages:
                    config = json.loads(path.read_text())["config"]
                    if brand.add_step:
                        self.assertIn(brand.add_step, config["step"]["user"]["menu_options"], path.name)
                    if not brand.reconfigure_step:
                        self.assertIn(f"{name}_no_options", config["abort"], path.name)

    def test_panel_text_has_the_same_keys(self):
        def keys(node, prefix=""):
            if isinstance(node, dict):
                return set().union(*(keys(v, f"{prefix}/{k}") for k, v in node.items())) if node else {prefix}
            return {prefix}
        files = sorted((ROOT / "frontend" / "i18n").glob("*.json"))
        first = keys(json.loads(files[0].read_text("utf-8")))
        for path in files[1:]:
            with self.subTest(language=path.stem):
                self.assertEqual(keys(json.loads(path.read_text("utf-8"))), first)

    def test_panel_reads_only_texts_that_exist(self):
        """Every `t.<name>` the panel reads exists in each catalog: a removed key only fails at runtime."""
        used = set()
        for source in (ROOT.parent.parent / "frontend" / "src").glob("*.ts"):
            used |= set(re.findall(r"\bt\.([A-Za-z_]\w*)", source.read_text("utf-8")))
        for path in sorted((ROOT / "frontend" / "i18n").glob("*.json")):
            panel = json.loads(path.read_text("utf-8"))["panel"]
            # loadTexts adds these from other sections; `t` also names sub-objects such as the details texts.
            known = set(panel) | {"params", "sources", "identityOwner", "identityMember"}
            known |= {k for v in panel.values() if isinstance(v, dict) for k in v}
            with self.subTest(language=path.stem):
                self.assertEqual(sorted(used - known), [])

    def test_panel_text_has_no_broken_values(self):
        """Catalog values are text or "{0}" templates; a value computed once at extraction leaves traces like these."""
        def leaves(node, path=""):
            if isinstance(node, dict):
                for key, value in node.items():
                    yield from leaves(value, f"{path}.{key}")
            elif isinstance(node, list):
                for i, value in enumerate(node):
                    yield from leaves(value, f"{path}[{i}]")
            else:
                yield path, node
        for path in sorted((ROOT / "frontend" / "i18n").glob("*.json")):
            for key, value in leaves(json.loads(path.read_text("utf-8"))):
                with self.subTest(language=path.stem, key=key):
                    self.assertNotRegex(str(value), r"Invalid Date|NaN|undefined|\[object ")

    def test_translations_have_the_same_keys(self):
        def keys(node, prefix=""):
            if not isinstance(node, dict):
                return {prefix}
            return set().union(*(keys(v, f"{prefix}/{k}") for k, v in node.items())) if node else {prefix}
        source = keys(json.loads((ROOT / "strings.json").read_text()))
        for path in (ROOT / "translations").glob("*.json"):
            with self.subTest(language=path.stem):
                self.assertEqual(keys(json.loads(path.read_text())), source)


class CodeLanguageTest(unittest.TestCase):
    """Code, comments, errors and tests are in English; other languages live in translation files and docs."""

    def test_no_chinese_outside_translations(self):
        import re
        han = re.compile(r"[\u4e00-\u9fff]")
        repo = ROOT.parents[1]
        allowed = {ROOT / "strings.json"}
        found = []
        for path in [*ROOT.rglob("*"), *(repo / "tests").rglob("*"), *(repo / "frontend" / "src").rglob("*")]:
            if path.suffix not in {".py", ".js", ".ts", ".yaml", ".json"} or "__pycache__" in path.parts:
                continue
            if path in allowed or path.parent.name in {"translations", "i18n"}:
                continue
            for number, line in enumerate(path.read_text("utf-8").splitlines(), 1):
                if han.search(line):
                    found.append(f"{path.relative_to(repo)}:{number}")
        self.assertEqual(found, [])
