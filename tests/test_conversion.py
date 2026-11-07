import json
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from patiento.conversion import commande_isolee, controler_fichier, convertir_diaporama
from tests.aide import ServeurTest

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def pdf(pages):
    """PDF minimal à `pages` pages blanches (poppler tolère l'absence de table xref)."""
    objets = ["<< /Type /Catalog /Pages 2 0 R >>",
              "<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(f"{3 + i} 0 R" for i in range(pages)), pages)]
    objets += ["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 112] >>"] * pages
    corps = "".join(f"{i + 1} 0 obj\n{o}\nendobj\n" for i, o in enumerate(objets))
    return f"%PDF-1.4\n{corps}trailer\n<< /Root 1 0 R /Size {len(objets) + 1} >>\n%%EOF\n".encode()


class TestControle(unittest.TestCase):
    def ecrire(self, contenu, nom):
        dossier = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, dossier, True)
        chemin = dossier / nom
        chemin.write_bytes(contenu)
        return chemin

    def test_refus(self):
        for contenu, ext in ((b"du texte", ".pdf"), (b"pas un png", ".png"), (b"pas un jpg", ".jpg")):
            with self.assertRaises(ValueError):
                controler_fichier(self.ecrire(contenu, "f" + ext), ext)

    def test_acceptes(self):
        controler_fichier(self.ecrire(pdf(1), "f.pdf"), ".pdf")
        controler_fichier(self.ecrire(PNG, "f.png"), ".png")
        controler_fichier(self.ecrire(b"\xff\xd8\xff\xe0" + b"0" * 9, "f.jpg"), ".jpg")


class TestIsolation(unittest.TestCase):
    def test_commande_isolee(self):
        travail = Path("/tmp/travail-x")
        with mock.patch("shutil.which", return_value="/usr/bin/bwrap"):
            c = commande_isolee(["pdftoppm", "a.pdf"], travail)
        self.assertEqual(c[:2], ["/usr/bin/bwrap", "--ambient-caps=-all"])  # setpriv simulé par le même chemin
        self.assertIn("--unshare-net", c)
        self.assertEqual(c.count("--bind"), 1)
        i = c.index("--bind")
        self.assertEqual(c[i + 1:i + 3], [str(travail)] * 2)
        self.assertEqual(c[-2:], ["pdftoppm", "a.pdf"])

    def test_sans_bwrap(self):
        with mock.patch("shutil.which", return_value=None):
            with self.assertLogs("patiento", "WARNING"):
                self.assertEqual(commande_isolee(["pdftoppm"], Path("/tmp/x")), ["pdftoppm"])
            with self.assertRaisesRegex(RuntimeError, "bubblewrap"):
                commande_isolee(["pdftoppm"], Path("/tmp/x"), exiger=True)


class TestDepot(unittest.TestCase):
    def deposer(self, s, h, nom, corps):
        return s.requete("POST", "/api/diaporama", corps,
                         {**h, "X-Nom-Fichier": nom, "Content-Type": "application/octet-stream"})

    def attendre(self, s):
        for _ in range(100):
            if s.app.store.conversion["etat"] != "en_cours":
                return
            time.sleep(0.1)

    def test_presentations_refusees(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("secretariat")
            for nom in ("a.pptx", "a.odp"):
                statut, _, corps = self.deposer(s, h, nom, b"x")
                self.assertEqual(statut, 400)
                self.assertIn("PDF", json.loads(corps)["erreur"])

    def test_faux_png_refuse(self):
        with ServeurTest(locaux=False) as s:
            self.assertEqual(self.deposer(s, s.autoriser("secretariat"), "a.png", b"texte")[0], 400)
            self.assertEqual(s.app.store.conversion["etat"], "erreur")

    def test_droits(self):
        with ServeurTest(locaux=False) as s:
            self.assertEqual(self.deposer(s, s.autoriser("praticien"), "a.png", PNG)[0], 403)
            self.assertEqual(self.deposer(s, s.autoriser("secretariat"), "a.png", PNG)[0], 202)
            self.attendre(s)


class TestMessageSansChemin(unittest.TestCase):
    def test_echec_pdftoppm_sans_commande_ni_chemin(self):
        racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, racine, True)
        travail = racine / "t"
        travail.mkdir()
        source = travail / "source.pdf"
        source.write_bytes(pdf(1))
        messages = []
        erreur = subprocess.CalledProcessError(1, ["pdftoppm", str(source)], stderr=b"bwrap: Can't mount /secret")
        with mock.patch("subprocess.run", side_effect=erreur), mock.patch("shutil.which", return_value=None):
            convertir_diaporama(racine / "d", source, "a.pdf", lambda e, m: messages.append(m), None)
        self.assertIn("isolation", messages[-1])
        self.assertNotIn(str(racine), messages[-1])
        self.assertNotIn("pdftoppm", messages[-1])


