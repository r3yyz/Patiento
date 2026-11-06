"""Serveur HTTP : application, routes, redirection HTTPS."""

import json
import re
import shutil
import ssl
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from .conversion import FORMATS_IMAGE, FORMATS_PRESENTATION, convertir_diaporama
from .etat import Store, Voix

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
MAX_JSON = 64 * 1024
MAX_UPLOAD = 200 * 1024 * 1024


class Application:
    """Ce que partagent les gestionnaires : l'état et les dossiers dérivés de data_dir."""

    def __init__(self, data_dir, voix=None, hotes=(), adresses_locales=("127.0.0.1", "::1"),
                 port=8080, port_https=443):
        self.data_dir = Path(data_dir)
        self.slides_dir = self.data_dir / "diapos"
        self.tls_dir = self.data_dir / "tls"   # créé par installer/certificats.sh ; absent = HTTP seul
        self.store = Store(voix or Voix(""), self.data_dir)
        self.hotes = tuple(hotes)
        self.adresses_locales = tuple(adresses_locales)
        self.port = port
        self.port_https = port_https


PAGES = {"/": "accueil.html", "/ecran": "ecran.html", "/appel": "appel.html",
         "/contenus": "contenus.html", "/certificat": "certificat.html"}
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".png": "image/png",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
         ".ico": "image/x-icon", ".woff2": "font/woff2"}


def fichier_sur(base, relatif):
    chemin = (base / relatif).resolve()
    if base.resolve() not in chemin.parents or not chemin.is_file():
        return None
    return chemin


