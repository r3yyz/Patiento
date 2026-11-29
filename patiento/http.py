"""Serveur HTTP : application, routes, redirection HTTPS."""

import hmac
import json
import logging
import os
import re
import secrets
import shutil
import socket
import ssl
import tempfile
import threading
import time
from collections import deque
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from .conversion import FORMATS_IMAGE, FORMATS_REFUSES, MAX_DOCUMENTS, controler_fichier, convertir_diaporama
from .etat import Store, Voix
from .journal import Journal
from .postes import ACCES_ECRAN, Postes

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
MAX_JSON = 64 * 1024
MAX_UPLOAD = 200 * 1024 * 1024
MAX_CONNEXIONS = 50        # connexions distantes simultanées ; les locales (écran) ne comptent pas
DELAI_SOCKET = 30          # secondes d'inactivité avant fermeture d'une connexion
MAX_ECRITURES_MINUTE = 60  # par poste
MAX_AUTORISER_MINUTE = 10  # par adresse
MAX_SESSION_MINUTE = 5     # par adresse
CSP = ("default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
       "base-uri 'none'; form-action 'self'")
journal_technique = logging.getLogger("patiento")


def adresse_locale(adresse, locales):
    """Une adresse IPv4 reçue en IPv6 (::ffff:127.0.0.1) compte comme l'IPv4."""
    return adresse.removeprefix("::ffff:") in locales or adresse in locales


