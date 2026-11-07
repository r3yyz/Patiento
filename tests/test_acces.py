import json
import time
import unittest

from tests.aide import JSON, ServeurTest, evenement


def appeler(s, salle, nom="Martin"):
    s.app.store.appeler(salle, "Mme", nom, "")
    s.app.store.avancer()


class TestRoutesFermees(unittest.TestCase):
    def test_sans_cookie_tout_est_refuse(self):
        with ServeurTest(locaux=False) as s:
            for chemin in ("/api/etat", "/evenements", "/diapos/x", "/raccourci/1.url", "/api/voix/x",
                           "/api/moi", "/api/postes", "/api/journal", "/api/inconnue"):
                self.assertEqual(s.requete("GET", chemin)[0], 401, chemin)
            for chemin in ("/appel", "/contenus", "/ecran", "/"):
                statut, entetes, _ = s.requete("GET", chemin)
                self.assertEqual((statut, entetes["Location"]), (302, "/autoriser"), chemin)
            for chemin in ("/api/appel", "/api/messages", "/api/reglages", "/api/postes"):
                self.assertEqual(s.requete("POST", chemin, "{}", JSON)[0], 401, chemin)

    def test_ressources_publiques(self):
        with ServeurTest(locaux=False) as s:
            self.assertEqual(s.requete("GET", "/static/commun.js")[0], 200)
            self.assertEqual(s.requete("GET", "/autoriser")[0], 200)
            self.assertNotEqual(s.requete("GET", "/certificat.crt")[0], 302)
            self.assertNotIn(s.requete("GET", "/certificat.crt")[0], (401, 403))

    def test_local_sans_cookie_est_l_ecran(self):
        with ServeurTest() as s:
            appeler(s, "1")
            appeler(s, "2", "Durand")
            etat = json.loads(s.requete("GET", "/api/etat")[2])
            self.assertEqual(etat["actuel"]["salle"], "1")
            self.assertFalse(etat["attente"])
            self.assertFalse(etat["recents"])        # afficher_recents=False
            self.assertNotIn("praticien", etat["actuel"])   # afficher_pole_praticien=False
            self.assertNotIn("pole", etat["actuel"])
            self.assertEqual(s.requete("GET", "/ecran")[0], 200)
            self.assertEqual(s.requete("GET", "/contenus")[0], 302)
            self.assertEqual(s.requete("POST", "/api/messages", '{"texte":"x"}', JSON)[0], 403)

    def test_local_reglages_pole_et_recents_actives(self):
        with ServeurTest() as s:
            s.app.store.config.update(afficher_pole_praticien=True, afficher_recents=True)
            s.app.store.config["salles"][0].update(pole="Médecine", praticien="Dr Test")
            appeler(s, "1")
            s.app.store.avancer(time.monotonic() + 30)
            etat = json.loads(s.requete("GET", "/api/etat")[2])
            self.assertEqual(len(etat["recents"]), 1)
            self.assertEqual(etat["recents"][0]["pole"], "Médecine")

    def test_local_hote_etranger_refuse(self):
        with ServeurTest() as s:
            self.assertEqual(s.requete("GET", "/api/etat", None, {"Host": "evil.example"})[0], 403)
            self.assertEqual(s.requete("GET", "/ecran", None, {"Host": "evil.example"})[0], 403)

    def test_cookie_passe_avant_le_role_local(self):
        with ServeurTest() as s:
            h = s.autoriser("admin")
            moi = json.loads(s.requete("GET", "/api/moi", None, h)[2])
            self.assertEqual(moi["role"], "admin")
            self.assertEqual(s.requete("GET", "/contenus", None, h)[0], 200)


