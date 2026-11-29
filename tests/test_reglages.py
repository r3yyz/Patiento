import copy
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
        self.assertEqual(s.config["diaporama"]["documents"][0]["source"], "x.pptx")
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


class TestEcritureAtomique(unittest.TestCase):
    def test_surrogate_refuse_en_400_et_serveur_intact(self):
        from tests.aide import ServeurTest
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            for chemin, corps in (("/api/messages", '{"texte":"x\\ud800"}'),
                                  ("/api/reglages", '{"cabinet":"x\\ud800"}'),
                                  ("/api/salles", '{"salles":[{"salle":"1\\ud800"}]}')):
                statut, _, rep = s.requete("POST", chemin, corps, h)
                self.assertEqual(statut, 400, chemin)
                self.assertIn("erreur", rep.decode())
            self.assertEqual(s.requete("GET", "/api/etat", None, h)[0], 200)
            self.assertEqual(s.requete("POST", "/api/reglages", '{"duree_appel":1e999}', h)[0], 400)

    def test_echec_d_ecriture_n_applique_rien(self):
        from tests.aide import ServeurTest
        with ServeurTest() as s:
            st = s.app.store
            avant = copy.deepcopy(st.config)

            def echec(*a, **k):
                raise OSError("disque plein")
            st._enregistrer = echec
            for appel in (lambda: st.ajouter_message("Bonjour", ""),
                          lambda: st.definir_salles([{"salle": "9"}]),
                          lambda: st.definir_reglages({"cabinet": "Autre"})):
                with self.assertRaises(OSError):
                    appel()
                self.assertEqual(st.config, avant)
