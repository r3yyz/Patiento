import json
import unittest

from tests.aide import JSON, ServeurTest

APPEL = json.dumps({"salle": "1", "civilite": "Mme", "nom": "Martin"})


class TestCsrf(unittest.TestCase):
    def test_controles_d_ecriture(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            sans_jeton = {k: v for k, v in h.items() if k != "X-Patiento-Jeton"}
            self.assertEqual(s.requete("POST", "/api/appel", APPEL, {**h, "Content-Type": "text/plain"})[0], 415)
            self.assertEqual(s.requete("POST", "/api/appel", APPEL, {**h, "Origin": "http://evil.example"})[0], 403)
            self.assertEqual(s.requete("POST", "/api/appel", APPEL, sans_jeton)[0], 403)
            self.assertEqual(s.requete("POST", "/api/appel", APPEL, {**h, "X-Patiento-Jeton": "faux"})[0], 403)
            origine = {**h, "Origin": f"http://127.0.0.1:{s.port}"}
            self.assertEqual(s.requete("POST", "/api/appel", APPEL, origine)[0], 201)

    def test_diaporama_memes_controles(self):
        with ServeurTest(locaux=False) as s:
            h = {**s.autoriser("admin"), "X-Nom-Fichier": "a.png", "Content-Type": "application/octet-stream"}
            sans_jeton = {k: v for k, v in h.items() if k != "X-Patiento-Jeton"}
            self.assertEqual(s.requete("POST", "/api/diaporama", b"x", sans_jeton)[0], 403)
            self.assertEqual(s.requete("POST", "/api/diaporama", b"x", {**h, "Origin": "http://evil.example"})[0], 403)
            self.assertEqual(s.requete("POST", "/api/diaporama", b"x", {**h, "Content-Type": "text/plain"})[0], 415)

    def test_hote_du_raccourci(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("praticien", ["1"])
            self.assertEqual(s.requete("GET", "/raccourci/1.url", None, {**h, "Host": "evil.example"})[0], 400)
            statut, _, corps = s.requete("GET", "/raccourci/1.url", None, h)
            self.assertEqual(statut, 200)
            self.assertIn(f"http://127.0.0.1:{s.port}/appel?salle=1", corps.decode())

    def test_cookie(self):
        with ServeurTest(locaux=False) as s:
            code = s.app.postes.creer_code("Poste", "praticien", ["1"])
            _, entetes, _ = s.requete("POST", "/api/autoriser", json.dumps({"code": code}), JSON)
            cookie = entetes["Set-Cookie"]
            self.assertTrue(cookie.startswith("patiento_poste="))
            for attribut in ("HttpOnly", "SameSite=Strict", "Max-Age=63072000"):
                self.assertIn(attribut, cookie)
            self.assertNotIn("Secure", cookie)   # HTTP seul dans ce test

    def test_autoriser_controles(self):
        with ServeurTest(locaux=False) as s:
            code = json.dumps({"code": "AAAAAAAA"})
            self.assertEqual(s.requete("POST", "/api/autoriser", code, {"Content-Type": "text/plain"})[0], 415)
            self.assertEqual(s.requete("POST", "/api/autoriser", code, {**JSON, "Origin": "http://evil.example"})[0], 403)
            self.assertEqual(s.requete("POST", "/api/autoriser", code, JSON)[0], 400)


if __name__ == "__main__":
    unittest.main()