class TestPerimetre(unittest.TestCase):
    def test_praticien_ne_voit_que_sa_salle(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("praticien", ["1"])
            appeler(s, "1")
            appeler(s, "2", "Durand")
            appeler(s, "2", "Bernard")
            for etat in (json.loads(s.requete("GET", "/api/etat", None, h)[2]),):
                texte = json.dumps(etat)
                self.assertNotIn("Durand", texte)
                self.assertNotIn("Bernard", texte)
                self.assertIn("Martin", texte)
                self.assertNotIn("vocal", etat["actuel"])
            conn, r = s.flux(h)
            try:
                self.assertEqual(r.status, 200)
                texte = json.dumps(evenement(r))
                self.assertIn("Martin", texte)
                self.assertNotIn("Durand", texte)
                self.assertNotIn("Bernard", texte)
            finally:
                conn.close()

    def test_ecritures_sur_une_autre_salle_refusees(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("praticien", ["1"])
            appeler(s, "2", "Durand")
            ident = s.app.store.actuel["id"]
            self.assertEqual(s.requete("POST", "/api/appel", json.dumps(
                {"salle": "2", "civilite": "Mme", "nom": "Durand"}), h)[0], 403)
            for chemin in ("/api/rappel", "/api/annulation"):
                self.assertEqual(s.requete("POST", chemin, json.dumps({"id": ident}), h)[0], 403, chemin)
            self.assertEqual(s.requete("POST", "/api/appel", json.dumps(
                {"salle": "1", "civilite": "Mme", "nom": "Martin"}), h)[0], 201)

    def test_roles(self):
        with ServeurTest(locaux=False) as s:
            sec, adm = s.autoriser("secretariat", ["1"]), s.autoriser("admin")
            msg = json.dumps({"texte": "Bonjour"})
            self.assertEqual(s.requete("POST", "/api/messages", msg, sec)[0], 200)
            self.assertEqual(s.requete("POST", "/api/diaporama/suppression", "{}", sec)[0], 200)
            for chemin in ("/api/salles", "/api/reglages", "/api/postes", "/api/utilisateurs"):
                self.assertEqual(s.requete("POST", chemin, "{}", sec)[0], 403, chemin)
            self.assertEqual(s.requete("GET", "/api/journal", None, sec)[0], 403)
            self.assertEqual(s.requete("GET", "/api/journal", None, adm)[0], 200)
            self.assertEqual(s.requete("POST", "/api/reglages", '{"duree_appel": 30}', adm)[0], 200)
            self.assertEqual(s.requete("GET", "/contenus", None, sec)[0], 200)
            prat = s.autoriser("praticien", ["1"])
            self.assertEqual(s.requete("POST", "/api/messages", msg, prat)[0], 403)
            self.assertEqual(s.requete("GET", "/contenus", None, prat)[0], 302)

    def test_vue_ecran_du_flux(self):
        with ServeurTest(locaux=False) as s:
            prat, adm = s.autoriser("praticien", ["1"]), s.autoriser("admin")
            self.assertEqual(s.flux(prat, "/evenements?vue=ecran")[1].status, 403)
            appeler(s, "1")
            appeler(s, "2", "Durand")
            conn, r = s.flux(adm, "/evenements?vue=ecran")
            try:
                etat = evenement(r)
                self.assertEqual(etat["actuel"]["vocal"], "Madame Martin est attendue en salle 1.")
                self.assertFalse(etat["attente"])
            finally:
                conn.close()
            etat = json.loads(s.requete("GET", "/api/etat", None, adm)[2])
            self.assertNotIn("vocal", etat["actuel"])
            self.assertEqual(len(etat["attente"]), 1)

    def test_vue_ecran_refusee_admin_verrouille_ou_limite(self):
        with ServeurTest(locaux=False) as s:
            appeler(s, "1")
            limite = s.autoriser("admin", ["2"])
            partage = s.autoriser("admin", None, partage=True)
            for h in (limite, partage):  # admin limité à une salle, admin partagé verrouillé
                conn, r = s.flux(h, "/evenements?vue=ecran")
                conn.close()
                self.assertEqual(r.status, 403)
            uid = s.app.postes.creer_utilisateur("Dr Test", None, "1234")
            ouvert = s.ouvrir_session(partage, uid, "1234")
            conn, r = s.flux(ouvert, "/evenements?vue=ecran")
            try:
                self.assertEqual(r.status, 200)
                self.assertIn("Martin", evenement(r)["actuel"]["vocal"])
                s.requete("POST", "/api/session/fin", "{}", ouvert)  # verrou en cours de flux
                appeler(s, "2", "Durand")
                self.assertIsNone(evenement(r))
            finally:
                conn.close()

    def test_vocal_selon_annonce(self):
        with ServeurTest() as s:
            appeler(s, "3")
            attendu = {"complete": "Madame Martin est attendue en salle 3.",
                       "salle": "Patient attendu en salle 3.", "aucune": ""}
            for choix, texte in attendu.items():
                s.app.store.definir_reglages({"annonce_vocale": choix})
                etat = json.loads(s.requete("GET", "/api/etat")[2])
                self.assertEqual(etat["actuel"]["vocal"], texte, choix)


class TestSessionsEtRevocation(unittest.TestCase):
    def test_poste_partage_se_verrouille_sur_le_flux(self):
        with ServeurTest(locaux=False) as s:
            decalage = [0]
            s.app.postes.horloge = lambda: time.time() + decalage[0]
            s.app.store.config["verrouillage_minutes"] = 1
            s.app.postes.creer_utilisateur("Dr A", None, "1234")
            h = s.ouvrir_session(s.autoriser("praticien", None, partage=True), "Dr A", "1234")
            appeler(s, "1")
            conn, r = s.flux(h)
            try:
                self.assertEqual(evenement(r)["actuel"]["salle"], "1")
                decalage[0] = 61
                debut = time.time()
                etat = evenement(r)
                self.assertLess(time.time() - debut, 8)
                self.assertIsNone(etat["actuel"])
                self.assertFalse(etat["attente"])
            finally:
                conn.close()
            moi = json.loads(s.requete("GET", "/api/moi", None, h)[2])
            self.assertTrue(moi["verrouille"])
            self.assertEqual(s.requete("POST", "/api/appel", json.dumps(
                {"salle": "1", "civilite": "M.", "nom": "Petit"}), h)[0], 403)

    def test_mauvais_code_de_session(self):
        with ServeurTest(locaux=False) as s:
            s.app.postes.creer_utilisateur("Dr A", None, "1234")
            h = s.autoriser("praticien", None, partage=True)
            statut = s.requete("POST", "/api/session", json.dumps({"utilisateur": "Dr A", "code": "0000"}), h)[0]
            self.assertEqual(statut, 400)
            self.assertEqual(s.requete("POST", "/api/session/fin", "{}", h)[0], 200)

    def test_poste_revoque(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("praticien", ["1"])
            conn, r = s.flux(h)
            try:
                self.assertIsNotNone(evenement(r))
                s.app.postes.revoquer(s.app.postes.lister()[0]["id"])
                self.assertIsNone(evenement(r))
            finally:
                conn.close()
            self.assertEqual(s.requete("GET", "/api/etat", None, h)[0], 401)

    def test_salle_supprimee(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("praticien", ["1", "2"])
            appeler(s, "2", "Durand")
            s.app.store.definir_salles([{"salle": "1"}, {"salle": "3"}])
            moi = json.loads(s.requete("GET", "/api/moi", None, h)[2])
            self.assertEqual(moi["salles"], ["1"])
            s.app.store.avancer(time.monotonic() + 1000)   # l'appel se termine sans exception
            etat = json.loads(s.requete("GET", "/api/etat", None, h)[2])
            self.assertNotIn("Durand", json.dumps(etat))


if __name__ == "__main__":
    unittest.main()