class TestPlafondPages(unittest.TestCase):
    def test_101_pages_refuse_sans_pdftoppm(self):
        racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, racine, True)
        travail = racine / "t"
        travail.mkdir()
        source = travail / "source.pdf"
        source.write_bytes(pdf(1))

        def faux_pdftoppm(commande, **kw):
            self.assertIn("101", commande)  # -l 101 pour détecter le dépassement
            for i in range(1, 102):
                (travail / "sortie" / f"diapo-{i:03d}.png").write_bytes(PNG)
        etats = []
        with mock.patch("subprocess.run", faux_pdftoppm), mock.patch("shutil.which", return_value=None):
            convertir_diaporama(racine / "d", source, "a.pdf", lambda e, m: etats.append((e, m)), None)
        self.assertEqual(etats[-1][0], "erreur")
        self.assertIn("100 pages", etats[-1][1])


class TestEtatJamaisBloque(unittest.TestCase):
    def test_exception_inattendue(self):
        racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, racine, True)
        travail = racine / "t"
        travail.mkdir()
        source = travail / "source.pdf"
        source.write_bytes(pdf(1))
        etats = []
        for erreur in (KeyError("x"), subprocess.SubprocessError("y")):
            with mock.patch("subprocess.run", side_effect=erreur), mock.patch("shutil.which", return_value=None):
                travail.mkdir(exist_ok=True)
                source.write_bytes(pdf(1))
                convertir_diaporama(racine / "d", source, "a.pdf", lambda e, m: etats.append(e), None)
            self.assertEqual(etats[-1], "erreur")

    def test_limites_dans_la_commande(self):
        racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, racine, True)
        travail = racine / "t"
        travail.mkdir()
        source = travail / "source.pdf"
        source.write_bytes(pdf(1))
        vues = []
        with mock.patch("subprocess.run", side_effect=lambda c, **kw: vues.append((c, kw))), \
                mock.patch("shutil.which", return_value=None):
            convertir_diaporama(racine / "d", source, "a.pdf", lambda e, m: None, None)
        commande, kw = vues[0]
        self.assertEqual(commande[:2], ["sh", "-c"])
        self.assertIn("ulimit -f 20480", commande[2])
        self.assertIn("ulimit -t 300", commande[2])
        self.assertNotIn("preexec_fn", kw)

    def test_oserror_au_depot_puis_nouveau_depot(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("secretariat")
            entetes = {**h, "X-Nom-Fichier": "a.png", "Content-Type": "application/octet-stream"}
            with mock.patch("patiento.http.controler_fichier", side_effect=OSError("disque")):
                self.assertEqual(s.requete("POST", "/api/diaporama", PNG, entetes)[0], 400)
            self.assertEqual(s.app.store.conversion["etat"], "erreur")
            self.assertEqual(list(Path(s._dossier.name).glob("conversion-*")), [])
            self.assertEqual(s.requete("POST", "/api/diaporama", PNG, entetes)[0], 202)
            for _ in range(100):
                if s.app.store.conversion["etat"] != "en_cours":
                    break
                time.sleep(0.1)

    def test_disque_plein_avant_reception_ne_bloque_pas(self):
        with ServeurTest(locaux=False) as s:
            h = s.autoriser("secretariat")
            entetes = {**h, "X-Nom-Fichier": "a.png", "Content-Type": "application/octet-stream"}
            with mock.patch("tempfile.mkdtemp", side_effect=OSError("disque plein")):
                self.assertEqual(s.requete("POST", "/api/diaporama", PNG, entetes)[0], 500)
            self.assertEqual(s.app.store.conversion["etat"], "erreur")
            self.assertEqual(s.requete("POST", "/api/diaporama", PNG, entetes)[0], 202)
            for _ in range(100):
                if s.app.store.conversion["etat"] != "en_cours":
                    break
                time.sleep(0.1)


@unittest.skipUnless(shutil.which("pdftoppm"), "pdftoppm absent")
class TestPdftoppm(unittest.TestCase):
    def convertir(self, contenu):
        racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, racine, True)
        travail = racine / "t"
        travail.mkdir()
        source = travail / "source.pdf"
        source.write_bytes(contenu)
        etats = []
        convertir_diaporama(racine / "diapos", source, "a.pdf", lambda e, m: etats.append((e, m)),
                            lambda v, f, n: etats.append(("ok", f)))
        return etats

    def test_pdf_converti(self):
        etat, fichiers = self.convertir(pdf(2))[-1]
        self.assertEqual((etat, len(fichiers)), ("ok", 2))

    def test_101_pages_refuse(self):
        etat, message = self.convertir(pdf(101))[-1]
        self.assertEqual(etat, "erreur")
        self.assertIn("100", message)


if __name__ == "__main__":
    unittest.main()
