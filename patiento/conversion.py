"""Conversion d'un diaporama (présentation, PDF ou image) en diapositives PNG."""

import re
import shutil
import subprocess
import time

FORMATS_PRESENTATION = {".pptx", ".ppt", ".ppsx", ".pps", ".odp"}
FORMATS_IMAGE = {".png", ".jpg", ".jpeg"}


def nettoyer_diapos(slides_dir, garder):
    if not slides_dir.exists():
        return
    for dossier in slides_dir.iterdir():
        if dossier.name != garder:
            shutil.rmtree(dossier, ignore_errors=True)



def convertir_diaporama(slides_dir, source, nom_origine, sur_etat, sur_fin):
    """Convertit une présentation, un PDF ou une image en diapositives PNG 1920 px."""
    travail = source.parent
    try:
        ext = source.suffix.lower()
        sortie = travail / "sortie"
        sortie.mkdir()
        if ext in FORMATS_IMAGE:
            shutil.copy(source, sortie / f"diapo-1{ext}")
        else:
            pdf = source
            if ext in FORMATS_PRESENTATION:
                sur_etat("en_cours", "Conversion de la présentation…")
                profil = (travail / "profil").as_uri()
                subprocess.run(
                    ["soffice", f"-env:UserInstallation={profil}", "--headless",
                     "--convert-to", "pdf", "--outdir", str(travail), str(source)],
                    check=True, timeout=600, capture_output=True)
                pdf = travail / (source.stem + ".pdf")
                if not pdf.exists():
                    raise RuntimeError("LibreOffice n'a pas produit de PDF.")
            sur_etat("en_cours", "Création des images…")
            subprocess.run(["pdftoppm", "-png", "-scale-to-x", "1920", "-scale-to-y", "-1",
                            str(pdf), str(sortie / "diapo")],
                           check=True, timeout=600, capture_output=True)
        fichiers = sorted((f.name for f in sortie.iterdir()),
                          key=lambda n: int(re.findall(r"\d+", n)[-1]))
        if not fichiers:
            raise RuntimeError("Aucune diapositive trouvée dans le fichier.")
        version = time.strftime("%Y%m%d-%H%M%S")
        slides_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(sortie), slides_dir / version)
        sur_fin(version, fichiers, nom_origine)
        nettoyer_diapos(slides_dir, garder=version)
    except FileNotFoundError as exc:
        sur_etat("erreur", f"Outil manquant sur le serveur : {exc.filename}")
    except subprocess.TimeoutExpired:
        sur_etat("erreur", "La conversion a pris trop de temps.")
    except Exception as exc:  # noqa: BLE001
        sur_etat("erreur", f"Échec de la conversion : {exc}")
    finally:
        shutil.rmtree(travail, ignore_errors=True)

