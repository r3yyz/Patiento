"""Outils de test : un serveur Patiento éphémère sur un port libre."""

import http.client
import tempfile
import threading
from http.server import ThreadingHTTPServer

from patiento.http import Application, Handler


class ServeurTest:
    def __init__(self, locaux=True):
        self.locaux = locaux

    def __enter__(self):
        self._dossier = tempfile.TemporaryDirectory()
        adresses = ("127.0.0.1", "::1") if self.locaux else ()
        self.app = Application(self._dossier.name, adresses_locales=adresses)
        # Classe dérivée : chaque serveur de test a sa propre application.
        gestionnaire = type("HandlerTest", (Handler,), {"app": self.app})
        self.serveur = ThreadingHTTPServer(("127.0.0.1", 0), gestionnaire)
        self.serveur.daemon_threads = True
        self.port = self.serveur.server_address[1]
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.serveur.shutdown()
        self.serveur.server_close()
        self._dossier.cleanup()

    def requete(self, methode, chemin, corps=None, entetes=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(methode, chemin, body=corps, headers=entetes or {})
            r = conn.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            conn.close()
