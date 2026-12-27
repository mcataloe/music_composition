import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import doctor


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def put(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data)
        return p

    def test_links_and_anchors(self):
        self.put("README.md", "[valid](a.md#same-1)\n[bad](a.md#absent)\n[missing](x.md)\n```md\n[example](fake.md)\n```\n")
        self.put("a.md", "# Same\nFirst\n# Same\nSecond")
        errors = []
        self.assertEqual(doctor.check_links(self.root, errors), 3)
        self.assertEqual(len(errors), 2)

    def test_public_boundary(self):
        self.put("docs/songs/private-example.md", "# synthetic")
        errors = []
        doctor.check_public(self.root, errors)
        self.assertEqual(len(errors), 1)

    def test_pin_and_stale_refs(self):
        sha = "a" * 40
        self.put("docs/framework-dependency.md", f"- **Pinned commit:** `{sha}`")
        self.put("docs/rules.md", "[stale](https://github.com/mcataloe/music_composition/blob/main/docs/rules.md)")
        errors = []
        doctor.check_pin(self.root, self.root, sha, errors)
        self.assertEqual(len(errors), 1)
        errors = []
        doctor.check_pin(self.root, self.root, "b" * 40, errors)
        self.assertEqual(len(errors), 2)

    def test_malformed_pin(self):
        self.put("docs/framework-dependency.md", "- **Pinned commit:** `main`")
        with self.assertRaises(ValueError):
            doctor.read_pin(self.root)

    def test_package_missing_caption_and_valid_manual(self):
        text = '<!-- doctor-package: {"state":"recorded","tool":"suno","lyrics":"#words","style":"#style","configuration":"#controls"} -->\n# Words\nsynthetic\n# Style\ntest\n# Controls\ntest'
        errors = []
        doctor.check_package(text, "example", "Lyrics / composition drafted", errors, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("caption", errors[0])
        text = '<!-- doctor-package: {"state":"recorded","tool":"manual","lyrics":"#words"} -->\n# Words\nsynthetic'
        errors = []
        doctor.check_package(text, "example", "Lyrics / composition drafted", errors, [])
        self.assertFalse(errors)

    def test_pending_cannot_be_ready(self):
        text = '<!-- doctor-package: {"state":"pending","reason":"configuration unresolved"} -->'
        errors = []
        doctor.check_package(text, "example", "Execution package ready", errors, [])
        self.assertEqual(len(errors), 1)

    def test_catalog_stage_mismatch(self):
        self.put("docs/catalog.md", "| Status | Current stage | Dossier |\n|---|---|---|\n| In development | Brief approved | [Dossier](songs/example.md) |\n")
        self.put("docs/songs/example.md", '# Example\n**Catalog membership:** Catalog\n**Lifecycle stage:** Discovery\n<!-- doctor-package: {"state":"pending","reason":"not drafted"} -->')
        errors = []
        self.assertEqual(doctor.check_catalog(self.root, "docs/catalog.md", errors, []), (1, 1))
        self.assertEqual(len(errors), 1)
        self.assertIn("lifecycle stage mismatch", errors[0])

    def test_catalog_malformed_row_and_unrelated_table(self):
        self.put("docs/catalog.md", "| Status | Current stage | Dossier |\n|---|---|---|\n| Backlog | Concept backlog |\n| Backlog | Concept backlog | — |\n\n| Other | Table |\n|---|---|\n| A | B |")
        errors = []
        self.assertEqual(doctor.check_catalog(self.root, "docs/catalog.md", errors, []), (1, 0))
        self.assertEqual(len(errors), 1)
        self.assertIn("malformed catalog row", errors[0])

    def test_catalog_valid_instrumental_and_supplemental(self):
        self.put("docs/catalog.md", "| Status | Current stage | Dossier |\n|---|---|---|\n| In development | Rendered / recorded | [Dossier](songs/example.md) |\n| Backlog | Concept backlog | — |")
        self.put("docs/songs/example.md", '# Example\n**Catalog membership:** Catalog\n**Lifecycle stage:** Rendered / recorded\n<!-- doctor-package: {"state":"not-applicable","reason":"Instrumental, no lyrics"} -->')
        self.put("docs/songs/aux.md", "# Aux\n**Catalog membership:** Supplemental")
        errors = []
        self.assertEqual(doctor.check_catalog(self.root, "docs/catalog.md", errors, []), (2, 2))
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
