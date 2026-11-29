"""État de l'application : configuration, appels en mémoire, voix facultative."""

import copy
import io
import json
import logging
import os
import re
import threading
import time
import unicodedata
import uuid
import wave
from datetime import date
from pathlib import Path

from . import VERSION
from .conversion import MAX_DOCUMENTS, MAX_PAGES_TOTAL, nettoyer_diapos

journal_technique = logging.getLogger("patiento")

CIVILITES = {"Mme": ("Madame", "attendue"), "M.": ("Monsieur", "attendu")}
NOM_VALIDE = re.compile(r"^[^\W\d_](?:[^\W\d_]|[ '’.\-]){0,39}$")
NUMERO_VALIDE = re.compile(r"^[0-9A-Za-z-]{1,10}$")
FORMATS_APPEL = ("civilite_nom", "initiale_nom", "numero")
CHOIX = {"format_appel": FORMATS_APPEL, "annonce_vocale": ("complete", "salle", "aucune")}
MAX_ATTENTE = 20
DELAI_DOUBLON = 10   # secondes : un même appel renvoyé juste après son passage est ignoré
HEURE_VALIDE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

# Change à chaque démarrage : les écrans se rechargent après une mise à jour.
VERSION_APPLICATION = f"{VERSION}-{uuid.uuid4().hex[:8]}"
DEFAULT_CONFIG = {
    "cabinet": "Maison de santé",
    # Une salle = un cabinet de consultation. À adapter dans la page Contenus.
    "salles": [{"salle": str(i), "pole": "", "praticien": ""} for i in range(1, 4)],
    "messages": [],
    "duree_appel": 25,        # secondes d'affichage plein écran par appel
    "duree_diapo": 10,        # secondes par diapositive
    "duree_historique": 5,    # minutes pendant lesquelles un appel reste listé
    "horaires": {"debut": "08:00", "fin": "21:00"},
    "format_appel": "civilite_nom",   # civilite_nom | initiale_nom | numero
    "afficher_pole_praticien": False,
    "afficher_recents": False,
    "annonce_vocale": "complete",     # complete | salle | aucune
    "verrouillage_minutes": 5,        # minutes avant verrouillage d'une session (1 à 30)
    "diaporama": {"documents": []},  # [{id, fichiers, source, date}], dans l'ordre de passage
}


# --------------------------------------------------------------------------
# Synthèse vocale (facultative)
# --------------------------------------------------------------------------
class Voix:
    """Voix Piper chargée en mémoire ; l'audio n'est jamais écrit sur disque."""

    def __init__(self, modele):
        self.voice = None
        self.lock = threading.Lock()
        if not modele:
            return
        try:
            from piper import PiperVoice  # type: ignore
            self.voice = PiperVoice.load(modele)
            journal_technique.info("Voix chargée : %s", Path(modele).name)
        except (ImportError, OSError, ValueError, RuntimeError) as exc:  # Piper est facultatif
            journal_technique.warning("Voix indisponible (%s) : la synthèse du navigateur sera utilisée.", exc)

    @property
    def active(self):
        return self.voice is not None

    def synthetiser(self, texte):
        buf = io.BytesIO()
        with self.lock, wave.open(buf, "wb") as wav:
            if hasattr(self.voice, "synthesize_wav"):
                self.voice.synthesize_wav(texte, wav)
            else:  # anciennes versions de piper-tts
                self.voice.synthesize(texte, wav)
        return buf.getvalue()



