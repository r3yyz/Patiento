import json
import unittest

from tests.aide import ServeurTest

JSON = {"Content-Type": "application/json"}


class TestDemarrage(unittest.TestCase):
    def test_etat_et_ecran(self):
        with ServeurTest() as s:
            statut, _, corps = s.requete("GET", "/api/etat")
            self.assertEqual(statut, 200)
            self.assertIn("salles", json.loads(corps))
            self.assertEqual(s.requete("GET", "/ecran")[0], 200)

    def test_appel_rappel_annulation(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("praticien", ["3"])
            corps = json.dumps({"salle": "3", "civilite": "Mme", "nom": "Martin"})
            statut, _, rep = s.requete("POST", "/api/appel", corps, h)
            self.assertEqual(statut, 201)
            identifiant = json.dumps({"id": json.loads(rep)["id"]})
            self.assertEqual(s.requete("POST", "/api/rappel", identifiant, h)[0], 200)
            self.assertEqual(s.requete("POST", "/api/annulation", identifiant, h)[0], 200)


if __name__ == "__main__":
    unittest.main()