class Handler(BaseHTTPRequestHandler):
    server_version = "Patiento/1.0"
    app: Application = None  # type: ignore

    # Journal minimal : jamais de corps de requête, donc jamais de nom de patient.
    def log_message(self, fmt, *args):
        pass

    def log_error(self, fmt, *args):
        sys.stderr.write(f"{self.command} {urlparse(self.path).path} : {fmt % args}\n")

    # -- réponses -----------------------------------------------------------
    def envoyer(self, code, corps, type_mime="application/json; charset=utf-8", entetes=None):
        if isinstance(corps, (dict, list)):
            corps = json.dumps(corps, ensure_ascii=False).encode()
        elif isinstance(corps, str):
            corps = corps.encode()
        self.send_response(code)
        self.send_header("Content-Type", type_mime)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for cle, valeur in (entetes or {}).items():
            self.send_header(cle, valeur)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corps)

    def erreur(self, code, message):
        self.envoyer(code, {"erreur": message})

    def fichier(self, chemin, cache="no-cache"):
        self.envoyer(200, chemin.read_bytes(),
                     TYPES.get(chemin.suffix.lower(), "application/octet-stream"),
                     {"Cache-Control": cache})

    def taille_recue(self):
        try:
            return int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Requête invalide.") from None

    def json_recu(self):
        taille = self.taille_recue()
        if not 0 <= taille <= MAX_JSON:
            raise ValueError("Requête trop volumineuse.")
        try:
            donnees = json.loads(self.rfile.read(taille) or b"{}")
        except ValueError:
            raise ValueError("Requête invalide (JSON mal formé).") from None
        if not isinstance(donnees, dict):
            raise ValueError("Format de requête invalide.")
        return donnees

    # -- GET ---------------------------------------------------------------------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        url = urlparse(self.path)
        chemin = url.path.rstrip("/") or "/"
        if chemin == "/certificat" and not (self.app.tls_dir / "serveur.crt").is_file():
            return self.envoyer(302, b"", entetes={"Location": "/"})  # HTTPS non configuré
        if chemin in PAGES:
            return self.fichier(STATIC_DIR / PAGES[chemin])
        if chemin == "/evenements":
            return self.flux()
        if chemin == "/api/etat":
            with self.app.store.cond:
                return self.envoyer(200, self.app.store.etat_public())
        if chemin.startswith("/api/voix/"):
            return self.voix(chemin.rsplit("/", 1)[-1])
        if chemin == "/certificat.crt":
            f = self.app.tls_dir / "ca.crt"
            if not f.is_file():
                return self.erreur(404, "HTTPS non configuré.")
            return self.envoyer(200, f.read_bytes(), "application/x-x509-ca-cert",
                                {"Content-Disposition": 'attachment; filename="certificat-patiento.crt"'})
        if chemin.startswith("/raccourci/") and chemin.endswith(".url"):
            return self.raccourci(unquote(chemin[len("/raccourci/"):-4]))
        if chemin.startswith("/static/"):
            f = fichier_sur(STATIC_DIR, chemin[len("/static/"):])
            return self.fichier(f, "max-age=300") if f else self.erreur(404, "Introuvable.")
        if chemin.startswith("/diapos/"):
            f = fichier_sur(self.app.slides_dir, chemin[len("/diapos/"):])
            return self.fichier(f, "max-age=31536000, immutable") if f else self.erreur(404, "Introuvable.")
        self.erreur(404, "Page introuvable.")

    def flux(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        vu = -1
        try:
            while True:
                with self.app.store.cond:
                    if self.app.store.version == vu:
                        self.app.store.cond.wait(timeout=15)
                    donnees = None
                    if self.app.store.version != vu:
                        vu = self.app.store.version
                        donnees = json.dumps(self.app.store.etat_public(), ensure_ascii=False)
                self.wfile.write(f"data: {donnees}\n\n".encode() if donnees else b": ping\n\n")
                self.wfile.flush()
        except OSError:
            pass

    def voix(self, appel_id):
        if not self.app.store.voix.active:
            return self.erreur(404, "Synthèse vocale serveur non installée.")
        donnees = self.app.store.audio_appel(appel_id)
        if donnees is None:
            return self.erreur(404, "Appel introuvable.")
        self.envoyer(200, donnees, "audio/wav", {"Cache-Control": "no-store"})

    def raccourci(self, salle):
        with self.app.store.cond:
            if self.app.store._salle(salle) is None:
                return self.erreur(404, "Salle inconnue.")
        hote = self.headers.get("Host") or f"localhost:{self.app.port}"
        schema = "https" if isinstance(self.connection, ssl.SSLSocket) else "http"
        contenu = f"[InternetShortcut]\r\nURL={schema}://{hote}/appel?salle={quote(salle, safe='')}\r\n"
        nom = re.sub(r"[^\w-]", "_", f"Appel salle {salle}")
        self.envoyer(200, contenu, "application/octet-stream",
                     {"Content-Disposition": f'attachment; filename="{nom}.url"'})

    # -- POST ----------------------------------------------------------------------
    def do_POST(self):
        chemin = urlparse(self.path).path.rstrip("/")
        s = self.app.store
        try:
            if chemin == "/api/diaporama":
                return self.televerser()
            d = self.json_recu()
            if chemin == "/api/appel":
                return self.envoyer(201, s.appeler(d.get("salle", ""), d.get("civilite", ""),
                                                   d.get("nom", ""), d.get("precision", "")))
            if chemin == "/api/rappel":
                return self.envoyer(200, s.rappeler(str(d.get("id", ""))))
            if chemin == "/api/annulation":
                s.annuler(str(d.get("id", "")))
            elif chemin == "/api/messages":
                s.ajouter_message(d.get("texte", ""), d.get("jusqu_au", ""))
            elif chemin == "/api/messages/suppression":
                s.supprimer_message(str(d.get("id", "")))
            elif chemin == "/api/salles":
                s.definir_salles(d.get("salles") or [])
            elif chemin == "/api/reglages":
                s.definir_reglages(d)
            elif chemin == "/api/diaporama/suppression":
                s.supprimer_diaporama()
            else:
                return self.erreur(404, "Action inconnue.")
            self.envoyer(200, {"ok": True})
        except KeyError as exc:
            self.erreur(404, str(exc.args[0]) if exc.args else "Introuvable.")
        except ValueError as exc:
            self.erreur(400, str(exc) or "Requête invalide.")
        except (TypeError, AttributeError):  # champ du mauvais type (texte au lieu d'une liste…)
            self.erreur(400, "Requête invalide.")

    def televerser(self):
        nom = unquote(self.headers.get("X-Nom-Fichier", "fichier"))
        ext = Path(nom).suffix.lower()
        if ext not in FORMATS_PRESENTATION | FORMATS_IMAGE | {".pdf"}:
            return self.erreur(400, "Format non pris en charge : PowerPoint, PDF, PNG ou JPG.")
        taille = self.taille_recue()
        if not 0 < taille <= MAX_UPLOAD:
            return self.erreur(400, "Fichier vide ou trop volumineux (200 Mo maximum).")
        with self.app.store.cond:
            if self.app.store.conversion["etat"] == "en_cours":
                return self.erreur(409, "Une conversion est déjà en cours.")
            self.app.store.conversion = {"etat": "en_cours", "message": "Réception du fichier…"}
            self.app.store._change()
        self.app.data_dir.mkdir(parents=True, exist_ok=True)
        travail = Path(tempfile.mkdtemp(prefix="conversion-", dir=self.app.data_dir))
        source = travail / f"source{ext}"
        try:
            with open(source, "wb") as f:
                reste = taille
                while reste:
                    bloc = self.rfile.read(min(reste, 1 << 20))
                    if not bloc:
                        raise ValueError("Envoi interrompu.")
                    f.write(bloc)
                    reste -= len(bloc)
        except (OSError, ValueError) as exc:
            shutil.rmtree(travail, ignore_errors=True)
            self.app.store.etat_conversion("erreur", f"Envoi interrompu : {exc}")
            return self.erreur(400, "Envoi interrompu.")
        threading.Thread(target=convertir_diaporama,
                         args=(self.app.slides_dir, source, Path(nom).name,
                               self.app.store.etat_conversion, self.app.store.fin_conversion),
                         daemon=True).start()
        self.envoyer(202, {"ok": True})


class RedirectionHttps(Handler):
    """Port HTTP quand le HTTPS est actif : l'écran TV (sur le Pi lui-même) est servi
    normalement, les autres postes sont redirigés vers le HTTPS. Une page demandée en HTTP
    passe d'abord par /certificat, qui vérifie que le poste fait confiance au certificat
    (sinon elle guide son installation) avant de basculer en HTTPS."""

    LIBRES = ("/certificat", "/certificat.crt")  # servis en HTTP : rien de confidentiel

    def _rediriger(self):
        hote = (self.headers.get("Host") or "localhost").rsplit(":", 1)[0]
        port = "" if self.app.port_https == 443 else f":{self.app.port_https}"
        self.send_response(308)  # 308 : le navigateur garde la méthode (POST reste POST)
        self.send_header("Location", f"https://{hote}{port}{self.path}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _local(self):
        return self.client_address[0] in self.app.adresses_locales

    def do_GET(self):
        chemin = urlparse(self.path).path.rstrip("/") or "/"
        if self._local() or chemin in self.LIBRES or chemin.startswith("/static/"):
            return super().do_GET()
        if chemin in PAGES:
            port = "" if self.app.port_https == 443 else f"&port={self.app.port_https}"
            self.send_response(302)
            self.send_header("Location", f"/certificat?suite={quote(self.path, safe='')}{port}")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        return self._rediriger()

    def do_POST(self):
        return super().do_POST() if self._local() else self._rediriger()


class ServeurHttps(ThreadingHTTPServer):
    daemon_threads = True

    def finish_request(self, request, client_address):
        # Négociation TLS dans le fil de la connexion, pour qu'un client lent ne bloque pas les autres.
        try:
            request.settimeout(10)
            request.do_handshake()
            request.settimeout(None)
        except (ssl.SSLError, OSError):
            return  # certificat refusé par le navigateur, connexion coupée…
        super().finish_request(request, client_address)

