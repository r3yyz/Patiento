import tempfile
import time
import unittest
from unittest import mock

from patiento.etat import Store, Voix, composer_appel

NOMS = ["Łukasz", "Şahin", "Dvořák", "Nguyễn", "Đặng", "Zażółć", "St. Jean", "محمد", "Иванов"]


class TestAppels(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.addCleanup(self._d.cleanup)
        self.s = Store(Voix(""), self._d.name)

    def test_civilite_ignoree_hors_format_civilite(self):
        self.s.definir_reglages({"format_appel": "initiale_nom"})
        self.s.appeler("1", {"x": "y" * 1000}, "Martin", "J")
        self.assertEqual(self.s.attente[0]["civilite"], "")

    def test_noms_unicode(self):
        for nom in NOMS:
            self.s.appeler("1", "Mme", nom, "")
        for nom in ("M4rtin", ""):
            with self.assertRaises(ValueError):
                self.s.appeler("1", "Mme", nom, "")

    def test_formats(self):
        c = composer_appel("civilite_nom", "Mme", "Martin", "", "", "", "3")
        self.assertEqual(c["identite"], "Mme Martin")
        self.assertEqual(c["phrase"], "Mme Martin est attendue en salle 3")
        self.assertEqual(c["vocal_complet"], "Madame Martin est attendue en salle 3.")
        c = composer_appel("initiale_nom", "", "Martin", "J", "", "", "3")
        self.assertEqual((c["identite"], c["phrase"]), ("J. Martin", "J. Martin, salle 3"))
        c = composer_appel("numero", "", "", "", "12", "", "3")
        self.assertEqual((c["identite"], c["vocal_complet"]), ("N° 12", "Numéro 12, salle 3."))
        for args in (("initiale_nom", "", "Martin", "", "", "", "3"),
                     ("numero", "", "", "", "12 34", "", "3"),
                     ("numero", "", "", "", "", "", "3")):
            with self.assertRaises(ValueError):
                composer_appel(*args)

    def test_discret_et_prononciation(self):
        a = self.s.appeler("1", "Mme", "Martin", "", numero="7", discret=True)
        self.assertEqual(a["identite"], "N° 7")
        a = self.s.appeler("2", "M.", "Dvořák", "", prononciation="Dvorjak")
        self.assertNotIn("prononciation", a)
        self.assertIn("Dvorjak", self.s.attente[-1]["vocal"])
        self.assertNotIn("Dvorjak", a["phrase"])

    def test_discret_ne_garde_pas_le_nom(self):
        a = self.s.appeler("1", "Mme", "Zorglub", "Q", numero="7", discret=True, prononciation="Zorglub")
        self.assertNotIn("Zorglub", repr(self.s._appel_public(self.s.attente[0])))
        self.assertNotIn("Zorglub", repr(self.s.attente[0]))
        self.assertEqual((a["nom"], a["civilite"], a["precision"]), ("", "", ""))

    def test_file_bornee(self):
        for i in range(20):
            self.s.appeler("1", "M.", "Nom" + "a" * i, "")
        with self.assertRaises(ValueError) as e:
            self.s.appeler("1", "M.", "Dernier", "")
        self.assertEqual(str(e.exception), "La file d'appels est pleine, réessayez dans quelques instants.")

    def test_doublon_apres_passage(self):
        self.s.appeler("1", "Mme", "Martin", "")
        t = time.monotonic()
        self.s.avancer(t)
        self.s.avancer(t + 30)          # terminé, dans les récents
        self.s.appeler("1", "Mme", "Martin", "")
        self.assertEqual(len(self.s.attente), 0)
        with mock.patch("time.monotonic", return_value=t + 41):
            self.s.appeler("1", "Mme", "Martin", "")
        self.assertEqual(len(self.s.attente), 1)

    def test_saut_horloge_murale(self):
        self.s.appeler("1", "Mme", "Martin", "")
        t = time.monotonic()
        self.s.avancer(t)
        with mock.patch("time.time", return_value=time.time() + 100000):
            self.s.avancer(t + 5)
        self.assertIsNotNone(self.s.actuel)
        self.s.avancer(t + 25)
        self.assertIsNone(self.s.actuel)


if __name__ == "__main__":
    unittest.main()