# --------------------------------------------------------------------------
# État de l'application
# --------------------------------------------------------------------------
def charger_config(fichier):
    config = copy.deepcopy(DEFAULT_CONFIG)
    if fichier.exists():
        try:
            config.update(json.loads(fichier.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            journal_technique.warning("config.json illisible (%s), valeurs par défaut utilisées.", exc)
    config["diaporama"] = {"documents": documents_diaporama(config.get("diaporama"))}
    return config


def documents_diaporama(d):
    """Liste des documents ; une configuration d'avant la 2.1 (un seul diaporama) en devient un."""
    if not isinstance(d, dict):
        return []
    if isinstance(d.get("documents"), list):
        return d["documents"]
    if d.get("version"):
        return [{"id": d["version"], "fichiers": list(d.get("fichiers") or []),
                 "source": d.get("source", ""), "date": d.get("date", "")}]
    return []


def composer_appel(format_appel, civilite, nom, precision, numero, prononciation, salle=""):
    """Textes d'un appel : identite (listes), phrase (écran), suite (après l'identité), vocal_complet."""
    if format_appel == "numero":
        if not NUMERO_VALIDE.match(numero):
            raise ValueError("Numéro invalide (10 caractères maximum : chiffres, lettres, tiret).")
        identite, suite = f"N° {numero}", f", salle {salle}"
        vocal = f"Numéro {numero}{suite}."
    elif format_appel == "initiale_nom":
        if not precision:
            raise ValueError("Indiquez l'initiale du prénom.")
        identite, suite = f"{precision}. {nom}", f", salle {salle}"
        vocal = f"{precision}. {prononciation or nom}{suite}."
    elif format_appel == "civilite_nom":
        if civilite not in CIVILITES:
            raise ValueError("Choisissez M. ou Mme.")
        mot, accord = CIVILITES[civilite]
        identite = f"{civilite} {nom}" + (f" {precision}." if precision else "")
        suite = f" est {accord} en salle {salle}"
        vocal = f"{mot} {prononciation or nom}{suite}."
    else:
        raise ValueError("Format d'appel inconnu.")
    return {"identite": identite, "phrase": identite + suite, "suite": suite, "vocal_complet": vocal}


def normaliser_nom(nom):
    nom = unicodedata.normalize("NFC", nom)
    nom = re.sub(r"\s+", " ", nom.replace("’", "'").strip())
    if nom.islower() or nom.isupper():
        nom = re.sub(r"[^\s\-'’.]+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), nom)
    return nom


class Store:
    def __init__(self, voix, data_dir):
        self.data_dir = Path(data_dir)
        self.config_file = self.data_dir / "config.json"
        self.slides_dir = self.data_dir / "diapos"
        self.cond = threading.Condition()
        self.version = 0
        self.config = charger_config(self.config_file)
        self.voix = voix
        self.attente = []        # appels en attente d'affichage
        self.actuel = None       # appel affiché en plein écran
        self.recents = []        # appels déjà affichés (plus récent en premier)
        self.audio = {}          # cache audio par appel, en mémoire uniquement
        self.conversion = {"etat": "inactif", "message": ""}

    # -- utilitaires -------------------------------------------------------
    def _change(self):
        self.version += 1
        self.cond.notify_all()

    def _enregistrer(self, config=None):
        """Écrit `config` (par défaut la configuration en cours). Les modifications écrivent
        d'abord leur copie, puis la mettent en mémoire : un échec d'écriture n'applique rien."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.config_file.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(self.config if config is None else config, ensure_ascii=False, indent=2))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o640)
        os.replace(tmp, self.config_file)

    def _salle(self, numero):
        for s in self.config["salles"]:
            if s["salle"] == numero:
                return s
        return None

    def _appel_public(self, appel):
        if appel is None:
            return None
        salle = self._salle(appel["salle"]) or {}
        public = {k: appel[k] for k in ("id", "salle", "civilite", "nom", "precision",
                                         "statut", "cree", "affiche_a", "passage", "suite")}
        public["praticien"] = salle.get("praticien", "")
        public["pole"] = salle.get("pole", "")
        public["identite"] = appel["identite"]
        public["phrase"] = appel["phrase"]
        public["vocal"] = self._vocal(appel)
        if appel["statut"] == "affiche":
            public["fin"] = appel["affiche_a"] + self.config["duree_appel"]
        return public

    def _vocal(self, appel):
        choix = self.config.get("annonce_vocale", "complete")
        if choix == "aucune":
            return ""
        return f"Patient attendu en salle {appel['salle']}." if choix == "salle" else appel["vocal"]

    def salles_permises(self, acces):
        """Salles accessibles (None = toutes) : celles du poste qui existent encore."""
        if acces.salles is None:
            return None
        return acces.salles & {s["salle"] for s in self.config["salles"]}

    def _trouver(self, appel_id):
        if self.actuel and self.actuel["id"] == appel_id:
            return self.actuel
        for liste in (self.attente, self.recents):
            for a in liste:
                if a["id"] == appel_id:
                    return a
        return None

    def etat_public(self, acces):
        """État filtré selon l'accès : l'écran ne reçoit que ce que la TV affiche, les autres
        rôles les appels de leurs salles, sans le texte de l'annonce vocale."""
        documents = self.config["diaporama"]["documents"]
        images = [f"/diapos/{doc['id']}/{f}" for doc in documents for f in doc["fichiers"]]
        permises = self.salles_permises(acces)
        ecran = acces.role == "ecran"

        def vue(appel):
            public = self._appel_public(appel)
            if not ecran:
                del public["vocal"]
            elif not self.config["afficher_pole_praticien"]:
                del public["praticien"], public["pole"]
            return public

        visibles = lambda appels: [vue(a) for a in appels if a is not None and (permises is None or a["salle"] in permises)]
        c = self.config
        return {
            "version": self.version,
            "version_application": VERSION_APPLICATION,
            "verrouille": bool(acces.verrouille),
            "maintenant": time.time(),
            "cabinet": c["cabinet"],
            "salles": [s for s in c["salles"] if permises is None or s["salle"] in permises],
            "messages": c["messages"],
            "duree_appel": c["duree_appel"],
            "duree_diapo": c["duree_diapo"],
            "duree_historique": c["duree_historique"],
            "horaires": c["horaires"],
            "format_appel": c["format_appel"],
            "afficher_pole_praticien": c["afficher_pole_praticien"],
            "afficher_recents": c["afficher_recents"],
            "annonce_vocale": c["annonce_vocale"],
            "verrouillage_minutes": c["verrouillage_minutes"],
            # version : change à chaque ajout, retrait ou changement d'ordre, et l'écran repart.
            "diaporama": {"version": "|".join(doc["id"] for doc in documents), "images": images,
                          "documents": [{"id": doc["id"], "source": doc["source"], "date": doc["date"],
                                         "pages": len(doc["fichiers"]),
                                         "apercu": f"/diapos/{doc['id']}/{doc['fichiers'][0]}" if doc["fichiers"] else ""}
                                        for doc in documents]},
            "conversion": self.conversion,
            "actuel": (visibles([self.actuel]) or [None])[0],
            "attente": [] if ecran else visibles(self.attente),
            "recents": [] if ecran and not c["afficher_recents"] else visibles(self.recents),
            "voix_serveur": self.voix.active,
        }

    # -- boucle de planification ---------------------------------------------
    def boucle(self):
        while True:
            time.sleep(0.5)
            self.avancer()

    def avancer(self, maintenant=None):
        """Fait avancer la file ; `maintenant` est une heure monotone (time.monotonic)."""
        with self.cond:
            if maintenant is None:
                maintenant = time.monotonic()
            change = False
            if self.actuel and maintenant - self.actuel["affiche_mono"] >= self.config["duree_appel"]:
                self.actuel["statut"] = "termine"
                self.actuel["termine_mono"] = maintenant
                self.recents.insert(0, self.actuel)
                self.actuel = None
                change = True
            if self.actuel is None and self.attente:
                appel = self.attente.pop(0)
                appel["statut"] = "affiche"
                appel["affiche_mono"] = maintenant
                appel["affiche_a"] = time.time()
                appel["passage"] += 1
                self.actuel = appel
                change = True
            limite = maintenant - self.config["duree_historique"] * 60
            garder = [a for a in self.recents if a["affiche_mono"] >= limite]
            if len(garder) != len(self.recents):
                for a in self.recents:
                    if a not in garder:
                        self.audio.pop(a["id"], None)
                self.recents = garder
                change = True
            if change:
                self._change()

    # -- actions des praticiens ----------------------------------------------
    def appeler(self, salle, civilite, nom, precision, numero="", discret=False, prononciation=""):
        salle = str(salle).strip()
        nom = normaliser_nom(str(nom))
        precision = "".join(c for c in str(precision or "") if c.isalpha())[:1].upper()
        numero = str(numero or "").strip()
        prononciation = re.sub(r"\s+", " ", str(prononciation or "")).strip()
        format_appel = "numero" if discret else self.config.get("format_appel", "civilite_nom")
        if format_appel == "numero":  # le vrai nom n'est ni validé ni conservé
            nom = civilite = precision = prononciation = ""
        elif not NOM_VALIDE.match(nom):
            raise ValueError("Nom invalide (lettres, espaces, tirets, apostrophes et points, 40 caractères maximum).")
        if prononciation and not NOM_VALIDE.match(prononciation):
            raise ValueError("Prononciation invalide (lettres uniquement, 40 caractères maximum).")
        with self.cond:
            if self._salle(salle) is None:
                raise ValueError("Salle inconnue.")
            textes = composer_appel(format_appel, civilite, nom, precision, numero, prononciation, salle)
            if format_appel != "civilite_nom":
                civilite = ""  # champ inutilisé dans ce format : jamais conservé ni diffusé
            cle = (salle, textes["identite"])
            meme = lambda a: a and (a["salle"], a["identite"]) == cle
            for a in self.attente:
                if meme(a):  # déjà dans la file : rien à ajouter
                    return self._appel_public(a)
            maintenant = time.monotonic()
            if meme(self.actuel):  # déjà à l'écran : on rejoue l'annonce au lieu de le remettre dans la file
                self.actuel["affiche_mono"] = maintenant
                self.actuel["affiche_a"] = time.time()
                self.actuel["passage"] += 1
                self._change()
                return self._appel_public(self.actuel)
            for a in self.recents:  # renvoi involontaire juste après le passage
                if meme(a) and maintenant - a["termine_mono"] < DELAI_DOUBLON:
                    return self._appel_public(a)
            if len(self.attente) >= MAX_ATTENTE:
                raise ValueError("La file d'appels est pleine, réessayez dans quelques instants.")
            appel = {
                "id": uuid.uuid4().hex[:12],
                "salle": salle,
                "civilite": civilite,
                "nom": nom,
                "precision": precision,
                "identite": textes["identite"],
                "phrase": textes["phrase"],
                "suite": textes["suite"],
                "vocal": textes["vocal_complet"],  # peut contenir la prononciation (repli voix du navigateur) ; seul le champ prononciation reste interne
                "statut": "attente",
                "cree": time.time(),
                "affiche_a": 0,
                "affiche_mono": 0,
                "termine_mono": 0,
                "passage": 0,
            }
            self.attente.append(appel)
            self._change()
            public = self._appel_public(appel)
        if self.voix.active:
            threading.Thread(target=self.audio_appel, args=(appel["id"],), daemon=True).start()
        return public

    def rappeler(self, appel_id):
        with self.cond:
            appel = self._trouver(appel_id)
            if appel is None:
                raise KeyError("Appel introuvable.")
            if appel["statut"] == "affiche":
                appel["affiche_mono"] = time.monotonic()
                appel["affiche_a"] = time.time()
                appel["passage"] += 1
            elif appel["statut"] == "termine":
                self.recents.remove(appel)
                appel["statut"] = "attente"
                self.attente.append(appel)
            self._change()
            return self._appel_public(appel)

    def annuler(self, appel_id):
        with self.cond:
            appel = self._trouver(appel_id)
            if appel is None:
                raise KeyError("Appel introuvable.")
            if appel is self.actuel:
                self.actuel = None
            elif appel in self.attente:
                self.attente.remove(appel)
            else:
                self.recents.remove(appel)
            self.audio.pop(appel_id, None)
            self._change()

    def audio_appel(self, appel_id):
        with self.cond:
            appel = self._trouver(appel_id)
            if appel is None or not self.voix.active:
                return None
            if appel_id in self.audio:
                return self.audio[appel_id]
            texte = self._vocal(appel)
            if not texte:
                return None
        donnees = self.voix.synthetiser(texte)
        with self.cond:
            if self._trouver(appel_id) is not None:
                self.audio[appel_id] = donnees
        return donnees

    # -- contenus et réglages -------------------------------------------------
    def ajouter_message(self, texte, jusqu_au):
        texte = re.sub(r"\s+", " ", str(texte)).strip()
        if not 1 <= len(texte) <= 200:
            raise ValueError("Le message doit faire entre 1 et 200 caractères.")
        jusqu_au = str(jusqu_au or "").strip()
        if jusqu_au:
            try:
                date.fromisoformat(jusqu_au)
            except ValueError:
                raise ValueError("Date de fin invalide (format AAAA-MM-JJ).") from None
        with self.cond:
            aujourdhui = date.today().isoformat()
            c = copy.deepcopy(self.config)
            c["messages"] = [m for m in c["messages"] if not m.get("jusqu_au") or m["jusqu_au"] >= aujourdhui]
            c["messages"].append({"id": uuid.uuid4().hex[:8], "texte": texte, "jusqu_au": jusqu_au})
            self._enregistrer(c)
            self.config = c
            self._change()

    def supprimer_message(self, message_id):
        with self.cond:
            c = copy.deepcopy(self.config)
            c["messages"] = [m for m in c["messages"] if m["id"] != message_id]
            self._enregistrer(c)
            self.config = c
            self._change()

    def definir_salles(self, salles):
        propres, vues = [], set()
        for s in salles:
            numero = re.sub(r"\s+", " ", str(s.get("salle", ""))).strip()[:10]
            praticien = re.sub(r"\s+", " ", str(s.get("praticien", ""))).strip()[:60]
            pole = re.sub(r"\s+", " ", str(s.get("pole", ""))).strip()[:40]
            if not numero:
                continue
            if numero in vues:
                raise ValueError(f"La salle « {numero} » apparaît deux fois.")
            vues.add(numero)
            propres.append({"salle": numero, "pole": pole, "praticien": praticien})
        if not propres:
            raise ValueError("Il faut au moins une salle.")
        with self.cond:
            c = copy.deepcopy(self.config)
            c["salles"] = propres
            self._enregistrer(c)
            self.config = c
            self._change()

    def definir_reglages(self, donnees):
        with self.cond:
            c = copy.deepcopy(self.config)  # tout est validé sur la copie, puis remplacé d'un coup
            if "cabinet" in donnees:
                c["cabinet"] = re.sub(r"\s+", " ", str(donnees["cabinet"])).strip()[:80]
            for cle, mini, maxi in (("duree_appel", 5, 120), ("duree_diapo", 3, 120),
                                    ("duree_historique", 1, 30), ("verrouillage_minutes", 1, 30)):
                if cle in donnees:
                    try:
                        c[cle] = max(mini, min(maxi, int(donnees[cle])))
                    except (TypeError, ValueError, OverflowError):
                        raise ValueError("Les durées doivent être des nombres entiers.") from None
            for cle, valeurs in CHOIX.items():
                if cle in donnees:
                    if donnees[cle] not in valeurs:
                        raise ValueError(f"Valeur invalide pour « {cle} ».")
                    c[cle] = donnees[cle]
            for cle in ("afficher_pole_praticien", "afficher_recents"):
                if cle in donnees:
                    if not isinstance(donnees[cle], bool):
                        raise ValueError(f"« {cle} » doit être vrai ou faux.")
                    c[cle] = donnees[cle]
            if "horaires" in donnees:
                h = donnees["horaires"]
                if not isinstance(h, dict):
                    raise ValueError("Horaires invalides (format HH:MM).")
                debut, fin = str(h.get("debut", "")), str(h.get("fin", ""))
                if not (HEURE_VALIDE.match(debut) and HEURE_VALIDE.match(fin)):
                    raise ValueError("Horaires invalides (format HH:MM).")
                c["horaires"] = {"debut": debut, "fin": fin}
            self._enregistrer(c)
            self.config = c
            self.audio.clear()  # le texte de l'annonce dépend du réglage
            self._change()

    def supprimer_diaporama(self):
        with self.cond:
            self.config["diaporama"] = {"documents": []}
            self.conversion = {"etat": "inactif", "message": ""}
            self._enregistrer()
            self._change()
        nettoyer_diapos(self.slides_dir, garder=set())

    def supprimer_document(self, doc_id):
        with self.cond:
            documents = self.config["diaporama"]["documents"]
            if not any(doc["id"] == doc_id for doc in documents):
                raise KeyError(doc_id)  # l'identifiant vient du client : jamais utilisé comme chemin
            self.config["diaporama"]["documents"] = [doc for doc in documents if doc["id"] != doc_id]
            garder = {doc["id"] for doc in self.config["diaporama"]["documents"]}
            self.conversion = {"etat": "inactif", "message": ""}
            self._enregistrer()
            self._change()
        nettoyer_diapos(self.slides_dir, garder=garder)

    def ordonner_documents(self, ids):
        with self.cond:
            documents = {doc["id"]: doc for doc in self.config["diaporama"]["documents"]}
            if not isinstance(ids, list) or len(ids) != len(documents) or set(ids) != set(documents):
                raise ValueError("Ordre invalide : actualisez la page et réessayez.")
            self.config["diaporama"]["documents"] = [documents[i] for i in ids]
            self._enregistrer()
            self._change()

    def etat_conversion(self, etat, message):
        with self.cond:
            self.conversion = {"etat": etat, "message": message}
            self._change()

    def fin_conversion(self, version, fichiers, nom_origine):
        """Ajoute le document converti à la fin du diaporama (ValueError si une limite est dépassée)."""
        with self.cond:
            documents = self.config["diaporama"]["documents"]
            if len(documents) >= MAX_DOCUMENTS:
                raise ValueError(f"{MAX_DOCUMENTS} documents au maximum : retirez-en un d'abord.")
            if sum(len(doc["fichiers"]) for doc in documents) + len(fichiers) > MAX_PAGES_TOTAL:
                raise ValueError(f"Le diaporama dépasserait {MAX_PAGES_TOTAL} diapositives : retirez un document d'abord.")
            documents.append({"id": version, "fichiers": fichiers, "source": nom_origine,
                              "date": time.strftime("%d/%m/%Y à %H:%M")})
            self._enregistrer()
            self.conversion = {"etat": "ok", "message": f"« {nom_origine} » ajouté : {len(fichiers)} diapositive(s)."}
            self._change()
