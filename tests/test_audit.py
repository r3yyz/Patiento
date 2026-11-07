"""Tests 2, 3, 4, 6, 8 à 13 de l'annexe de l'audit (1, 5 et 7 relèvent de la tâche 7)."""
import json
import os
import stat
import unittest

from tests.aide import JSON, ServeurTest

APPEL = json.dumps({"salle": "1", "civilite": "Mme", "nom": "Martin"})


class TestAudit(unittest.TestCase):
    def test_2_post_text_plain_sans_autorisation(self):
        with ServeurTest(locaux=False) as s:
            self.assertEqual(s.requete("POST", "/api/appel", APPEL, {"Content-Type": "text/plain"})[0], 401)

    def test_3_etat_sans_autorisation(self):
        with ServeurTest(locaux=False) as s:
            s.app.store.appeler("1", "Mme", "Martin", "")
            statut, _, corps = s.requete("GET", "/api/etat")
            self.assertEqual(statut, 401)
            self.assertNotIn(b"Martin", corps)

    def test_4_options_sans_cors(self):
        with ServeurTest(locaux=False) as s:
            _, entetes, _ = s.requete("OPTIONS", "/api/appel")
            self.assertFalse([k for k in entetes if k.lower().startswith("access-control")])

    def test_6_message_reserve_au_secretariat(self):
        msg = json.dumps({"texte": "x" * 200})
        with ServeurTest(locaux=False) as s:
            self.assertEqual(s.requete("POST", "/api/messages", msg, JSON)[0], 401)
            self.assertEqual(s.requete("POST", "/api/messages", msg, s.autoriser("secretariat", ["1"]))[0], 200)

    def test_8_et_9_reglages_invalides(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            for corps in ({"duree_appel": 40, "horaires": {"debut": "25:00", "fin": "21:00"}},
                          {"duree_appel": 40, "horaires": "8h-21h"}):
                self.assertEqual(s.requete("POST", "/api/reglages", json.dumps(corps), h)[0], 400)
            self.assertEqual(s.app.store.config["duree_appel"], 25)

    def test_11_traversees_de_chemin(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            for chemin in ("/static/../server.py", "/static/..%2fserver.py", "/diapos/../config.json"):
                self.assertEqual(s.requete("GET", chemin, None, h)[0], 404, chemin)

    def test_12_droits_de_config(self):
        with ServeurTest(locaux=False) as s:
            s.requete("POST", "/api/reglages", '{"duree_appel": 30}', s.autoriser("admin"))
            mode = stat.S_IMODE(os.stat(s.app.data_dir / "config.json").st_mode)
            self.assertEqual(mode, 0o640)

    def test_13_noms_internationaux(self):
        noms = ["Łukasz", "Şahin", "Dvořák", "Nguyễn", "Đặng", "Zażółć", "St. Jean", "محمد", "Иванов"]
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            for nom in noms:
                corps = json.dumps({"salle": "1", "civilite": "M.", "nom": nom}, ensure_ascii=False).encode()
                self.assertEqual(s.requete("POST", "/api/appel", corps, h)[0], 201, nom)

    def test_journal_sans_nom_de_patient(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("admin")
            s.requete("POST", "/api/appel", APPEL, h)
            s.requete("POST", "/api/appel", json.dumps({"id": "zzz"}), h)
            actions = [e["action"] for e in s.app.journal.lire()]
            self.assertIn("appel", actions)
            self.assertIn("autorisation", actions)
            self.assertNotIn("Martin", json.dumps(s.app.journal.lire()))
            self.assertNotIn("Martin", (s.app.data_dir / "journal.log").read_text())
            self.assertEqual(s.requete("GET", "/api/journal", None, h)[0], 200)


if __name__ == "__main__":
    unittest.main()


class TestJournalRotation(unittest.TestCase):
    def test_rotation_trente_jours_six_fichiers_mode_600(self):
        import tempfile
        from pathlib import Path
        from logging.handlers import TimedRotatingFileHandler
        from patiento.journal import Journal
        with tempfile.TemporaryDirectory() as d:
            j = Journal(d)
            try:
                g = j.logger.handlers[0]
                self.assertIsInstance(g, TimedRotatingFileHandler)
                self.assertEqual((g.interval, g.backupCount), (30 * 86400, 6))
                j.ecrire("Poste", "Dr Test", "appel", "1")
                g.doRollover()
                j.ecrire("Poste", "Dr Test", "rappel", "1")
                tournes = list(Path(d).glob("journal.log.*"))
                self.assertEqual(len(tournes), 1)
                for f in tournes + [Path(d) / "journal.log"]:
                    self.assertEqual(stat.S_IMODE(os.stat(f).st_mode), 0o600, f.name)
                self.assertEqual([e["action"] for e in j.lire()], ["rappel", "appel"])
            finally:
                j.fermer()
