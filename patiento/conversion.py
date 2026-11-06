"""Conversion d'un diaporama (PDF ou image) en diapositives PNG, dans un bac à sable."""

import logging
import os
import re
import resource
import shutil
import subprocess
import time
from pathlib import Path

FORMATS_IMAGE = {".png", ".jpg", ".jpeg"}
FORMATS_REFUSES = {".pptx", ".ppt", ".ppsx", ".pps", ".odp"}
SIGNATURES = {".pdf": b"%PDF-", ".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}
MAX_PAGES = 100
MAX_TRAVAIL = 1024 ** 3
journal_technique = logging.getLogger("patiento")


def controler_fichier(chemin, ext):
    """Vérifie que le contenu correspond à l'extension (PDF, PNG ou JPEG)."""
    signature = SIGNATURES.get(ext)
    if signature is None:
        raise ValueError("Format non pris en charge : PDF, PNG ou JPG.")
    with open(chemin, "rb") as f:
        if f.read(len(signature)) != signature:
            raise ValueError("Le contenu du fichier ne correspond pas à son format.")


def commande_isolee(commande, travail, exiger=False):
    """Enveloppe la commande dans bubblewrap : sans réseau, système en lecture seule,
    seul le dossier de travail est inscriptible."""
    bwrap = shutil.which("bwrap")
    if not bwrap:
        if exiger:
            raise RuntimeError("L'isolation est obligatoire mais bubblewrap (bwrap) n'est pas installé.")
        journal_technique.warning("bubblewrap absent : conversion sans isolation.")
        return list(commande)
    travail = str(travail)
    isole = [bwrap, "--unshare-net", "--unshare-pid", "--die-with-parent", "--new-session",
             "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
             "--bind", travail, travail, "--chdir", travail]
    for lien in ("/bin", "/lib", "/lib64", "/sbin"):  # liens symboliques de usr-merge
        if os.path.islink(lien):
            isole += ["--symlink", os.readlink(lien), lien]
    for dossier in ("/etc/fonts", "/etc/ld.so.cache"):
        if os.path.exists(dossier):
            isole += ["--ro-bind", dossier, dossier]
    return isole + ["--"] + list(commande)


def _limites():
    """Plafonds du processus de conversion : mémoire 1 Go, CPU 300 s, fichier 1 Go."""
    for ressource, valeur in ((resource.RLIMIT_AS, 1024 ** 3), (resource.RLIMIT_CPU, 300),
                              (resource.RLIMIT_FSIZE, MAX_TRAVAIL)):
        try:
            resource.setrlimit(ressource, (valeur, valeur))
        except (ValueError, OSError):
            pass  # shortcut: limite non applicable sur ce système (macOS), l'isolation reste la protection


def nettoyer_diapos(slides_dir, garder):
    if not slides_dir.exists():
        return
    for dossier in slides_dir.iterdir():
        if dossier.name != garder:
            shutil.rmtree(dossier, ignore_errors=True)


def convertir_diaporama(slides_dir, source, nom_origine, sur_etat, sur_fin):
    """Convertit un PDF ou une image en diapositives PNG 1920 px."""
    travail = source.parent
    try:
        ext = source.suffix.lower()
        controler_fichier(source, ext)
        sortie = travail / "sortie"
        sortie.mkdir()
        if ext in FORMATS_IMAGE:
            shutil.copy(source, sortie / f"diapo-1{ext}")
        else:
            sur_etat("en_cours", "Création des images…")
            commande = commande_isolee(
                ["pdftoppm", "-png", "-l", str(MAX_PAGES + 1), "-scale-to-x", "1920", "-scale-to-y", "-1",
                 str(source), str(sortie / "diapo")],
                travail, exiger=os.environ.get("APPEL_ISOLATION") == "obligatoire")
            subprocess.run(commande, check=True, timeout=600, capture_output=True, preexec_fn=_limites)
        fichiers = sorted((f.name for f in sortie.iterdir()),
                          key=lambda n: int(re.findall(r"\d+", n)[-1]))
        if not fichiers:
            raise ValueError("Aucune diapositive trouvée dans le fichier.")
        if len(fichiers) > MAX_PAGES:
            raise ValueError(f"Le PDF dépasse {MAX_PAGES} pages.")
        if sum(f.stat().st_size for f in sortie.iterdir()) > MAX_TRAVAIL:
            raise ValueError("Les images produites sont trop volumineuses.")
        version = time.strftime("%Y%m%d-%H%M%S")
        slides_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(sortie), slides_dir / version)
        sur_fin(version, fichiers, nom_origine)
        nettoyer_diapos(slides_dir, garder=version)
    except FileNotFoundError as exc:
        sur_etat("erreur", f"Outil manquant sur le serveur : {exc.filename}")
    except subprocess.TimeoutExpired:
        sur_etat("erreur", "La conversion a pris trop de temps.")
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        sur_etat("erreur", f"Échec de la conversion : {exc}")
    finally:
        shutil.rmtree(travail, ignore_errors=True)
