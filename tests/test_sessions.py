import tempfile
import unittest
from pathlib import Path

from patiento.postes import Postes
from tests.test_postes import Horloge


class TestSessions(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.addCleanup(self._d.cleanup)
        self.dir = Path(self._d.name)
        self.h = Horloge()
        self.p = Postes(self.dir, self.h)
        self.jeton = self.p.consommer_code(self.p.creer_code("PC partagé", "praticien", ["1", "2"], partage=True))
        self.uid = self.p.creer_utilisateur("Dr Test", ["2", "3"], "1234")

    def test_code_invalide(self):
        for mauvais in ("123", "1234567", "abcd", "12 4"):
            with self.assertRaises(ValueError):
                self.p.creer_utilisateur("X", None, mauvais)
            with self.assertRaises(ValueError):
                self.p.definir_code(self.uid, mauvais)

    def test_code_stocke_en_empreinte(self):
        texte = (self.dir / "postes.json").read_text()
        self.assertNotIn("1234", texte)
        self.assertIn("sel", texte)

    def test_verrouille_sans_session(self):
        a = self.p.acces(self.jeton)
        self.assertTrue(a.verrouille)
        self.assertEqual(a.salles, frozenset())

    def test_session_intersection(self):
        s = self.p.ouvrir_session(self.jeton, self.uid, "1234")
        a = self.p.acces(self.jeton, s)
        self.assertFalse(a.verrouille)
        self.assertEqual((a.utilisateur, a.salles), ("Dr Test", frozenset({"2"})))

    def test_changer_le_code_ferme_les_sessions(self):
        s = self.p.ouvrir_session(self.jeton, self.uid, "1234")
        self.p.definir_code(self.uid, "5678")
        self.assertTrue(self.p.acces(self.jeton, s).verrouille)

    def test_inactivite_et_toucher(self):
        s = self.p.ouvrir_session(self.jeton, self.uid, "1234")
        self.h.t += 4 * 60
        self.assertFalse(self.p.acces(self.jeton, s).verrouille)  # lecture : ne repousse pas
        self.p.acces(self.jeton, s, toucher=True)                 # écriture : repousse
        self.h.t += 4 * 60
        self.assertFalse(self.p.acces(self.jeton, s).verrouille)
        self.h.t += 2 * 60
        self.assertTrue(self.p.acces(self.jeton, s).verrouille)

    def test_lecture_ne_repousse_pas(self):
        s = self.p.ouvrir_session(self.jeton, self.uid, "1234")
        self.h.t += 4 * 60
        self.p.acces(self.jeton, s)
        self.h.t += 2 * 60
        self.assertTrue(self.p.acces(self.jeton, s).verrouille)

    def test_blocage_apres_cinq_echecs(self):
        for _ in range(5):
            with self.assertRaises(ValueError):
                self.p.ouvrir_session(self.jeton, self.uid, "0000")
        with self.assertRaises(ValueError):
            self.p.ouvrir_session(self.jeton, self.uid, "1234")
        self.h.t += 5 * 60 + 1
        self.assertTrue(self.p.ouvrir_session(self.jeton, self.uid, "1234"))

    def test_poste_non_partage_garde_titulaire(self):
        j = self.p.consommer_code(self.p.creer_code("PC perso", "praticien", ["1"], titulaire="Dr Solo"))
        a = self.p.acces(j)
        self.assertEqual((a.utilisateur, a.verrouille), ("Dr Solo", False))

    def test_sessions_perdues_au_redemarrage(self):
        s = self.p.ouvrir_session(self.jeton, self.uid, "1234")
        a = Postes(self.dir, self.h).acces(self.jeton, s)
        self.assertTrue(a.verrouille)

    def test_fermeture_et_suppression(self):
        s = self.p.ouvrir_session(self.jeton, self.uid, "1234")
        self.p.fermer_session(s)
        self.assertTrue(self.p.acces(self.jeton, s).verrouille)
        s = self.p.ouvrir_session(self.jeton, self.uid, "1234")
        self.p.supprimer_utilisateur(self.uid)
        self.assertTrue(self.p.acces(self.jeton, s).verrouille)


if __name__ == "__main__":
    unittest.main()
