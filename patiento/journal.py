"""Journal des actions : qui a fait quoi, jamais le nom d'un patient."""

import json
import logging
import os
import time
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

JOURS = 30        # un fichier par période de 30 jours
FICHIERS = 6      # soit environ 6 mois conservés (plus le fichier en cours)


class _Rotation(TimedRotatingFileHandler):
    """Rotation à minuit tous les 30 jours ; fichiers en UTF-8 et en mode 600, tournés compris."""

    def _open(self):
        flux = super()._open()
        os.chmod(self.baseFilename, 0o600)
        return flux


class Journal:
    def __init__(self, data_dir, horloge=time.time):
        self.horloge = horloge
        self.fichier = Path(data_dir) / "journal.log"
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        if not self.fichier.exists():
            os.close(os.open(self.fichier, os.O_WRONLY | os.O_CREAT, 0o600))
        self.logger = logging.Logger("patiento.journal")  # hors registre global : un par dossier de données
        gestionnaire = _Rotation(self.fichier, when="midnight", interval=JOURS, backupCount=FICHIERS,
                                 encoding="utf-8")
        gestionnaire.setFormatter(logging.Formatter("%(message)s"))
        self.logger.addHandler(gestionnaire)

    def ecrire(self, poste, utilisateur, action, salle=""):
        ligne = {"date": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.horloge())),
                 "poste": poste, "utilisateur": utilisateur or "", "action": action, "salle": salle}
        try:
            self.logger.info(json.dumps(ligne, ensure_ascii=False))
        except OSError as exc:
            logging.getLogger("patiento").warning("Journal : écriture impossible (%s).", exc.strerror)

    def lire(self, limite=200):
        """Les `limite` dernières lignes, la plus récente d'abord."""
        lignes = []
        for f in sorted(self.fichier.parent.glob("journal.log.*")) + [self.fichier]:  # suffixe = date : l'ordre est chronologique
            try:
                lignes += f.read_text(encoding="utf-8").splitlines()
            except OSError:
                pass
        sortie = []
        for ligne in reversed(lignes[-limite:]):
            try:
                sortie.append(json.loads(ligne))
            except ValueError:
                pass
        return sortie

    def fermer(self):
        for g in list(self.logger.handlers):
            g.close()
            self.logger.removeHandler(g)
