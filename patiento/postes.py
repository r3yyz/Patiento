"""Postes autorisés, codes à usage unique, utilisateurs et sessions de PC partagé.

Seules des empreintes sont stockées (jetons et codes d'autorisation : SHA-256 ;
codes personnels : PBKDF2 salé). Les sessions et les codes en attente restent
en mémoire : ils disparaissent au redémarrage.
"""

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from collections import namedtuple
from pathlib import Path

Acces = namedtuple("Acces", "poste_id nom role salles utilisateur verrouille jeton_csrf")
# salles : frozenset, ou None pour « toutes » ; role : praticien, secretariat, admin, ecran
ACCES_ECRAN = Acces(None, "Écran", "ecran", None, None, False, "")

ROLES = ("praticien", "secretariat", "admin", "ecran")
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sans 0 O 1 I L
LONGUEUR_CODE = 8
VALIDITE_CODE = 15 * 60
ESSAIS_MAX = 5
BLOCAGE = 5 * 60
BLOCAGE_CODE = 15 * 60
ITERATIONS = 200_000


def _empreinte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def _nouveau_code():
    return "".join(secrets.choice(ALPHABET) for _ in range(LONGUEUR_CODE))


def _normaliser_code(code):
    code = re.sub(r"[\s-]", "", str(code)).upper()
    return code if re.fullmatch(f"[{ALPHABET}]{{{LONGUEUR_CODE}}}", code) else ""


def _pbkdf2(code, sel):
    return hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), sel, ITERATIONS).hex()


def _verifier_code_personnel(code):
    code = str(code)
    if not re.fullmatch(r"\d{4,6}", code):
        raise ValueError("Le code personnel contient de 4 à 6 chiffres.")
    return code


