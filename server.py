#!/usr/bin/env python3
"""Patiento – serveur de l'application.

Point d'entrée ; le code est dans le paquet patiento/. Uniquement la bibliothèque standard Python (3.9+).
- Les appels (noms des patients) restent en mémoire vive et s'effacent
  automatiquement : ils ne sont jamais écrits sur disque ni dans les journaux.
- La configuration (salles, messages, réglages, diaporama) est enregistrée
  dans DATA/config.json.

Variables d'environnement :
  APPEL_PORT       port d'écoute HTTP (défaut 8080)
  APPEL_HOST       adresse d'écoute (défaut 0.0.0.0)
  APPEL_DATA       dossier des données (défaut ./data)
  APPEL_TTS_MODEL  chemin d'une voix Piper (.onnx) pour l'annonce vocale
  APPEL_HOTES      noms d'hôte acceptés en plus de l'adresse du Pi (séparés par des virgules)
  APPEL_PORT_HTTPS port HTTPS (défaut 443), utilisé si data/tls/serveur.crt et serveur.key existent
"""

import logging
import os
import shutil
import ssl
import sys
import threading
from pathlib import Path

from patiento.etat import Voix
from patiento.postes import creer_code_admin
from patiento.http import Application, Handler, RedirectionHttps, ServeurHttps, ServeurLimite

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("APPEL_DATA", APP_DIR / "data")).resolve()
PORT = int(os.environ.get("APPEL_PORT", "8080"))
HOST = os.environ.get("APPEL_HOST", "0.0.0.0")
TTS_MODEL = os.environ.get("APPEL_TTS_MODEL", "")
PORT_HTTPS = int(os.environ.get("APPEL_PORT_HTTPS", "443"))


def ouvrir(classe, port, handler, variable="APPEL_PORT"):
    try:
        return classe((HOST, port), handler)
    except OSError as exc:
        sys.exit(f"Impossible d'écouter sur le port {port} ({exc.strerror}). "
                 f"Le port est peut-être déjà utilisé : essayer {variable}={port + 1} python3 server.py")


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if "--code-admin" in sys.argv[1:]:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        print(creer_code_admin(DATA_DIR))
        return
    os.umask(0o027)  # fichiers créés en 640 : lisibles par le groupe, fermés aux autres
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for reste in DATA_DIR.glob("conversion-*"):  # conversions interrompues
        shutil.rmtree(reste, ignore_errors=True)
    hotes = os.environ.get("APPEL_HOTES", "").split(",")
    app = Application(DATA_DIR, Voix(TTS_MODEL), hotes=hotes, port=PORT, port_https=PORT_HTTPS)
    store = app.store
    Handler.app = app
    threading.Thread(target=store.boucle, daemon=True).start()

    certificat, cle = app.tls_dir / "serveur.crt", app.tls_dir / "serveur.key"
    if certificat.is_file() and cle.is_file():
        contexte = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        contexte.minimum_version = ssl.TLSVersion.TLSv1_2
        contexte.load_cert_chain(certificat, cle)
        https = ouvrir(ServeurHttps, PORT_HTTPS, Handler, "APPEL_PORT_HTTPS")
        https.socket = contexte.wrap_socket(https.socket, server_side=True, do_handshake_on_connect=False)
        threading.Thread(target=https.serve_forever, daemon=True).start()
        serveur = ouvrir(ServeurLimite, PORT, RedirectionHttps)
        print(f"Patiento en écoute sur https://{HOST}:{PORT_HTTPS}, et sur http://{HOST}:{PORT} "
              f"pour l'écran local (données : {DATA_DIR})", flush=True)
    else:
        serveur = ouvrir(ServeurLimite, PORT, Handler)
        print("ATTENTION : pas de certificat HTTPS (tls/serveur.crt et serveur.key) : le code d'autorisation "
              "et le cookie circulent en clair. À réserver à un essai.", flush=True)
        print(f"Patiento en écoute sur http://{HOST}:{PORT}  (données : {DATA_DIR})", flush=True)
    serveur.daemon_threads = True
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt.")


if __name__ == "__main__":
    main()
