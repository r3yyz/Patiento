"""Journal des actions : qui a fait quoi, jamais le nom d'un patient."""

import json
import logging
import os
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

CONSERVATION = 183 * 86400   # environ 6 mois
TAILLE = 10 * 1024 * 1024
FICHIERS = 5


class Journal:
    def __init__(self, data_dir, horloge=time.time):
        self.horloge = horloge
        self.fichier = Path(data_dir) / "journal.log"
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        for ancien in self.fichier.parent.glob("journal.log.*"):  # purge par date au démarrage
            try:
                if ancien.stat().st_mtime < horloge() - CONSERVATION:
                    ancien.unlink()
            except OSError:
                pass
        if not self.fichier.exists():
            os.close(os.open(self.fichier, os.O_WRONLY | os.O_CREAT, 0o600))
        self.logger = logging.Logger("patiento.journal")  # hors registre global : un par dossier de données
        gestionnaire = RotatingFileHandler(self.fichier, maxBytes=TAILLE, backupCount=FICHIERS, encoding="utf-8")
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
        for f in [self.fichier.with_name(f"journal.log.{i}") for i in range(FICHIERS, 0, -1)] + [self.fichier]:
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
