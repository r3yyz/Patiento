"""Conversion d'un diaporama (PDF ou image) en diapositives PNG, dans un bac à sable."""

import logging
import os
import re
import secrets
import shutil
import subprocess
import time

FORMATS_IMAGE = {".png", ".jpg", ".jpeg"}
FORMATS_REFUSES = {".pptx", ".ppt", ".ppsx", ".pps", ".odp"}
SIGNATURES = {".pdf": b"%PDF-", ".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}
MAX_PAGES = 100           # par fichier
MAX_PAGES_TOTAL = 200     # pour tout le diaporama
MAX_DOCUMENTS = 20
MAX_TRAVAIL = 1024 ** 3
MAX_FICHIER = 10 * 1024 * 1024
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
    # bwrap refuse de démarrer avec des capacités ambiantes (CAP_NET_BIND_SERVICE du service) : on les retire.
    retirer = [setpriv, "--ambient-caps=-all"] if (setpriv := shutil.which("setpriv")) else []
    isole = retirer + [bwrap, "--unshare-net", "--unshare-pid", "--die-with-parent", "--new-session",
             "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
             "--bind", travail, travail, "--chdir", travail]
    for lien in ("/bin", "/lib", "/lib64", "/sbin"):  # liens symboliques de usr-merge
        if os.path.islink(lien):
            isole += ["--symlink", os.readlink(lien), lien]
    for dossier in ("/etc/fonts", "/etc/ld.so.cache"):
        if os.path.exists(dossier):
            isole += ["--ro-bind", dossier, dossier]
    return isole + ["--"] + list(commande)


# Mémoire 1 Go (ko), CPU 300 s, fichier produit 10 Mo (blocs de 512 octets) : 100 pages font moins de 1 Go.
LIMITES = ('ulimit -v 1048576 2>/dev/null; ulimit -t 300; '
           f'ulimit -f {MAX_FICHIER // 512}; exec "$@"')


def nettoyer_diapos(slides_dir, garder):
    """Efface les dossiers de diapositives qui ne sont pas dans `garder` (ensemble d'identifiants)."""
    if not slides_dir.exists():
        return
    for dossier in slides_dir.iterdir():
        if dossier.name not in garder:
            shutil.rmtree(dossier, ignore_errors=True)


def convertir_diaporama(slides_dir, source, nom_origine, sur_etat, sur_fin):
    """Convertit un PDF ou une image en diapositives PNG 1920 px, ajoutées au diaporama par `sur_fin`."""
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
                ["sh", "-c", LIMITES, "sh", "pdftoppm", "-png", "-l", str(MAX_PAGES + 1), "-scale-to-x", "1920", "-scale-to-y", "-1",
                 str(source), str(sortie / "diapo")],
                travail, exiger=os.environ.get("APPEL_ISOLATION") == "obligatoire")
            subprocess.run(commande, check=True, timeout=600, capture_output=True)
        fichiers = sorted((f.name for f in sortie.iterdir()),
                          key=lambda n: int(re.findall(r"\d+", n)[-1]))
        if not fichiers:
            raise ValueError("Aucune diapositive trouvée dans le fichier.")
        if len(fichiers) > MAX_PAGES:
            raise ValueError(f"Le PDF dépasse {MAX_PAGES} pages.")
        if sum(f.stat().st_size for f in sortie.iterdir()) > MAX_TRAVAIL:
            raise ValueError("Les images produites sont trop volumineuses.")
        # Suffixe aléatoire : deux images converties dans la même seconde auraient le même dossier.
        version = f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
        slides_dir.mkdir(parents=True, exist_ok=True)
        cible = slides_dir / version
        shutil.move(str(sortie), cible)
        try:
            sur_fin(version, fichiers, nom_origine)  # peut refuser (limites du diaporama)
        except Exception:
            shutil.rmtree(cible, ignore_errors=True)
            raise
    except FileNotFoundError as exc:
        sur_etat("erreur", f"Outil manquant sur le serveur : {exc.filename}")
    except subprocess.TimeoutExpired:
        sur_etat("erreur", "La conversion a pris trop de temps.")
    except subprocess.CalledProcessError as exc:  # jamais la commande ni les chemins dans le message
        sortie = (exc.stderr or b"").decode("utf-8", "replace")
        journal_technique.warning("pdftoppm a échoué (code %s).", exc.returncode)
        sur_etat("erreur", "L'isolation de la conversion a échoué sur le serveur." if "bwrap" in sortie
                 else "Le PDF est illisible, protégé ou corrompu.")
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        sur_etat("erreur", f"Échec de la conversion : {exc}")
    except Exception:  # noqa: BLE001  filet : l'état ne doit jamais rester « en_cours »
        journal_technique.exception("Erreur inattendue pendant la conversion.")
        sur_etat("erreur", "Échec de la conversion.")
    finally:
        shutil.rmtree(travail, ignore_errors=True)