def creer_code_admin(data_dir, horloge=time.time):
    """Dépose un code administrateur à usage unique (15 min) dans DATA/codes-admin/."""
    dossier = Path(data_dir) / "codes-admin"
    dossier.mkdir(parents=True, exist_ok=True)
    os.chmod(dossier, 0o700)
    code = _nouveau_code()
    fichier = dossier / _empreinte(code)  # nommé par l'empreinte : le code n'est jamais écrit
    fd = os.open(fichier, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(str(horloge() + VALIDITE_CODE))
    return code


class Postes:
    def __init__(self, data_dir, horloge=time.time):
        self.data_dir = Path(data_dir)
        self.fichier = self.data_dir / "postes.json"
        self.horloge = horloge
        self.verrou = threading.Lock()
        self.codes = {}      # empreinte -> {nom, role, salles, partage, titulaire, expire}
        self.echecs_client = {}  # adresse -> [échecs, bloquée jusqu'à]
        self.sessions = {}   # jeton de session -> {poste_id, utilisateur_id, derniere}
        self.echecs_poste = {}  # poste_id -> [nombre, bloqué jusqu'à]
        self.lecture_seule = False
        self.donnees = {"postes": {}, "utilisateurs": {}}
        self._charger()

    # -- fichier ---------------------------------------------------------
    def _charger(self):
        if not self.fichier.exists():
            return
        try:
            donnees = json.loads(self.fichier.read_text(encoding="utf-8"))
            if not isinstance(donnees.get("postes"), dict) or not isinstance(donnees.get("utilisateurs", {}), dict):
                raise ValueError("structure inattendue")
            donnees.setdefault("utilisateurs", {})
            self.donnees = donnees
        except (OSError, ValueError, AttributeError):
            # Jamais écrasé : sans lecture fiable, aucun poste n'est reconnu.
            self.lecture_seule = True
            logging.getLogger("patiento").warning(
                "postes.json est illisible : aucun poste autorisé, fichier conservé tel quel (%s).", self.fichier)

    def _ecrire(self):
        if self.lecture_seule:
            raise ValueError("Le fichier des postes est illisible : réparez ou déplacez postes.json.")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.fichier.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.donnees, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())  # coupure de courant : jamais de fichier vide après le remplacement
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.fichier)

    # -- codes d'autorisation ---------------------------------------------
    def creer_code(self, nom, role, salles, partage=False, titulaire=""):
        nom = re.sub(r"\s+", " ", str(nom)).strip()[:60]
        if not nom:
            raise ValueError("Le poste doit avoir un nom.")
        if role not in ROLES:
            raise ValueError("Rôle inconnu.")
        code = _nouveau_code()
        with self.verrou:
            self.codes = {h: c for h, c in self.codes.items() if c["expire"] > self.horloge()}
            self.codes[_empreinte(code)] = {
                "nom": nom, "role": role, "partage": bool(partage), "titulaire": str(titulaire)[:60],
                "salles": None if salles is None else sorted(str(s) for s in salles),
                "expire": self.horloge() + VALIDITE_CODE}
        return code

    def _chercher_code(self, code):
        """Renvoie (attributs, retrait) si le code est valide, sinon None. Ne retire rien."""
        h = _empreinte(code)
        trouve = None
        for connu in list(self.codes):  # comparaison à temps constant sur toutes les entrées
            if hmac.compare_digest(connu, h):
                trouve = connu
        if trouve is not None:
            attrs = self.codes[trouve]
            return (attrs, lambda: self.codes.pop(trouve, None)) if attrs["expire"] > self.horloge() else None
        fichier = self.data_dir / "codes-admin" / h
        try:
            expire = float(fichier.read_text())
        except (OSError, ValueError):
            return None
        if expire <= self.horloge():
            return None
        attrs = {"nom": "Administration", "role": "admin", "partage": False, "titulaire": "", "salles": None}
        return attrs, lambda: fichier.unlink(missing_ok=True)

    def consommer_code(self, code, client=""):
        code = _normaliser_code(code)
        with self.verrou:
            maintenant = self.horloge()
            essais = self.echecs_client.setdefault(client, [0, 0])
            if essais[1] > maintenant:
                raise ValueError("Trop d'essais : réessayez dans quelques minutes.")
            trouve = self._chercher_code(code) if code else None
            if trouve is None:
                essais[0] += 1
                if essais[0] >= ESSAIS_MAX:
                    essais[:] = [0, maintenant + BLOCAGE_CODE]
                raise ValueError("Code invalide ou expiré.")
            attrs, retirer = trouve
            jeton = secrets.token_urlsafe(32)
            poste_id = secrets.token_hex(8)
            self.donnees["postes"][poste_id] = {
                "nom": attrs["nom"], "role": attrs["role"], "salles": attrs["salles"],
                "partage": attrs["partage"], "titulaire": attrs["titulaire"],
                "empreinte": _empreinte(jeton), "cree": self._jour(), "dernier": self._jour()}
            try:  # le poste est écrit d'abord : en cas d'échec, le code reste valide
                self._ecrire()
            except (OSError, ValueError) as exc:
                del self.donnees["postes"][poste_id]
                if isinstance(exc, ValueError):
                    raise
                raise ValueError("Impossible d'enregistrer le poste : réessayez.") from exc
            retirer()
            essais[:] = [0, 0]
            return jeton

    def _jour(self):
        return time.strftime("%Y-%m-%d", time.localtime(self.horloge()))

    # -- postes -----------------------------------------------------------
    def _poste(self, jeton):
        if not jeton or self.lecture_seule:
            return None, None
        h = _empreinte(jeton)
        for poste_id, p in self.donnees["postes"].items():
            if hmac.compare_digest(p["empreinte"], h):
                return poste_id, p
        return None, None

    def lister(self):
        with self.verrou:
            return [{"id": i, **{k: v for k, v in p.items() if k != "empreinte"}}
                    for i, p in self.donnees["postes"].items()]

    def revoquer(self, poste_id):
        with self.verrou:
            p = self.donnees["postes"].get(poste_id)
            if p is None:
                raise KeyError(poste_id)
            if p["role"] == "admin" and sum(q["role"] == "admin" for q in self.donnees["postes"].values()) == 1:
                raise ValueError("Impossible de révoquer le dernier poste administrateur.")
            del self.donnees["postes"][poste_id]
            self.sessions = {j: s for j, s in self.sessions.items() if s["poste_id"] != poste_id}
            self._ecrire()

    def acces(self, jeton, jeton_session=None, delai_minutes=5, toucher=False):
        with self.verrou:
            poste_id, p = self._poste(jeton)
            if p is None:
                return None
            if p["dernier"] != self._jour():  # dernier accès au jour près
                p["dernier"] = self._jour()
                try:
                    self._ecrire()
                except OSError:
                    pass
            salles = None if p["salles"] is None else frozenset(p["salles"])
            csrf = hmac.new(p["empreinte"].encode(), b"csrf", "sha256").hexdigest()[:32]
            utilisateur, verrouille = p["titulaire"] or None, False
            if p["partage"]:
                utilisateur, verrouille, salles = None, True, frozenset()
                s = self.sessions.get(jeton_session or "")
                u = self.donnees["utilisateurs"].get(s["utilisateur_id"]) if s else None
                maintenant = self.horloge()
                if s and u and s["poste_id"] == poste_id and maintenant - s["derniere"] <= delai_minutes * 60:
                    if toucher:
                        s["derniere"] = maintenant
                    verrouille, utilisateur = False, u["nom"]
                    salles_u = None if u["salles"] is None else frozenset(u["salles"])
                    salles = salles_u if p["salles"] is None else (
                        frozenset(p["salles"]) if salles_u is None else frozenset(p["salles"]) & salles_u)
            return Acces(poste_id, p["nom"], p["role"], salles, utilisateur, verrouille, csrf)

    # -- utilisateurs et sessions ------------------------------------------
    def creer_utilisateur(self, nom, salles, code):
        nom = re.sub(r"\s+", " ", str(nom)).strip()[:60]
        if not nom:
            raise ValueError("L'utilisateur doit avoir un nom.")
        code = _verifier_code_personnel(code)
        sel = secrets.token_bytes(16)
        with self.verrou:
            uid = secrets.token_hex(8)
            self.donnees["utilisateurs"][uid] = {
                "nom": nom, "salles": None if salles is None else sorted(str(s) for s in salles),
                "sel": sel.hex(), "code": _pbkdf2(code, sel)}
            self._ecrire()
            return uid

    def definir_code(self, utilisateur_id, code):
        code = _verifier_code_personnel(code)
        sel = secrets.token_bytes(16)
        with self.verrou:
            u = self.donnees["utilisateurs"].get(utilisateur_id)
            if u is None:
                raise KeyError(utilisateur_id)
            u["sel"], u["code"] = sel.hex(), _pbkdf2(code, sel)
            self.sessions = {j: s for j, s in self.sessions.items() if s["utilisateur_id"] != utilisateur_id}
            self._ecrire()

    def supprimer_utilisateur(self, utilisateur_id):
        with self.verrou:
            if self.donnees["utilisateurs"].pop(utilisateur_id, None) is None:
                raise KeyError(utilisateur_id)
            self.sessions = {j: s for j, s in self.sessions.items() if s["utilisateur_id"] != utilisateur_id}
            self._ecrire()

    def ouvrir_session(self, jeton, utilisateur_id, code):
        with self.verrou:
            poste_id, p = self._poste(jeton)
            if p is None or not p["partage"]:
                raise ValueError("Ce poste n'est pas un PC partagé.")
            maintenant = self.horloge()
            essais = self.echecs_poste.setdefault(poste_id, [0, 0])
            if essais[1] > maintenant:
                raise ValueError("Trop d'essais : poste bloqué quelques minutes.")
            u = self.donnees["utilisateurs"].get(utilisateur_id)
            # Calcul fait même si l'utilisateur n'existe pas : durée identique.
            sel = bytes.fromhex(u["sel"]) if u else b"\0" * 16
            bon = hmac.compare_digest(_pbkdf2(str(code), sel), u["code"] if u else "x" * 64)
            if not (u and bon):
                essais[0] += 1
                if essais[0] >= ESSAIS_MAX:
                    essais[:] = [0, maintenant + BLOCAGE]
                raise ValueError("Code incorrect.")
            essais[:] = [0, 0]
            jeton_session = secrets.token_urlsafe(32)
            self.sessions[jeton_session] = {"poste_id": poste_id, "utilisateur_id": utilisateur_id,
                                            "derniere": maintenant}
            return jeton_session

    def fermer_session(self, jeton_session):
        with self.verrou:
            self.sessions.pop(jeton_session or "", None)
