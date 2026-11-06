import contextlib
import io
import json
import logging
import socket
import time
import unittest
from pathlib import Path

from patiento.http import RedirectionHttps, adresse_locale
from tests.aide import JSON, ServeurTest, evenement

APPEL = json.dumps({"salle": "1", "civilite": "Mme", "nom": "Martin"})


class TestDelaisEtLimites(unittest.TestCase):
    def test_connexion_muette_fermee_et_flux_conserve(self):
        with ServeurTest(delai=1) as s:
            muette = socket.create_connection(("127.0.0.1", s.port), timeout=5)
            debut = time.monotonic()
            self.assertEqual(muette.recv(10), b"")  # fermée par le serveur
            self.assertLess(time.monotonic() - debut, 4)
            muette.close()
            conn, r = s.flux()
            self.assertIsNotNone(evenement(r))
            time.sleep(2.5)  # plus long que le délai : le flux reste ouvert
            self.assertEqual(s.requete("POST", "/api/appel", APPEL, s.autoriser("admin"))[0], 201)
            self.assertIsNotNone(evenement(r))
            conn.close()

    def test_content_length_negatif(self):
        with ServeurTest(locaux=False) as s:
            h = {**s.autoriser("admin"), "Content-Length": "-1"}
            conn = socket.create_connection(("127.0.0.1", s.port), timeout=5)
            lignes = "".join(f"{k}: {v}\r\n" for k, v in h.items())
            conn.sendall(f"POST /api/rappel HTTP/1.1\r\nHost: 127.0.0.1\r\n{lignes}\r\n".encode())
            self.assertTrue(conn.recv(100).startswith(b"HTTP/1.0 400"))
            conn.close()

    def test_61e_ecriture_refusee(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            corps = json.dumps({"id": "inconnu"})
            codes = [s.requete("POST", "/api/rappel", corps, h)[0] for _ in range(61)]
            self.assertEqual(set(codes[:60]), {404})
            self.assertEqual(codes[60], 429)

    def test_essais_par_adresse(self):
        with ServeurTest(locaux=False) as s:
            codes = [s.requete("POST", "/api/autoriser", json.dumps({"code": "faux"}), JSON)[0] for _ in range(11)]
            self.assertNotIn(429, codes[:10])
            self.assertEqual(codes[10], 429)
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            codes = [s.requete("POST", "/api/session", json.dumps({"utilisateur": "x", "code": "1"}), h)[0]
                     for _ in range(6)]
            self.assertNotIn(429, codes[:5])
            self.assertEqual(codes[5], 429)

    def test_connexions_distantes_limitees_pas_les_locales(self):
        import patiento.http as http
        ancien = http.MAX_CONNEXIONS
        http.MAX_CONNEXIONS = 2
        try:
            with ServeurTest(locaux=False) as s:
                muettes = [socket.create_connection(("127.0.0.1", s.port)) for _ in range(2)]
                time.sleep(0.3)
                extra = socket.create_connection(("127.0.0.1", s.port), timeout=3)
                self.assertEqual(extra.recv(10), b"")  # refusée
                [m.close() for m in muettes + [extra]]
            with ServeurTest(locaux=True) as s:
                muettes = [socket.create_connection(("127.0.0.1", s.port)) for _ in range(3)]
                time.sleep(0.3)
                self.assertEqual(s.requete("GET", "/api/etat")[0], 200)
                [m.close() for m in muettes]
        finally:
            http.MAX_CONNEXIONS = ancien


class TestEntetes(unittest.TestCase):
    def test_entetes_de_securite(self):
        with ServeurTest() as s:
            statut, e, _ = s.requete("GET", "/ecran")
            self.assertEqual(statut, 200)
            self.assertIn("default-src 'self'", e["Content-Security-Policy"])
            self.assertIn("frame-ancestors 'none'", e["Content-Security-Policy"])
            self.assertEqual(e["Referrer-Policy"], "no-referrer")
            self.assertEqual(e["Server"], "Patiento")
            self.assertEqual(s.requete("GET", "/api/etat")[1]["Cache-Control"], "no-store")
            conn, r = s.flux()
            self.assertEqual(r.getheader("Cache-Control"), "no-store")
            conn.close()

    def test_hote_avec_port_non_numerique(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("praticien")
            self.assertEqual(s.requete("GET", "/raccourci/1.url", None, {**h, "Host": "127.0.0.1:80"})[0], 200)
            self.assertEqual(s.requete("GET", "/raccourci/1.url", None, {**h, "Host": "127.0.0.1:80@evil"})[0], 400)

    def test_adresse_locale_ipv4_mappee(self):
        self.assertTrue(adresse_locale("::ffff:127.0.0.1", ("127.0.0.1", "::1")))
        self.assertFalse(adresse_locale("::ffff:192.168.1.5", ("127.0.0.1", "::1")))


class TestFluxRefuse(unittest.TestCase):
    def test_refus_apres_les_en_tetes(self):
        with ServeurTest() as s:
            conn, r = s.flux()
            self.assertIsNotNone(evenement(r))
            s.app.adresses_locales = ()  # l'hôte local n'est plus reconnu : _acces() lève Refus
            s.app.store.ajouter_message("x", "")
            self.assertIsNone(evenement(r))  # flux terminé proprement
            conn.close()


class TestRedirection(unittest.TestCase):
    def test_distant_en_clair(self):
        with ServeurTest(locaux=False, handler=RedirectionHttps) as s:
            statut, e, _ = s.requete("GET", "/autoriser")
            self.assertEqual(statut, 302)
            self.assertTrue(e["Location"].startswith("/certificat?suite="))
            self.assertEqual(s.requete("POST", "/api/autoriser", "{}", JSON)[0], 403)

    def test_local_en_http(self):
        with ServeurTest(handler=RedirectionHttps) as s:
            self.assertEqual(s.requete("GET", "/ecran")[0], 200)

    def test_id_inconnu(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            for chemin in ("/api/rappel", "/api/annulation"):
                self.assertEqual(s.requete("POST", chemin, json.dumps({"id": "nope"}), h)[0], 404)


class TestNomSurErreurs(unittest.TestCase):
    def test_aucun_nom_dans_journal_fichiers_ni_erreurs(self):
        marqueur = "Zzztestnom"
        trace = io.StringIO()
        gestionnaire = logging.StreamHandler(trace)
        logging.getLogger().addHandler(gestionnaire)
        try:
            with contextlib.redirect_stderr(trace), ServeurTest(locaux=False) as s:
                h = s.autoriser("admin")
                corps = lambda salle: json.dumps({"salle": salle, "civilite": "Mme", "nom": marqueur})
                s.requete("POST", "/api/appel", corps("99"), h)  # salle inconnue
                for i in range(25):  # file pleine
                    s.requete("POST", "/api/appel", json.dumps(
                        {"salle": "1", "civilite": "Mme", "nom": marqueur + "x" * (i + 1)}), h)
                s.requete("POST", "/api/appel", '{"nom": "' + marqueur, h)  # JSON cassé
                verrou = s.autoriser("praticien", partage=True)  # session verrouillée
                s.requete("POST", "/api/appel", corps("1"), verrou)
                dossier = Path(s._dossier.name)
                for f in dossier.rglob("*"):
                    if f.is_file():
                        self.assertNotIn(marqueur.encode(), f.read_bytes(), f.name)
        finally:
            logging.getLogger().removeHandler(gestionnaire)
        self.assertNotIn(marqueur, trace.getvalue())


if __name__ == "__main__":
    unittest.main()
