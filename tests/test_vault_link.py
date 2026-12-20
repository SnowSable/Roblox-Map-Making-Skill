"""Regression checks for a relocated skill and data vault."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import map_vault as vault
import vault_link as link
import materials
from kit_geometry import Kit


class PairTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "Other account/Map Vault"
        self.asset = self.root / "Assets/Bushes/boxwood_high.glb"
        self.asset.parent.mkdir(parents=True)
        k = Kit()
        k.box("Test", (0, 100, 0), (0, 0, 0), (1, 1, 1))
        self.asset.write_bytes(k.glb())
        self.recipe = self.asset.with_suffix(".json")
        self.recipe.write_text(
            json.dumps(dict(recipe=dict(kind="bush", quality="high", seed=2)))
        )
        vault.index(self.root)

    def test_search_and_overrides(self):
        rows = vault.read_index(self.root / "Index.json")
        model = link.find(self.root, rows, "boxwood bush", "recipe", "high")[0]
        with link.session(self.root, False) as use:
            obj = link.expand(dict(**model["instance"], id="Shrub", x=1, z=2, seed=4))
            self.assertEqual(obj, dict(kind="bush", id="Shrub", x=1, z=2, seed=4))
            self.assertEqual(len(use["assets"]), 1)
            with self.assertRaises(ValueError):
                link.expand(dict(**model["instance"], kind="door"))

    def test_session_and_tamper(self):
        ref = "vault:Bushes/boxwood_high.json"
        with patch.dict(os.environ, {"MAP_VAULT": str(self.root.parent)}):
            with link.session(self.root, False):
                self.assertEqual(Path(vault.resolve(ref)), self.recipe)
                with link.session(self.root, True):
                    with self.assertRaises(FileNotFoundError):
                        vault.resolve(ref)
                self.recipe.write_text("{}")
                with self.assertRaises(ValueError):
                    vault.resolve(ref)
            self.assertEqual(vault.location(), self.root.parent)

    def test_relocated_inputs(self):
        db = vault.read_index(self.root / "Index.json")
        rel = "Bushes/boxwood_high.json"
        log = self.root / "vault-use.json"
        log.write_text(
            json.dumps(
                dict(mode="paired", verifiedInputs={"vault:" + rel: db[rel]["sha256"]})
            )
        )
        self.assertFalse(link.verify(self.root, log)["errors"])
        self.recipe.write_text("{}")
        self.assertTrue(link.verify(self.root, log)["errors"])

    def test_toolkit_drift_and_previews(self):
        toolkit = self.root / "Assets/Toolkit"
        toolkit.mkdir()
        (toolkit / "SKILL.md").write_text("example")
        ignored = toolkit / "__pycache__/generated.pyc"
        ignored.parent.mkdir()
        ignored.write_bytes(b"cache")
        vault.refresh(self.root)
        (toolkit / "Example.json").write_text("{}")
        self.assertFalse(link.status(self.root, toolkit)["errors"])
        self.assertNotIn(
            "Toolkit/__pycache__/generated.pyc",
            vault.read_index(self.root / "Index.json"),
        )
        (toolkit / "SKILL.md").write_text("changed")
        self.assertTrue(link.status(self.root, toolkit)["errors"])
        card = next((self.root / "Visual library").glob("*.png"))
        card.unlink()
        self.assertTrue(
            any("Missing preview" in e for e in vault.doctor(self.root)["errors"])
        )

    def test_search_subject_and_maps(self):
        base = self.root / "Assets"
        for rel in (
            "Lighting Fixtures/Japanese/sakuraPaper.png",
            "Botanicals/sakura.png",
            "Finishes/512/brick_color.png",
            "Finishes/512/brick_normal.png",
        ):
            f = base / rel
            f.parent.mkdir(exist_ok=True, parents=True)
            f.write_bytes(b"sample")
        vault.index(self.root)
        rows = vault.read_index(self.root / "Index.json")
        self.assertEqual(len(link.find(self.root, rows, "cherry blossom tree")), 1)
        result = link.find(self.root, rows, "brick wall")[0]
        self.assertEqual(result["maps"], ["vault:Finishes/512/brick_normal.png"])

    def test_native_bake_size(self):
        self.assertEqual(materials.bake_size("timber", 1024), 512)
        self.assertEqual(materials.bake_size("timber", 256), 256)
        self.assertEqual(materials.bake_size("cedar", 1024), 1024)
