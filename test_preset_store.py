import json
import tempfile
import unittest
from pathlib import Path

from versus_randomizer_gui import PresetStore


class PresetStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "presets.json"
        self.store = PresetStore(self.path)

    def tearDown(self):
        self.directory.cleanup()

    def test_categories_remain_separate_and_persist_across_store_instances(self):
        nickname_layout = ["Player 1", "Player 2", "", ""]
        weight_setup = {"Character": {"weight": 70, "classes": {"Career": 30}}}

        self.assertTrue(self.store.save("nicknames", "Shared", nickname_layout))
        self.assertTrue(self.store.save("weights", "Shared", weight_setup))

        reloaded_store = PresetStore(self.path)
        self.assertEqual(reloaded_store.list_names("nicknames"), ["Shared"])
        self.assertEqual(reloaded_store.list_names("weights"), ["Shared"])
        self.assertEqual(reloaded_store.get("nicknames", "Shared"), nickname_layout)
        self.assertEqual(reloaded_store.get("weights", "Shared"), weight_setup)
        self.assertEqual(reloaded_store.get_last_selected("nicknames"), "Shared")
        self.assertEqual(reloaded_store.get_last_selected("weights"), "Shared")

    def test_duplicate_names_require_explicit_overwrite(self):
        self.store.save("nicknames", "Team", ["Original"])

        self.assertFalse(self.store.save("nicknames", "Team", ["Changed"]))
        self.assertEqual(self.store.get("nicknames", "Team"), ["Original"])
        self.assertTrue(self.store.save("nicknames", "Team", ["Changed"], overwrite=True))
        self.assertEqual(self.store.get("nicknames", "Team"), ["Changed"])

    def test_rename_is_atomic_and_remembers_the_new_name(self):
        self.store.save("nicknames", "Old", ["Original"])
        self.store.save("nicknames", "Existing", ["Existing data"])

        self.assertFalse(self.store.rename("nicknames", "Old", "Existing", ["New data"]))
        self.assertEqual(self.store.get("nicknames", "Old"), ["Original"])
        self.assertTrue(
            self.store.rename(
                "nicknames",
                "Old",
                "Existing",
                ["New data"],
                overwrite=True,
            )
        )

        self.assertEqual(self.store.list_names("nicknames"), ["Existing"])
        self.assertEqual(self.store.get("nicknames", "Existing"), ["New data"])
        self.assertEqual(self.store.get_last_selected("nicknames"), "Existing")

    def test_delete_only_removes_the_selected_category(self):
        self.store.save("nicknames", "Shared", ["Player"])
        self.store.save("weights", "Shared", {"Character": {"weight": 100, "classes": {}}})

        self.assertTrue(self.store.delete("nicknames", "Shared"))
        self.assertEqual(self.store.list_names("nicknames"), [])
        self.assertIsNone(self.store.get_last_selected("nicknames"))
        self.assertEqual(self.store.get("weights", "Shared")["Character"]["weight"], 100)
        self.assertFalse(self.store.delete("nicknames", "Shared"))

    def test_legacy_presets_restore_the_last_saved_name(self):
        self.path.write_text(
            json.dumps({
                "nicknames": {
                    "Earlier": ["First"],
                    "Latest": ["Second"],
                },
                "weights": {},
            }),
            encoding="utf-8",
        )

        self.assertEqual(self.store.get_last_selected("nicknames"), "Latest")

    def test_invalid_json_is_reported_instead_of_silently_discarded(self):
        self.path.write_text("{", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            self.store.list_names("nicknames")

    def test_blank_or_placeholder_names_are_rejected(self):
        for name in ("", "  ", "No saved presets"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.store.save("nicknames", name, [])

    def test_strengths_category_persists_and_can_clear_last_selected(self):
        strength_setup = {"Mercenary": 8, "Huntsman": 3}
        self.assertTrue(self.store.save("strengths", "Custom Meta", strength_setup))

        reloaded_store = PresetStore(self.path)
        self.assertEqual(reloaded_store.list_names("strengths"), ["Custom Meta"])
        self.assertEqual(reloaded_store.get("strengths", "Custom Meta"), strength_setup)
        self.assertEqual(reloaded_store.get_last_selected("strengths"), "Custom Meta")

        reloaded_store.mark_selected("strengths", None)
        self.assertIsNone(PresetStore(self.path).get_last_selected("strengths"))


if __name__ == "__main__":
    unittest.main()
