import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from patiento.etat import DEFAULT_CONFIG, Store, Voix


class TestReglages(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.addCleanup(self._d.cleanup)
        self.dossier = Path(self._d.name)
        self.s = Store(Voix(""), self.dossier)

    def test_atomique(self):
        avant = self.s.config["duree_appel"]
        with self.assertRaises(ValueError):
            self.s.definir_reglages({"duree_appel": 99, "horaires": {"debut": "25:00", "fin": "21:00"}})
        self.assertEqual(self.s.config["duree_appel"], avant)
        with self.assertRaises(ValueError):
            self.s.definir_reglages({"horaires": "08:00"})

    def test_valeurs_hors_liste(self):
        for cle in ("format_appel", "annonce_vocale"):
            with self.assertRaises(ValueError):
                self.s.definir_reglages({cle: "inconnu"})
        self.s.definir_reglages({"format_appel": "numero", "verrouillage_minutes": 99})
        self.assertEqual(self.s.config["format_appel"], "numero")
        self.assertEqual(self.s.config["verrouillage_minutes"], 30)

    def test_ancienne_configuration(self):
        ancienne = {"salles": [{"salle": "9", "praticien": "Dr X"}],
                    "diaporama": {"version": "v", "fichiers": ["a.png"], "source": "x.pptx", "date": ""}}
        (self.dossier / "config.json").write_text(json.dumps(ancienne), encoding="utf-8")
        s = Store(Voix(""), self.dossier)
        self.assertEqual(s.config["salles"][0]["salle"], "9")
        self.assertEqual(s.config["diaporama"]["source"], "x.pptx")
        self.assertIs(s.config["afficher_recents"], False)

    def test_mode_640(self):
        self.s.definir_reglages({"duree_appel": 30})
        mode = stat.S_IMODE(os.stat(self.dossier / "config.json").st_mode)
        self.assertEqual(mode, 0o640)

    def test_configuration_vierge(self):
        self.assertEqual([x["salle"] for x in DEFAULT_CONFIG["salles"]], ["1", "2", "3"])
        self.assertTrue(all(x["pole"] == "" for x in DEFAULT_CONFIG["salles"]))


if __name__ == "__main__":
    unittest.main()