class Application:
    """Ce que partagent les gestionnaires : l'état et les dossiers dérivés de data_dir."""

    def __init__(self, data_dir, voix=None, hotes=(), adresses_locales=("127.0.0.1", "::1"),
                 port=8080, port_https=443):
        self.data_dir = Path(data_dir)
        self.slides_dir = self.data_dir / "diapos"
        self.tls_dir = self.data_dir / "tls"   # créé par installer/certificats.sh ; absent = HTTP seul
        self.store = Store(voix or Voix(""), self.data_dir)
        self.postes = Postes(self.data_dir)
        self.journal = Journal(self.data_dir)
        self.secret = self._secret()
        self.noms = {n for n in (socket.gethostname().split(".")[0].lower(),) if n}
        self.noms |= {n + ".local" for n in self.noms}
        self.hotes = tuple(h.strip().lower() for h in hotes if h.strip())
        self.adresses_locales = tuple(adresses_locales)
        self.port = port
        self.port_https = port_https
        self._passages = {}
        self._verrou_passages = threading.Lock()

    def limite_atteinte(self, cle, maximum):
        """Vrai si `cle` a déjà fait `maximum` requêtes dans la dernière minute (sinon la compte)."""
        maintenant = time.monotonic()
        with self._verrou_passages:
            passages = self._passages.setdefault(cle, deque())
            while passages and passages[0] < maintenant - 60:
                passages.popleft()
            if len(passages) >= maximum:
                return True
            passages.append(maintenant)
            return False

    def _secret(self):
        """Clé du jeton anti-CSRF : DATA/secret, droits 600, créée au premier démarrage."""
        fichier = self.data_dir / "secret"
        if not fichier.exists():
            self.data_dir.mkdir(parents=True, exist_ok=True)
            try:
                fd = os.open(fichier, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as f:
                    f.write(secrets.token_hex(32))
            except FileExistsError:
                pass
        return fichier.read_text().strip().encode()


class Refus(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


TOUS = ("praticien", "secretariat", "admin", "ecran")
HUMAINS = ("praticien", "secretariat", "admin")
SECRETARIAT = ("secretariat", "admin")
ADMIN = ("admin",)
PAGES = {"/": "accueil.html", "/ecran": "ecran.html", "/appel": "appel.html",
         "/contenus": "contenus.html", "/certificat": "certificat.html", "/autoriser": "autoriser.html"}
PUBLIQUES = ("/autoriser", "/certificat")
# Rôles admis par route ; une route absente de ces tables est refusée (échec fermé).
ROLES_PAGES = {"/": TOUS, "/ecran": ("ecran", "admin"), "/appel": HUMAINS, "/contenus": SECRETARIAT}
ROLES_GET = {"/api/etat": TOUS, "/evenements": TOUS, "/api/moi": TOUS,
             "/api/postes": ADMIN, "/api/journal": ADMIN}
ROLES_POST = {"/api/appel": HUMAINS, "/api/rappel": HUMAINS, "/api/annulation": HUMAINS,
              "/api/messages": SECRETARIAT, "/api/messages/suppression": SECRETARIAT,
              "/api/diaporama": SECRETARIAT, "/api/diaporama/suppression": SECRETARIAT,
              "/api/diaporama/document/suppression": SECRETARIAT, "/api/diaporama/ordre": SECRETARIAT,
              "/api/salles": ADMIN, "/api/reglages": ADMIN, "/api/postes": ADMIN,
              "/api/postes/revocation": ADMIN, "/api/utilisateurs": ADMIN,
              "/api/utilisateurs/code": ADMIN, "/api/utilisateurs/suppression": ADMIN,
              "/api/session": HUMAINS, "/api/session/fin": HUMAINS}
# Un poste partagé verrouillé ne peut plus que lire son état et rouvrir une session.
OUVERT_VERROUILLE = ("/api/moi", "/api/etat", "/evenements", "/api/session", "/api/session/fin")
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".png": "image/png",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
         ".ico": "image/x-icon", ".woff2": "font/woff2"}


def fichier_sur(base, relatif):
    chemin = (base / relatif).resolve()
    if base.resolve() not in chemin.parents or not chemin.is_file():
        return None
    return chemin


def _vue_ecran_permise(acces):
    """La vue de l'écran montre tous les noms : écran, ou admin non verrouillé et sans limite de salles."""
    return acces.role == "ecran" or (acces.role == "admin" and not acces.verrouille and acces.salles is None)


class Handler(BaseHTTPRequestHandler):
    server_version = "Patiento"
    sys_version = ""
    timeout = DELAI_SOCKET
    app: Application = None  # type: ignore

    def version_string(self):
        return self.server_version

    # Journal minimal : jamais de corps de requête, donc jamais de nom de patient.
    def log_message(self, fmt, *args):
        pass

    def log_error(self, fmt, *args):
        journal_technique.warning("%s %s : %s", getattr(self, "command", "-"), urlparse(getattr(self, "path", "")).path, fmt % args)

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
        self.send_header("Referrer-Policy", "no-referrer")
        if type_mime.startswith("text/html"):
            # /certificat teste la confiance du poste par un fetch vers le port HTTPS
            test_https = urlparse(self.path).path == "/certificat"
            self.send_header("Content-Security-Policy", CSP + ("; connect-src 'self' https:" if test_https else ""))
        if "Cache-Control" not in (entetes or {}) and not type_mime.startswith(("text/", "image/", "font/")):
            self.send_header("Cache-Control", "no-store")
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
        try:  # json.loads accepte les caractères isolés (\ud800) que ni le disque ni le flux ne savent encoder
            json.dumps(donnees, ensure_ascii=False).encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("Caractère invalide dans la requête.") from None
        return donnees

    # -- accès --------------------------------------------------------------
    def _hote(self):
        h = (self.headers.get("Host") or "").strip().lower()
        if h.startswith("["):
            fin = h.find("]")
            reste = h[fin + 1:] if fin > 0 else "?"
            return h[1:fin] if reste == "" or (reste[0] == ":" and reste[1:].isdigit()) else ""
        if h.count(":") == 1:
            hote, port = h.split(":")
            return hote if port.isdigit() else ""
        return h

    def _local(self):
        return adresse_locale(self.client_address[0], self.app.adresses_locales)

    def _hote_valide(self):
        h = self._hote()
        return h != "" and (h == self.connection.getsockname()[0].lower()
                or (self._local() and h in ("localhost", "127.0.0.1", "::1"))
                or h in self.app.noms or h in self.app.hotes)

    def _cookie(self, nom):
        try:
            c = SimpleCookie(self.headers.get("Cookie", ""))
        except CookieError:
            return ""
        return c[nom].value if nom in c else ""

    def _cookie_ecrire(self, nom, valeur, duree=None):
        texte = f"{nom}={valeur}; Path=/; HttpOnly; SameSite=Strict"
        if isinstance(self.connection, ssl.SSLSocket):
            texte += "; Secure"
        return texte + (f"; Max-Age={duree}" if duree is not None else "")

    def _acces(self, toucher=False):
        """Accès de la requête : poste du cookie, sinon écran pour une connexion locale à l'hôte
        local, sinon None. Le cookie passe avant le rôle local (un admin peut se connecter sur le Pi)."""
        self._jeton = self._cookie("patiento_poste")
        acces = None
        if self._jeton:
            delai = self.app.store.config.get("verrouillage_minutes", 5)
            acces = self.app.postes.acces(self._jeton, self._cookie("patiento_session"), delai, toucher)
            if acces:
                csrf = hmac.new(self.app.secret, self._jeton.encode(), "sha256").hexdigest()
                acces = acces._replace(jeton_csrf=csrf)
        if acces is None and self._local():
            if not self._hote_valide():
                raise Refus(403, "Hôte non autorisé.")
            acces = ACCES_ECRAN
        return acces

    def _journal(self, acces, action, salle=""):
        self.app.journal.ecrire(acces.nom if acces else self.client_address[0],
                                (acces.utilisateur if acces else "") or "", action, salle)

    def _refus(self, r):
        self.erreur(r.code, str(r))

    def _exiger(self, acces, roles, page=False):
        if acces is None:
            if page:
                return self.envoyer(302, b"", entetes={"Location": "/autoriser"})
            raise Refus(401, "Poste non autorisé : saisissez un code d'autorisation.")
        if acces.role not in roles:
            if page:
                return self.envoyer(302, b"", entetes={"Location": "/"})
            raise Refus(403, "Droits insuffisants.")
        if acces.verrouille and not page and urlparse(self.path).path.startswith("/api/") \
                and urlparse(self.path).path.rstrip("/") not in OUVERT_VERROUILLE:
            raise Refus(403, "Session verrouillée.")
        return True

    # -- GET ---------------------------------------------------------------------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self._get()
        except Refus as r:
            self._refus(r)

    def _get(self):
        url = urlparse(self.path)
        chemin = url.path.rstrip("/") or "/"
        if chemin == "/certificat" and not (self.app.tls_dir / "serveur.crt").is_file():
            return self.envoyer(302, b"", entetes={"Location": "/"})  # HTTPS non configuré
        if chemin in PUBLIQUES:
            return self.fichier(STATIC_DIR / PAGES[chemin])
        if chemin == "/certificat.crt":
            f = self.app.tls_dir / "ca.crt"
            if not f.is_file():
                return self.erreur(404, "HTTPS non configuré.")
            return self.envoyer(200, f.read_bytes(), "application/x-x509-ca-cert",
                                {"Content-Disposition": 'attachment; filename="certificat-patiento.crt"'})
        if chemin.startswith("/static/"):
            f = fichier_sur(STATIC_DIR, chemin[len("/static/"):])
            return self.fichier(f, "max-age=300") if f else self.erreur(404, "Introuvable.")
        acces = self._acces()
        if chemin in ROLES_PAGES:
            if self._exiger(acces, ROLES_PAGES[chemin], page=True) is not True:
                return
            return self.fichier(STATIC_DIR / PAGES[chemin])
        if chemin in ROLES_GET:
            roles = ROLES_GET[chemin]
        elif chemin.startswith("/diapos/"):
            roles = TOUS
        elif chemin.startswith("/api/voix/"):
            roles = ("ecran", "admin")
        elif chemin.startswith("/raccourci/") and chemin.endswith(".url"):
            roles = HUMAINS
        else:
            roles = ()
        self._exiger(acces, roles)
        if chemin == "/evenements":
            return self.flux(acces, parse_qs(url.query).get("vue", [""])[0])
        if chemin == "/api/etat":
            with self.app.store.cond:
                etat = self.app.store.etat_public(acces)
            return self.envoyer(200, etat)  # l'envoi réseau se fait hors verrou
        if chemin == "/api/moi":
            return self.moi(acces)
        if chemin == "/api/postes":
            return self.envoyer(200, self.lister_postes())
        if chemin == "/api/journal":
            return self.envoyer(200, self.app.journal.lire())
        if chemin.startswith("/api/voix/"):
            return self.voix(chemin.rsplit("/", 1)[-1])
        if chemin.startswith("/raccourci/"):
            return self.raccourci(unquote(chemin[len("/raccourci/"):-4]))
        if chemin.startswith("/diapos/"):
            f = fichier_sur(self.app.slides_dir, chemin[len("/diapos/"):])
            return self.fichier(f, "max-age=31536000, immutable") if f else self.erreur(404, "Introuvable.")
        self.erreur(404, "Page introuvable.")

    def moi(self, acces):
        s = self.app.store
        with s.cond:
            permises = s.salles_permises(acces)
            salles = sorted(permises if permises is not None else (x["salle"] for x in s.config["salles"]))
        p = self.app.postes
        with p.verrou:
            partage = bool(p.donnees["postes"].get(acces.poste_id, {}).get("partage"))
            # Noms seuls, pour l'écran de verrouillage d'un PC partagé.
            utilisateurs = [{"id": i, "nom": u["nom"]} for i, u in p.donnees["utilisateurs"].items()] \
                if acces.verrouille else []
        self.envoyer(200, {"nom": acces.nom, "role": acces.role, "salles": salles,
                           "utilisateur": acces.utilisateur, "verrouille": acces.verrouille,
                           "partage": partage, "utilisateurs": utilisateurs,
                           "jeton_csrf": acces.jeton_csrf})

    def lister_postes(self):
        p = self.app.postes
        with p.verrou:
            utilisateurs = [{"id": i, "nom": u["nom"], "salles": u["salles"]}
                            for i, u in p.donnees["utilisateurs"].items()]
        return {"postes": p.lister(), "utilisateurs": utilisateurs}

    def flux(self, acces, vue=""):
        if vue == "ecran":
            if not _vue_ecran_permise(acces):
                return self.erreur(403, "Droits insuffisants.")
            acces = ACCES_ECRAN
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        vu, signature, dernier_envoi = -1, None, 0
        try:
            while True:
                with self.app.store.cond:
                    if self.app.store.version == vu:
                        self.app.store.cond.wait(timeout=5)
                # L'accès est relu à chaque réveil : révocation et verrouillage coupent l'envoi.
                try:
                    courant = self._acces()
                except Refus:
                    return  # l'accès n'est plus valable : on termine sans écrire dans le flux
                if courant is None:
                    return
                if vue == "ecran":
                    if not _vue_ecran_permise(courant):
                        return  # verrouillé ou limité en cours de flux : on cesse d'envoyer les appels
                    courant = ACCES_ECRAN
                courant_signature = (courant.role, courant.salles, courant.verrouille, courant.utilisateur)
                donnees = None
                with self.app.store.cond:
                    if self.app.store.version != vu or courant_signature != signature:
                        vu, signature = self.app.store.version, courant_signature
                        donnees = json.dumps(self.app.store.etat_public(courant), ensure_ascii=False)
                if donnees:
                    self.wfile.write(f"data: {donnees}\n\n".encode())
                elif time.monotonic() - dernier_envoi >= 15:
                    self.wfile.write(b": ping\n\n")
                else:
                    continue
                dernier_envoi = time.monotonic()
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
        if not self._hote_valide():
            return self.erreur(400, "Hôte non autorisé.")
        hote = self.headers.get("Host") or f"localhost:{self.app.port}"
        schema = "https" if isinstance(self.connection, ssl.SSLSocket) else "http"
        contenu = f"[InternetShortcut]\r\nURL={schema}://{hote}/appel?salle={quote(salle, safe='')}\r\n"
        nom = re.sub(r"[^\w-]", "_", f"Appel salle {salle}")
        self.envoyer(200, contenu, "application/octet-stream",
                     {"Content-Disposition": f'attachment; filename="{nom}.url"'})

    # -- POST ----------------------------------------------------------------------
    def do_POST(self):
        try:
            self._post()
        except Refus as r:
            self._refus(r)
        except KeyError as exc:
            self.erreur(404, str(exc.args[0]) if exc.args else "Introuvable.")
        except ValueError as exc:
            self.erreur(400, str(exc) or "Requête invalide.")
        except (TypeError, AttributeError):  # champ du mauvais type (texte au lieu d'une liste…)
            self.erreur(400, "Requête invalide.")
        except OSError:  # disque plein, droits : rien n'est appliqué en mémoire
            self.erreur(500, "Enregistrement impossible sur le serveur (disque plein ?).")

    def _controler_origine(self):
        origine = self.headers.get("Origin")
        if origine is not None and urlparse(origine).netloc.lower() != (self.headers.get("Host") or "").lower():
            raise Refus(403, "Origine non autorisée.")

    def _type_contenu(self):
        return (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()

    def _post(self):
        chemin = urlparse(self.path).path.rstrip("/")
        if not self._hote_valide():
            raise Refus(403, "Hôte non autorisé.")
        if chemin == "/api/autoriser":  # public : pas de jeton, mais origine et JSON contrôlés
            self._controler_origine()
            if self.app.limite_atteinte(("autoriser", self.client_address[0]), MAX_AUTORISER_MINUTE):
                raise Refus(429, "Trop d'essais : réessayez dans une minute.")
            if self._type_contenu() != "application/json":
                raise Refus(415, "Le contenu doit être du JSON.")
            return self.autoriser(self.json_recu())
        acces = self._acces(toucher=True)
        roles = ROLES_POST.get(chemin, ())
        self._exiger(acces, roles)
        if self.app.limite_atteinte(("ecritures", acces.poste_id), MAX_ECRITURES_MINUTE):
            raise Refus(429, "Trop de requêtes : patientez une minute.")
        self._controler_origine()
        televersement = chemin == "/api/diaporama"
        type_contenu = self._type_contenu()
        if televersement and type_contenu in ("text/plain", "multipart/form-data",
                                              "application/x-www-form-urlencoded"):
            raise Refus(415, "Type de contenu refusé.")
        if not televersement and type_contenu != "application/json":
            raise Refus(415, "Le contenu doit être du JSON.")
        jeton = self.headers.get("X-Patiento-Jeton") or ""
        if not acces.jeton_csrf or not hmac.compare_digest(jeton, acces.jeton_csrf):
            raise Refus(403, "Jeton de sécurité absent ou invalide : rechargez la page.")
        s = self.app.store
        if televersement:
            return self.televerser(acces)
        d = self.json_recu()
        if chemin == "/api/appel":
            salle = str(d.get("salle", "")).strip()
            self._salle_permise(acces, salle)
            reponse = s.appeler(salle, d.get("civilite", ""), d.get("nom", ""), d.get("precision", ""),
                                d.get("numero", ""), d.get("discret") is True, d.get("prononciation", ""))
            self._journal(acces, "appel", salle)
            return self.envoyer(201, reponse)
        if chemin in ("/api/rappel", "/api/annulation"):
            appel_id = str(d.get("id", ""))
            with s.cond:
                appel = s._trouver(appel_id)
                salle = appel["salle"] if appel else ""
            if appel:
                self._salle_permise(acces, salle)
            if chemin == "/api/rappel":
                reponse = s.rappeler(appel_id)
                self._journal(acces, "rappel", salle)
                return self.envoyer(200, reponse)
            s.annuler(appel_id)
            self._journal(acces, "annulation", salle)
        elif chemin == "/api/messages":
            s.ajouter_message(d.get("texte", ""), d.get("jusqu_au", ""))
            self._journal(acces, "message ajouté")
        elif chemin == "/api/messages/suppression":
            s.supprimer_message(str(d.get("id", "")))
            self._journal(acces, "message supprimé")
        elif chemin == "/api/salles":
            s.definir_salles(d.get("salles") or [])
            self._journal(acces, "salles modifiées")
        elif chemin == "/api/reglages":
            s.definir_reglages(d)
            self._journal(acces, "réglages modifiés")
        elif chemin == "/api/diaporama/suppression":
            s.supprimer_diaporama()
            self._journal(acces, "diaporama supprimé")
        elif chemin == "/api/diaporama/document/suppression":
            s.supprimer_document(str(d.get("id", "")))
            self._journal(acces, "document du diaporama retiré")
        elif chemin == "/api/diaporama/ordre":
            s.ordonner_documents(d.get("ids"))
            self._journal(acces, "ordre du diaporama modifié")
        elif chemin.startswith("/api/session"):
            return self.session(acces, chemin, d)
        elif chemin.startswith(("/api/postes", "/api/utilisateurs")):
            return self.gerer_postes(acces, chemin, d)
        else:
            return self.erreur(404, "Action inconnue.")
        self.envoyer(200, {"ok": True})

    def _salle_permise(self, acces, salle):
        with self.app.store.cond:
            permises = self.app.store.salles_permises(acces)
        if permises is not None and salle not in permises:
            raise Refus(403, "Cette salle n'est pas autorisée pour ce poste.")

    def autoriser(self, d):
        try:
            jeton = self.app.postes.consommer_code(d.get("code", ""), self.client_address[0])
        except ValueError:
            self.app.journal.ecrire(self.client_address[0], "", "code refusé")
            raise
        acces = self.app.postes.acces(jeton)
        self._journal(acces, "autorisation")
        self.envoyer(200, {"ok": True}, entetes={
            "Set-Cookie": self._cookie_ecrire("patiento_poste", jeton, 2 * 365 * 86400)})

    def session(self, acces, chemin, d):
        if self.app.limite_atteinte(("session", self.client_address[0]), MAX_SESSION_MINUTE):
            raise Refus(429, "Trop d'essais : réessayez dans une minute.")
        p = self.app.postes
        with p.verrou:
            partage = p.donnees["postes"].get(acces.poste_id, {}).get("partage")
            utilisateur = str(d.get("utilisateur", ""))
            for uid, u in p.donnees["utilisateurs"].items():
                if utilisateur in (uid, u["nom"]):
                    utilisateur = uid
                    break
        if not partage:
            raise Refus(403, "Ce poste n'est pas un PC partagé.")
        if chemin == "/api/session/fin":
            p.fermer_session(self._cookie("patiento_session"))
            self._journal(acces, "session fermée")
            return self.envoyer(200, {"ok": True}, entetes={
                "Set-Cookie": self._cookie_ecrire("patiento_session", "", 0)})
        try:
            jeton = p.ouvrir_session(self._jeton, utilisateur, str(d.get("code", "")))
        except ValueError:
            self._journal(acces, "code de session refusé")
            raise
        with p.verrou:
            nom = p.donnees["utilisateurs"].get(utilisateur, {}).get("nom", "")
        self.app.journal.ecrire(acces.nom, nom, "session ouverte")
        self.envoyer(200, {"ok": True}, entetes={"Set-Cookie": self._cookie_ecrire("patiento_session", jeton)})

    def gerer_postes(self, acces, chemin, d):
        p = self.app.postes
        if chemin == "/api/postes":
            salles = d.get("salles")
            if salles is not None and not isinstance(salles, list):
                raise ValueError("Les salles doivent former une liste.")
            code = p.creer_code(d.get("nom", ""), d.get("role", ""), salles,
                                d.get("partage") is True, d.get("titulaire", ""))
            self._journal(acces, "code d'autorisation créé")
            return self.envoyer(200, {"code": code, "expire": p.horloge() + 15 * 60})
        if chemin == "/api/postes/revocation":
            p.revoquer(str(d.get("id", "")))
            self._journal(acces, "poste révoqué")
        elif chemin == "/api/utilisateurs":
            salles = d.get("salles")
            if salles is not None and not isinstance(salles, list):
                raise ValueError("Les salles doivent former une liste.")
            uid = p.creer_utilisateur(d.get("nom", ""), salles, d.get("code", ""))
            self._journal(acces, "utilisateur créé")
            return self.envoyer(201, {"id": uid})
        elif chemin == "/api/utilisateurs/code":
            p.definir_code(str(d.get("id", "")), d.get("code", ""))
            self._journal(acces, "code d'utilisateur changé")
        elif chemin == "/api/utilisateurs/suppression":
            p.supprimer_utilisateur(str(d.get("id", "")))
            self._journal(acces, "utilisateur supprimé")
        else:
            return self.erreur(404, "Action inconnue.")
        self.envoyer(200, {"ok": True})

    def televerser(self, acces):
        nom = unquote(self.headers.get("X-Nom-Fichier", "fichier"))
        ext = Path(nom).suffix.lower()
        if ext in FORMATS_REFUSES:
            return self.erreur(400, "Les présentations ne sont plus acceptées : exportez-la en PDF depuis PowerPoint ou LibreOffice.")
        if ext not in FORMATS_IMAGE | {".pdf"}:
            return self.erreur(400, "Format non pris en charge : PDF, PNG ou JPG.")
        taille = self.taille_recue()
        if not 0 < taille <= MAX_UPLOAD:
            return self.erreur(400, "Fichier vide ou trop volumineux (200 Mo maximum).")
        with self.app.store.cond:
            if self.app.store.conversion["etat"] == "en_cours":
                return self.erreur(409, "Une conversion est déjà en cours.")
            if len(self.app.store.config["diaporama"]["documents"]) >= MAX_DOCUMENTS:
                return self.erreur(400, f"{MAX_DOCUMENTS} documents au maximum : retirez-en un d'abord.")
            self.app.store.conversion = {"etat": "en_cours", "message": "Réception du fichier…"}
            self.app.store._change()
        try:
            self.app.data_dir.mkdir(parents=True, exist_ok=True)
            travail = Path(tempfile.mkdtemp(prefix="conversion-", dir=self.app.data_dir))
        except OSError:  # disque plein : l'état ne doit pas rester « en cours »
            self.app.store.etat_conversion("erreur", "Espace disque insuffisant sur le serveur.")
            return self.erreur(500, "Espace disque insuffisant sur le serveur.")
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
        try:
            controler_fichier(source, ext)
        except (ValueError, OSError) as exc:
            message = str(exc) if isinstance(exc, ValueError) else "Fichier illisible."
            shutil.rmtree(travail, ignore_errors=True)
            self.app.store.etat_conversion("erreur", message)
            return self.erreur(400, message)
        threading.Thread(target=convertir_diaporama,
                         args=(self.app.slides_dir, source, Path(nom).name,
                               self.app.store.etat_conversion, self.app.store.fin_conversion),
                         daemon=True).start()
        self._journal(acces, "diaporama déposé")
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
        if self._local():
            return super().do_POST()
        if urlparse(self.path).path.rstrip("/") == "/api/autoriser":  # le code ne circule jamais en clair
            return self.erreur(403, "Saisissez le code sur la connexion sécurisée (https).")
        return self._rediriger()


class ServeurLimite(ThreadingHTTPServer):
    """Serveur qui plafonne les connexions distantes simultanées (l'écran local reste servi)."""

    daemon_threads = True
    # File d'attente de listen() : 5 par défaut, trop peu en HTTP/1.0 (une connexion par fichier,
    # plusieurs postes ou un relais comme NPM) : les connexions en trop étaient coupées.
    request_queue_size = 128

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._actives = 0
        self._verrou_actives = threading.Lock()

    def process_request(self, request, client_address):
        locale = adresse_locale(client_address[0], self.RequestHandlerClass.app.adresses_locales)
        with self._verrou_actives:
            if not locale and self._actives >= MAX_CONNEXIONS:
                self.shutdown_request(request)
                return
            if not locale:
                self._actives += 1
        super().process_request(request, client_address)  # le compteur baisse à la fin du fil

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            locale = adresse_locale(client_address[0], self.RequestHandlerClass.app.adresses_locales)
            self._liberer(locale)

    def _liberer(self, locale):
        if not locale:
            with self._verrou_actives:
                self._actives -= 1


class ServeurHttps(ServeurLimite):

    def finish_request(self, request, client_address):
        # Négociation TLS dans le fil de la connexion, pour qu'un client lent ne bloque pas les autres.
        try:
            request.settimeout(10)
            request.do_handshake()
            request.settimeout(None)
        except (ssl.SSLError, OSError):
            return  # certificat refusé par le navigateur, connexion coupée…
        super().finish_request(request, client_address)

