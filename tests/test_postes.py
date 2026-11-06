import json
import tempfile
import unittest
from pathlib import Path

from patiento.postes import Postes, creer_code_admin


class Horloge:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


class TestPostes(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.addCleanup(self._d.cleanup)
        self.dir = Path(self._d.name)
        self.h = Horloge()
        self.p = Postes(self.dir, self.h)

    def poste(self, role="praticien", salles=("3",)):
        return self.p.consommer_code(self.p.creer_code("PC 3", role, salles))

    def test_usage_unique(self):
        code = self.p.creer_code("PC", "praticien", ["1"])
        self.p.consommer_code(code)
        with self.assertRaises(ValueError):
            self.p.consommer_code(code)

    def test_expiration(self):
        code = self.p.creer_code("PC", "praticien", ["1"])
        self.h.t += 15 * 60 + 1
        with self.assertRaises(ValueError):
            self.p.consommer_code(code)

    def test_cinq_essais_faux_annulent(self):
        code = self.p.creer_code("PC", "praticien", ["1"])
        for _ in range(5):
            with self.assertRaises(ValueError):
                self.p.consommer_code("AAAAAAAA")
        with self.assertRaises(ValueError):
            self.p.consommer_code(code)

    def test_fichier_sans_secret_et_en_600(self):
        code = self.p.creer_code("PC", "praticien", ["1"])
        jeton = self.p.consommer_code(code)
        f = self.dir / "postes.json"
        self.assertEqual(f.stat().st_mode & 0o777, 0o600)
        texte = f.read_text()
        self.assertNotIn(jeton, texte)
        self.assertNotIn(code, texte)

    def test_acces_et_revocation(self):
        jeton = self.poste()
        a = self.p.acces(jeton)
        self.assertEqual((a.role, a.salles), ("praticien", frozenset({"3"})))
        self.assertIsNone(self.p.acces("inconnu"))
        self.p.revoquer(a.poste_id)
        self.assertIsNone(self.p.acces(jeton))

    def test_dernier_admin(self):
        a = self.p.acces(self.poste("admin", None))
        with self.assertRaises(ValueError):
            self.p.revoquer(a.poste_id)

    def test_fichier_corrompu(self):
        (self.dir / "postes.json").write_text("{pas du json")
        p = Postes(self.dir, self.h)
        self.assertIsNone(p.acces("x"))
        with self.assertRaises(ValueError):
            p.consommer_code(p.creer_code("PC", "praticien", None))
        self.assertEqual((self.dir / "postes.json").read_text(), "{pas du json")

    def test_code_admin(self):
        code = creer_code_admin(self.dir, self.h)
        dossier = self.dir / "codes-admin"
        self.assertEqual(len(list(dossier.iterdir())), 1)
        self.assertNotIn(code, "".join(f.name + f.read_text() for f in dossier.iterdir()))
        a = self.p.acces(self.p.consommer_code(code))
        self.assertEqual((a.role, a.salles), ("admin", None))
        self.assertEqual(list(dossier.iterdir()), [])
        with self.assertRaises(ValueError):
            self.p.consommer_code(code)


if __name__ == "__main__":
    unittest.main()
