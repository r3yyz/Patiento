"""Outils de test : un serveur Patiento éphémère sur un port libre."""

import http.client
import json
import tempfile
import threading
from patiento.http import Application, Handler, ServeurLimite

JSON = {"Content-Type": "application/json"}


class ServeurTest:
    def __init__(self, locaux=True, handler=Handler, delai=None, adresses=None):
        self.locaux = locaux
        self.handler = handler
        self.delai = delai
        self.adresses = adresses

    def __enter__(self):
        self._dossier = tempfile.TemporaryDirectory()
        adresses = self.adresses or (("127.0.0.1", "::1") if self.locaux else ())
        self.app = Application(self._dossier.name, adresses_locales=adresses)
        # Classe dérivée : chaque serveur de test a sa propre application.
        attributs = {"app": self.app}
        if self.delai:
            attributs["timeout"] = self.delai
        gestionnaire = type("HandlerTest", (self.handler,), attributs)
        self.serveur = ServeurLimite(("127.0.0.1", 0), gestionnaire)
        self.serveur.daemon_threads = True
        self.port = self.serveur.server_address[1]
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.serveur.shutdown()
        self.serveur.server_close()
        self.app.journal.fermer()
        self._dossier.cleanup()

    def requete(self, methode, chemin, corps=None, entetes=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(methode, chemin, body=corps, headers=entetes or {})
            r = conn.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            conn.close()

    def autoriser(self, role, salles=None, partage=False):
        """Crée et consomme un code ; renvoie les en-têtes (cookie, jeton anti-CSRF) du poste."""
        code = self.app.postes.creer_code("Poste de test", role, salles, partage)
        statut, entetes, corps = self.requete("POST", "/api/autoriser", json.dumps({"code": code}), JSON)
        assert statut == 200, corps
        h = {"Cookie": entetes["Set-Cookie"].split(";")[0], "Content-Type": "application/json"}
        h["X-Patiento-Jeton"] = json.loads(self.requete("GET", "/api/moi", None, h)[2])["jeton_csrf"]
        return h

    def ouvrir_session(self, h, utilisateur, code):
        statut, entetes, corps = self.requete(
            "POST", "/api/session", json.dumps({"utilisateur": utilisateur, "code": code}), h)
        assert statut == 200, corps
        return {**h, "Cookie": h["Cookie"] + "; " + entetes["Set-Cookie"].split(";")[0]}

    def flux(self, entetes=None, chemin="/evenements"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=12)
        conn.request("GET", chemin, headers=entetes or {})
        return conn, conn.getresponse()


def evenement(reponse):
    """Prochain état JSON d'un flux SSE (les pings sont ignorés), ou None si le flux est coupé."""
    while True:
        ligne = reponse.fp.readline()
        if not ligne:
            return None
        if ligne.startswith(b"data: "):
            return json.loads(ligne[6:])
