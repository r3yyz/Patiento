import json
import time
import unittest

from patiento import VERSION
from tests.aide import ServeurTest, evenement


def moi(s, h):
    return json.loads(s.requete("GET", "/api/moi", None, h)[2])


class TestEtatPourLesPages(unittest.TestCase):
    def test_version_application_suite_et_verrouille_dans_l_etat(self):
        with ServeurTest() as s:  # local sans cookie : vue de l'écran
            s.app.store.appeler("1", "M.", "Petit", "")
            s.app.store.avancer()
            etat = json.loads(s.requete("GET", "/api/etat")[2])
            self.assertTrue(etat["version_application"].startswith(VERSION))
            self.assertIs(etat["verrouille"], False)
            self.assertEqual(etat["actuel"]["suite"], " est attendu en salle 1")

    def test_verrouille_sur_poste_partage(self):
        with ServeurTest(locaux=False) as s:
            decalage = [0]
            s.app.postes.horloge = lambda: time.time() + decalage[0]
            s.app.store.config["verrouillage_minutes"] = 1
            s.app.postes.creer_utilisateur("Dr A", None, "1234")
            h = s.ouvrir_session(s.autoriser("praticien", None, partage=True), "Dr A", "1234")
            conn, r = s.flux(h)
            try:
                self.assertFalse(evenement(r)["verrouille"])
                decalage[0] = 61
                self.assertTrue(evenement(r)["verrouille"])
            finally:
                conn.close()


class TestMoiPartage(unittest.TestCase):
    def test_poste_partage_verrouille_ne_donne_que_noms_et_id(self):
        with ServeurTest(locaux=False) as s:
            decalage = [0]
            s.app.postes.horloge = lambda: time.time() + decalage[0]
            s.app.store.config["verrouillage_minutes"] = 1
            s.app.postes.creer_utilisateur("Dr A", None, "1234")
            h = s.ouvrir_session(s.autoriser("praticien", None, partage=True), "Dr A", "1234")
            self.assertTrue(moi(s, h)["partage"])
            decalage[0] = 61
            m = moi(s, h)
            self.assertTrue(m["verrouille"])
            self.assertEqual([u["nom"] for u in m["utilisateurs"]], ["Dr A"])
            for u in m["utilisateurs"]:
                self.assertEqual(set(u), {"id", "nom"})
            brut = json.dumps(m)
            for mot in ("empreinte", "sel", "hash", "code"):
                self.assertNotIn(mot, brut.replace("code_", ""))

    def test_poste_non_partage_sans_liste_d_utilisateurs(self):
        with ServeurTest(locaux=False) as s:
            s.app.postes.creer_utilisateur("Dr A", None, "1234")
            m = moi(s, s.autoriser("praticien"))
            self.assertFalse(m["partage"])
            self.assertEqual(m["utilisateurs"], [])


if __name__ == "__main__":
    unittest.main()
