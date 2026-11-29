"""Diaporama en plusieurs documents : ajout à la suite, ordre, retrait, anciennes configurations."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from patiento.conversion import MAX_DOCUMENTS, MAX_PAGES_TOTAL
from patiento.etat import Store, Voix
from tests.aide import ServeurTest

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class TestDocuments(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.addCleanup(self._d.cleanup)
        self.dossier = Path(self._d.name)
        self.s = Store(Voix(""), self.dossier)

    def ajouter(self, doc_id, pages, nom):
        (self.s.slides_dir / doc_id).mkdir(parents=True)
        fichiers = [f"diapo-{i + 1}.png" for i in range(pages)]
        self.s.fin_conversion(doc_id, fichiers, nom)
        return fichiers

    def public(self):
        return self.s.etat_public(type("A", (), {"role": "admin", "salles": None, "verrouille": False})())["diaporama"]

    def test_ajout_a_la_suite(self):
        self.ajouter("a", 2, "affiches.pdf")
        self.ajouter("b", 1, "horaires.png")
        d = self.public()
        self.assertEqual([x["source"] for x in d["documents"]], ["affiches.pdf", "horaires.png"])
        self.assertEqual(d["images"], ["/diapos/a/diapo-1.png", "/diapos/a/diapo-2.png", "/diapos/b/diapo-1.png"])
        self.assertEqual(d["documents"][0]["pages"], 2)
        self.assertEqual(d["documents"][0]["apercu"], "/diapos/a/diapo-1.png")
        self.assertTrue((self.s.slides_dir / "a").exists())

    def test_ordre(self):
        self.ajouter("a", 1, "a.pdf")
        self.ajouter("b", 1, "b.pdf")
        version = self.public()["version"]
        self.s.ordonner_documents(["b", "a"])
        self.assertEqual([x["id"] for x in self.public()["documents"]], ["b", "a"])
        self.assertNotEqual(self.public()["version"], version)  # l'écran repart
        for mauvais in (["a"], ["a", "a"], ["a", "c"], "a,b", None):
            with self.assertRaises(ValueError):
                self.s.ordonner_documents(mauvais)

    def test_retrait_d_un_document(self):
        self.ajouter("a", 1, "a.pdf")
        self.ajouter("b", 1, "b.pdf")
        self.s.supprimer_document("a")
        self.assertEqual([x["id"] for x in self.public()["documents"]], ["b"])
        self.assertFalse((self.s.slides_dir / "a").exists())
        self.assertTrue((self.s.slides_dir / "b").exists())
        with self.assertRaises(KeyError):
            self.s.supprimer_document("a")
        with self.assertRaises(KeyError):
            self.s.supprimer_document("../config.json")

    def test_tout_retirer_efface_le_message(self):
        self.ajouter("a", 1, "a.pdf")
        self.s.supprimer_diaporama()
        self.assertEqual(self.public()["images"], [])
        self.assertEqual(self.s.conversion["etat"], "inactif")
        self.assertFalse((self.s.slides_dir / "a").exists())

    def test_limites(self):
        self.ajouter("a", MAX_PAGES_TOTAL - 1, "gros.pdf")
        with self.assertRaisesRegex(ValueError, str(MAX_PAGES_TOTAL)):
            self.ajouter("b", 2, "trop.pdf")
        self.s.supprimer_diaporama()
        for i in range(MAX_DOCUMENTS):
            self.ajouter(f"d{i}", 1, f"{i}.png")
        with self.assertRaisesRegex(ValueError, str(MAX_DOCUMENTS)):
            self.ajouter("x", 1, "x.png")

    def test_persistance(self):
        self.ajouter("a", 1, "a.pdf")
        s2 = Store(Voix(""), self.dossier)
        self.assertEqual(s2.config["diaporama"]["documents"][0]["source"], "a.pdf")

    def test_ancienne_configuration(self):
        ancienne = {"diaporama": {"version": "v1", "fichiers": ["diapo-1.png"], "source": "x.pdf", "date": "01/11/2026"}}
        (self.dossier / "config.json").write_text(json.dumps(ancienne), encoding="utf-8")
        s = Store(Voix(""), self.dossier)
        self.assertEqual(s.config["diaporama"], {"documents": [
            {"id": "v1", "fichiers": ["diapo-1.png"], "source": "x.pdf", "date": "01/11/2026"}]})
        vide = {"diaporama": {"version": "", "fichiers": [], "source": "", "date": ""}}
        (self.dossier / "config.json").write_text(json.dumps(vide), encoding="utf-8")
        self.assertEqual(Store(Voix(""), self.dossier).config["diaporama"], {"documents": []})


class TestApiDocuments(unittest.TestCase):
    def deposer(self, s, h, nom):
        statut = s.requete("POST", "/api/diaporama", PNG,
                           {**h, "X-Nom-Fichier": nom, "Content-Type": "application/octet-stream"})[0]
        for _ in range(100):
            if s.app.store.conversion["etat"] != "en_cours":
                break
            time.sleep(0.05)
        return statut

    def test_deux_depots_puis_gestion(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("secretariat")
            self.assertEqual(self.deposer(s, h, "un.png"), 202)
            self.assertEqual(self.deposer(s, h, "deux.png"), 202)
            docs = s.app.store.config["diaporama"]["documents"]
            self.assertEqual([d["source"] for d in docs], ["un.png", "deux.png"])
            ids = [d["id"] for d in docs]
            self.assertNotEqual(ids[0], ids[1])
            statut = s.requete("POST", "/api/diaporama/ordre", json.dumps({"ids": ids[::-1]}), h)[0]
            self.assertEqual(statut, 200)
            statut = s.requete("POST", "/api/diaporama/document/suppression", json.dumps({"id": ids[0]}), h)[0]
            self.assertEqual(statut, 200)
            self.assertEqual([d["source"] for d in s.app.store.config["diaporama"]["documents"]], ["deux.png"])
            statut = s.requete("POST", "/api/diaporama/document/suppression", json.dumps({"id": "inconnu"}), h)[0]
            self.assertEqual(statut, 404)

    def test_praticien_refuse(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("praticien", ["1"])
            for chemin, corps in (("/api/diaporama/ordre", {"ids": []}), ("/api/diaporama/document/suppression", {"id": "a"})):
                self.assertEqual(s.requete("POST", chemin, json.dumps(corps), h)[0], 403)


if __name__ == "__main__":
    unittest.main()
