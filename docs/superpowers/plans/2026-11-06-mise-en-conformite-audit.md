# Mise en conformité avec l'audit : plan de réalisation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** rendre Patiento vierge et conforme à l'audit du 4 novembre 2026, avec une autorisation par poste, un affichage discret par défaut et un installeur Linux générique.

**Architecture :** un programme Python sans dépendance, découpé en un petit paquet `patiento/` derrière `server.py`. Chaque requête est résolue en un objet `Acces` qui filtre l'état et les actions. Les pages passent sous CSP stricte, et le kiosque devient un service `cage` + Chromium sous un compte sans droits.

**Tech Stack :** Python 3.9+ (bibliothèque standard), `unittest`, HTML/CSS/JS vanilla, systemd, `cage`, `bubblewrap`, `nftables`.

**Spec :** `docs/superpowers/specs/2026-11-06-mise-en-conformite-audit-design.md`

## Global Constraints

- `CLAUDE.md` et `memory.md` restent la référence : tout en français (code, messages, commits), bibliothèque standard, aucune ressource externe, données fictives, jamais `innerHTML` avec des données, couleurs par variables CSS, tailles TV en `vh`/`vw`.
- Python 3.9 minimum : pas de `match`, pas d'annotation `X | Y` évaluée à l'exécution. Piper reste importé dans un `try`.
- Aucun nom de patient sur disque, dans `journal.log`, dans un cookie, ni sur la sortie d'erreur.
- Code, README et `DEFAULT_CONFIG` neutres : `grep -rniI "lamotte\|beuvron\|hisense\|kiné+4000\|delijster\|icloud"` hors `structures/`, `docs/superpowers/`, `CLAUDE.md`, `memory.md` et `.git` ne renvoie rien. `docs/superpowers/` ne part jamais en public, comme `structures/`.
- Travail sur la branche `conformite-audit`. Commits locaux uniquement : **aucun `git push`** sans demande d'Alan, et aucune publication sur `patiento-app`.
- `README.md` et `docs/manuel-utilisateur.md` contiennent des modifications d'Alan non commitées : ne jamais les écraser ni les inclure dans un commit de code. Seule la tâche 15 les commite, après les avoir complétés.
- **Tout changement visuel est montré à Alan en captures avant d'être appliqué au dépôt** (Playwright, `chromium.launch()`, 1920×1080 pour `/ecran`, 1280×720 pour les pages PC).
- Commande de test : `python3 -m unittest discover -s tests -v`. Avant de rendre une tâche : `python3 -m py_compile server.py patiento/*.py`.

## Review Focus

1. **Mise à jour d'une installation existante** : une ancienne configuration (salles sans `pole`, diaporama issu d'un PowerPoint, aucun fichier `postes.json`) démarre, garde ses salles et son diaporama, et reçoit les réglages discrets. Test en tâche 3.
2. **`postes.json` corrompu ou illisible** : aucun accès ne s'ouvre par erreur ; l'écran local continue, les autres postes sont refusés, un message clair va dans la console. Test en tâche 4.
3. **Dernier administrateur révoqué** : la révocation est refusée. `--code-admin` reste le secours si l'appareil est perdu. Test en tâche 4.
4. **Nom de patient sur un chemin d'erreur** : appel refusé, file pleine, salle inconnue, session verrouillée : ni `journal.log`, ni la sortie d'erreur ne contiennent le nom. Test en tâche 7.
5. **Salle supprimée alors qu'un poste ou un appel y est rattaché** : pas d'exception, l'appel en cours se termine, le poste perd cette salle sans perdre les autres. Test en tâche 6.

---

## Structure des fichiers

| Fichier | Rôle |
| --- | --- |
| `server.py` | point d'entrée : variables d'environnement, `--code-admin`, ouverture des ports |
| `patiento/__init__.py` | `VERSION` |
| `patiento/etat.py` | `DEFAULT_CONFIG`, `charger_config`, `normaliser_nom`, `composer_appel`, `Voix`, `Store` |
| `patiento/postes.py` | `Acces`, `Postes` : codes, jetons, utilisateurs, sessions, verrouillage |
| `patiento/journal.py` | `Journal` : actions sans nom de patient, rotation |
| `patiento/conversion.py` | contrôle des fichiers, `convertir_diaporama`, `bubblewrap` |
| `patiento/http.py` | `Application`, `Handler`, `RedirectionHttps`, serveurs, en-têtes, limites |
| `tests/` | `aide.py` (serveur de test) et un fichier `test_*.py` par sujet |
| `static/js/`, `static/css/` | scripts et styles sortis des pages ; nouvelle page `static/autoriser.html` |
| `installer/` | `install.sh`, `certificats.sh`, `patiento-tv`, `piper-<arch>.txt` |
| `docs/conformite/` | modèles neutres pour la structure |
| `SECURITY.md`, `CHANGELOG.md`, `.github/workflows/qualite.yml` | qualité du projet |

---

## Phase 1 : serveur

### Tâche 1 : découper `server.py` sans changer le comportement

**Files :**
- Create : `patiento/__init__.py`, `patiento/etat.py`, `patiento/conversion.py`, `patiento/http.py`, `tests/__init__.py`, `tests/aide.py`, `tests/test_demarrage.py`
- Modify : `server.py`

**Interfaces :**
- Produces : `Application(data_dir: Path, voix=None, hotes=(), adresses_locales=("127.0.0.1", "::1"))` avec `.store`, `.data_dir` ; `Handler.app` remplace `Handler.store`. `tests.aide.ServeurTest(locaux=True)` est un gestionnaire de contexte qui crée un dossier temporaire, écoute sur le port 0 et offre `.requete(methode, chemin, corps=None, entetes=None) -> (statut, entetes, corps)`. Avec `locaux=False`, `adresses_locales=()`, ce qui simule un poste distant.

- [ ] **Step 1 : créer la branche** : `git switch -c conformite-audit`. Les modifications non commitées d'Alan suivent, sans être ajoutées.
- [ ] **Step 2 : écrire `test_demarrage.py`** : `GET /api/etat` renvoie 200 avec `salles` ; `POST /api/appel` puis `/api/rappel` puis `/api/annulation` donnent 201, 200, 200 ; `GET /ecran` renvoie 200.
- [ ] **Step 3 : vérifier l'échec** : `python3 -m unittest tests.test_demarrage -v`. Attendu : `ModuleNotFoundError: patiento`.
- [ ] **Step 4 : déplacer le code** sans le réécrire, selon le tableau ci-dessus. `SLIDES_DIR`, `CONFIG_FILE` et `TLS_DIR` deviennent des attributs dérivés de `data_dir`. `convertir_diaporama` reçoit des rappels `sur_etat(etat, message)` et `sur_fin(version, fichiers, nom)`, sans méthode privée de `Store`.
- [ ] **Step 5 : vérifier** : tests au vert, puis `python3 server.py` et les `curl` de `CLAUDE.md`.
- [ ] **Step 6 : commit** : `Découpage du serveur en paquet patiento, sans changement de comportement`.

### Tâche 2 : formats d'appel, noms Unicode, doublons, file bornée, horloge

**Files :** Modify `patiento/etat.py` ; Test `tests/test_appels.py`

**Interfaces :**
- Produces : `composer_appel(format_appel, civilite, nom, precision, numero, prononciation) -> dict` avec `identite`, `phrase`, `suite`, `vocal_complet`. `Store.appeler(salle, civilite, nom, precision, numero="", discret=False, prononciation="")`. `Store.avancer(maintenant=None)`, extrait de `boucle`, testable. `MAX_ATTENTE = 20`. `NOM_VALIDE = r"^[^\W\d_](?:[^\W\d_]|[ '’.\-]){0,39}$"`.

- [ ] **Step 1 : écrire les tests** :

```python
NOMS = ["Łukasz", "Şahin", "Dvořák", "Nguyễn", "Đặng", "Zażółć", "St. Jean", "محمد", "Иванов"]
# chacun accepté par Store.appeler ; "M4rtin" et "" refusés (ValueError)
composer_appel("civilite_nom", "Mme", "Martin", "", "", "")
# identite "Mme Martin", phrase "Mme Martin est attendue en salle 3" (après salle),
# vocal_complet "Madame Martin est attendue en salle 3."
composer_appel("initiale_nom", "", "Martin", "J", "", "")   # "J. Martin", phrase "J. Martin, salle 3"
composer_appel("numero", "", "", "", "12", "")              # "N° 12", vocal "Numéro 12, salle 3."
```

Autres tests :
- `initiale_nom` sans initiale, ou `numero` hors de `^[0-9A-Za-z-]{1,10}$` : `ValueError`.
- `discret=True` impose le format `numero`, quel que soit le réglage.
- `prononciation` remplace le nom dans `vocal_complet` seulement.
- 21e appel en attente : `ValueError("La file d'appels est pleine, réessayez dans quelques instants.")`.
- Même appel renvoyé moins de 10 s après son passage dans les récents : pas de nouvel appel ; après 10 s, nouvel appel.
- Un saut de `time.time()` ne change pas la fin d'un appel, car `avancer` compare `affiche_mono`.

- [ ] **Step 2 : vérifier l'échec** : `python3 -m unittest tests.test_appels -v`.
- [ ] **Step 3 : implémenter**. La clé de doublon devient `(salle, identite)`. Chaque appel garde `affiche_mono` (interne) et `affiche_a` (heure murale, envoyée aux pages). `prononciation` n'entre jamais dans `_appel_public`.
- [ ] **Step 4 : vérifier** : tests au vert.
- [ ] **Step 5 : commit** : `Formats d'appel, noms Unicode, file bornée et durées monotones`.

### Tâche 3 : réglages atomiques, valeurs discrètes, configuration vierge

**Files :** Modify `patiento/etat.py`, `data/config.example.json` ; Test `tests/test_reglages.py`

**Interfaces :**
- Produces, avec ces valeurs par défaut dans `DEFAULT_CONFIG` : `format_appel="civilite_nom"`, `afficher_pole_praticien=False`, `afficher_recents=False`, `annonce_vocale="complete"`, `verrouillage_minutes=5` (1 à 30), et `salles` valant les salles `"1"`, `"2"`, `"3"` avec `pole=""`.

- [ ] **Step 1 : écrire les tests** :
  - Réglages avec horaires invalides : `ValueError`, `duree_appel` inchangée.
  - `horaires` en texte : `ValueError`.
  - Valeur hors liste pour `format_appel` ou `annonce_vocale` : `ValueError`.
  - Ancienne configuration (salles sans `pole`, diaporama avec `source="x.pptx"`) : salles et diaporama conservés, et `afficher_recents` vaut `False`.
  - `config.json` créé en mode 640 (`stat.S_IMODE`).
  - `DEFAULT_CONFIG` ne contient que 3 salles et aucun pôle.
- [ ] **Step 2 : vérifier l'échec**.
- [ ] **Step 3 : implémenter** : `definir_reglages` valide sur `copy.deepcopy` puis remplace d'un coup ; `os.umask(0o027)` dans `server.py:main`, et `chmod 640` explicite dans `_enregistrer`.
- [ ] **Step 4 : vérifier** : tests au vert.
- [ ] **Step 5 : commit** : `Réglages validés avant application, valeurs discrètes et configuration vierge`.

### Tâche 4 : postes, codes d'autorisation, révocation

**Files :** Create `patiento/postes.py` ; Modify `server.py` ; Test `tests/test_postes.py`

**Interfaces :**
- Produces :

```python
Acces = namedtuple("Acces", "poste_id nom role salles utilisateur verrouille jeton_csrf")
# salles : frozenset, ou None pour « toutes » ; role : praticien, secretariat, admin, ecran
ACCES_ECRAN = Acces(None, "Écran", "ecran", None, None, False, "")

class Postes:
    def __init__(self, data_dir: Path)
    def creer_code(self, nom, role, salles, partage=False, titulaire="") -> str   # 8 caractères, 15 min
    def consommer_code(self, code) -> str                                         # renvoie le jeton ; ValueError si invalide
    def acces(self, jeton) -> Optional[Acces]
    def lister(self) -> list                                                      # sans empreinte
    def revoquer(self, poste_id) -> None
def creer_code_admin(data_dir: Path) -> str                                       # fichier dans DATA/codes-admin/
```

- [ ] **Step 1 : écrire les tests** :
  - Un code se consomme une seule fois ; il expire après 15 minutes (horloge injectée) ; 5 essais faux l'annulent.
  - `postes.json` est en 600 et ne contient ni le jeton ni le code en clair (recherche du texte exact).
  - `acces(jeton)` donne le rôle et les salles ; après `revoquer`, il renvoie `None`.
  - `revoquer` sur le dernier `admin` : `ValueError`.
  - `postes.json` corrompu : `acces` renvoie `None` pour tout jeton, et aucune exception au démarrage.
  - `creer_code_admin` écrit un fichier lu et supprimé par `consommer_code` (rôle `admin`, salles `None`).
- [ ] **Step 2 : vérifier l'échec**.
- [ ] **Step 3 : implémenter** : `secrets.token_urlsafe` pour le jeton et `secrets.choice` sur un alphabet sans ambiguïté (sans `0O1IL`) pour le code ; `hashlib.sha256` pour les empreintes ; écriture atomique comme `_enregistrer` ; verrou propre à `Postes`. Le dernier accès est mis à jour au jour près. Un `postes.json` illisible n'est jamais écrasé : il passe en lecture seule, et un message part sur la console.
- [ ] **Step 4 : ajouter `python3 server.py --code-admin`** dans `server.py` : affiche le code puis quitte.
- [ ] **Step 5 : vérifier** : tests au vert.
- [ ] **Step 6 : commit** : `Autorisation par poste : codes à usage unique et révocation`.

### Tâche 5 : utilisateurs et verrouillage sur PC partagé

**Files :** Modify `patiento/postes.py` ; Test `tests/test_sessions.py`

**Interfaces :**
- Produces :

```python
Postes.creer_utilisateur(nom, salles, code) -> str
Postes.definir_code(utilisateur_id, code) -> None
Postes.supprimer_utilisateur(utilisateur_id) -> None
Postes.ouvrir_session(jeton, utilisateur_id, code) -> str
Postes.fermer_session(jeton_session) -> None
Postes.acces(jeton, jeton_session=None, delai_minutes=5, toucher=False) -> Optional[Acces]
```

- [ ] **Step 1 : écrire les tests** :
  - Code hors de 4 à 6 chiffres : `ValueError`.
  - Le code n'est stocké que sous forme d'empreinte `pbkdf2_hmac` salée ; le texte exact est absent de `postes.json`.
  - Poste partagé sans session : `verrouille=True`, `salles=frozenset()`.
  - Avec session : `utilisateur` renseigné, `salles` = intersection du poste et de l'utilisateur.
  - Inactivité au-delà du délai : verrouillé. `toucher=True` (écriture) repousse l'échéance ; une lecture du flux ne la repousse pas.
  - Cinq codes faux : poste bloqué 5 minutes, même avec le bon code.
  - Un poste non partagé garde son titulaire comme `utilisateur`, sans session.
  - Les sessions disparaissent au redémarrage (elles restent en mémoire).
- [ ] **Step 2 : vérifier l'échec**.
- [ ] **Step 3 : implémenter** avec 200 000 itérations, `hmac.compare_digest`, et les sessions dans un dictionnaire en mémoire.
- [ ] **Step 4 : vérifier** : tests au vert.
- [ ] **Step 5 : commit** : `PC partagé : utilisateurs, code personnel et verrouillage après inactivité`.

### Tâche 6 : journal, résolution de l'accès, état filtré, nouvelles routes

**Files :** Create `patiento/journal.py` ; Modify `patiento/http.py`, `patiento/etat.py` ; Test `tests/test_acces.py`, `tests/test_csrf.py`, `tests/test_audit.py`

**Interfaces :**
- Consumes : `Postes` (tâches 4 et 5), `Application`, `ServeurTest` (tâche 1).
- Produces :
  - `Journal(data_dir).ecrire(poste, utilisateur, action, salle="")`, en `RotatingFileHandler`, environ 6 mois de conservation (10 Mo, 5 fichiers, purge par date au démarrage), `Journal.lire(limite=200) -> list`.
  - `Store.etat_public(acces)`, `Handler._acces() -> Optional[Acces]`.
  - Cookies : `patiento_poste` (`HttpOnly`, `SameSite=Strict`, `Secure` en HTTPS, 2 ans) et `patiento_session` (mêmes attributs, sans durée). En-tête d'écriture : `X-Patiento-Jeton`.
  - Routes :

| Méthode | Chemin | Accès | Corps |
| --- | --- | --- | --- |
| GET | `/autoriser` | public | page de saisie du code |
| POST | `/api/autoriser` | public, HTTPS ou local | `{code}` |
| GET | `/api/moi` | autorisé | `{nom, role, salles, utilisateur, verrouille, jeton_csrf}` |
| POST | `/api/session` | poste partagé | `{utilisateur, code}` |
| POST | `/api/session/fin` | poste partagé | `{}` |
| GET, POST | `/api/postes` | admin | `{nom, role, salles, partage, titulaire}`, réponse `{code, expire}` |
| POST | `/api/postes/revocation` | admin | `{id}` |
| POST | `/api/utilisateurs`, `/api/utilisateurs/code`, `/api/utilisateurs/suppression` | admin | `{nom, salles, code}`, `{id, code}`, `{id}` |
| GET | `/api/journal` | admin | |

- [ ] **Step 1 : écrire `test_acces.py`** (avec `locaux=False` sauf mention) :
  - `/api/etat`, `/evenements`, `/diapos/x`, `/raccourci/1.url`, `/api/voix/x`, `/appel` et `/contenus` sans cookie : API 401, pages 302 vers `/autoriser`.
  - `/static/commun.js` et `/certificat.crt` : pas de redirection vers `/autoriser`.
  - Local (`locaux=True`) sans cookie : rôle `ecran`, sans `attente` ; `recents` absent si `afficher_recents=False` ; `praticien` et `pole` retirés de l'appel si `afficher_pole_praticien=False`.
  - Local avec `Host: evil.example` : 403.
  - Un praticien de la salle 1 ne voit jamais un appel de la salle 2, ni sur `/api/etat` ni sur `/evenements`. `POST /api/appel`, `/api/rappel`, `/api/annulation` sur la salle 2 : 403.
  - `secretariat` : messages et diaporama autorisés, salles et réglages 403. `admin` : tout.
  - Poste partagé verrouillé : le flux n'envoie plus aucun appel dans les 5 s suivant l'échéance.
  - Poste révoqué : flux coupé et 401.
  - `/evenements?vue=ecran` : 403 pour un praticien, état réduit pour un admin.
  - **Salle supprimée** : un poste lié aux salles 1 et 2 garde la 1 ; un appel en cours sur la 2 se termine sans exception.
- [ ] **Step 2 : écrire `test_csrf.py`** :
  - `POST` en `text/plain` : 415.
  - `Origin` différent de `Host` : 403.
  - Sans `X-Patiento-Jeton` ou avec un mauvais jeton : 403.
  - `/api/diaporama` soumis aux mêmes contrôles d'origine et de jeton.
  - `Host: evil.example` sur `/raccourci/1.url` : 400.
  - Le cookie porte `HttpOnly` et `SameSite=Strict`.
- [ ] **Step 3 : écrire `test_audit.py`** : les tests 1 à 13 de l'annexe du document de conception qui ne sont pas déjà couverts, avec les résultats attendus de cette annexe.
- [ ] **Step 4 : ajouter `ServeurTest.autoriser(role, salles=None, partage=False) -> dict`** dans `tests/aide.py` (crée et consomme un code, renvoie les en-têtes de cookie et de jeton), puis adapter `test_demarrage.py` et les tests HTTP précédents, désormais soumis à l'autorisation. Vérifier l'échec des nouveaux tests.
- [ ] **Step 5 : implémenter**, en respectant ces règles :
  - Le cookie du poste passe avant le rôle local : un administrateur peut se connecter depuis la machine.
  - `Host` est accepté s'il vaut l'adresse locale de la connexion (`self.connection.getsockname()[0]`), `localhost` ou `127.0.0.1` pour une connexion locale, `hostname -s` et `hostname -s`.local, ou un nom de `APPEL_HOTES`. Le port est ignoré.
  - Le jeton CSRF est `hmac(secret, jeton_poste)`, avec `DATA/secret` en 600. `POST /api/autoriser` en est exempté mais garde le contrôle d'`Origin` et de JSON. `X-Patiento-Jeton` est exigé en plus du `Content-Type`.
  - Le flux relit l'accès à chaque réveil : `cond.wait(timeout=5)`, ping toutes les 15 s, fin de boucle si l'accès a disparu.
  - `RedirectionHttps` ajoute `/autoriser` au parcours `/certificat?suite=` et refuse `POST /api/autoriser` en clair depuis un poste distant.
  - `annonce_vocale` : `_appel_public` donne `vocal` selon le réglage (`complete`, `salle` = « Patient attendu en salle 3. », `aucune` = chaîne vide). Le cache audio est invalidé quand le réglage change.
  - Le journal écrit : autorisation, révocation, session ouverte ou fermée, code faux, appel, rappel, annulation, message, salles, réglages, diaporama. Jamais de nom de patient.
- [ ] **Step 6 : vérifier** : tous les tests au vert.
- [ ] **Step 7 : commit** : `Accès par poste sur toute l'API, état filtré, CSRF, Host et journal sans nom`.

### Tâche 7 : robustesse et en-têtes

**Files :** Modify `patiento/http.py`, `patiento/etat.py` ; Test `tests/test_robustesse.py`

**Interfaces :**
- Produces : `MAX_CONNEXIONS = 50` (les connexions locales ne comptent pas, pour que l'écran reste servi), `DELAI_SOCKET = 30`, `MAX_ECRITURES_MINUTE = 60` par poste (429), 10 essais par minute et par adresse sur `/api/autoriser`, 5 par minute sur `/api/session`.

- [ ] **Step 1 : écrire les tests** :
  - Une connexion qui n'envoie rien est fermée après `DELAI_SOCKET` (valeur réduite dans le test), et le flux SSE n'est pas coupé pour autant.
  - `Content-Length: -1` : 400 immédiat.
  - La 61e écriture en une minute : 429.
  - Une page HTML porte `Content-Security-Policy` avec `default-src 'self'` et `frame-ancestors 'none'`, plus `Referrer-Policy: no-referrer` ; l'API et le flux portent `Cache-Control: no-store`.
  - L'en-tête `Server` vaut exactement `Patiento`.
  - **Nom sur les chemins d'erreur** : appels avec le nom marqueur `Zzztestnom` refusés (salle inconnue, file pleine, session verrouillée, JSON cassé). Ensuite, ni `journal.log`, ni aucun fichier du dossier de données, ni la sortie d'erreur capturée ne contiennent `Zzztestnom`.
- [ ] **Step 2 : vérifier l'échec**.
- [ ] **Step 3 : implémenter** : `Handler.timeout = DELAI_SOCKET`, `version_string` surchargée, `sys_version = ""`. La limite se place dans `process_request` d'un `ServeurLimite(ThreadingHTTPServer)`, dont `ServeurHttps` hérite. Remplacer les `print` et les `except Exception` par `logging` et des exceptions précises ; `log_message` reste vide.
- [ ] **Step 4 : vérifier** : tests au vert.
- [ ] **Step 5 : commit** : `Délais, limites, en-têtes de sécurité et erreurs journalisées sans donnée patient`.

### Tâche 8 : dépôt limité aux PDF et images, conversion isolée

**Files :** Modify `patiento/conversion.py`, `patiento/http.py` ; Test `tests/test_conversion.py`

**Interfaces :**
- Produces : `controler_fichier(chemin: Path, ext: str) -> None` (`ValueError`), `commande_isolee(commande: list, travail: Path, exiger=False) -> list`, `MAX_PAGES = 100`, `MAX_TRAVAIL = 1024 ** 3`, `APPEL_ISOLATION=obligatoire` (posé par l'installeur).

- [ ] **Step 1 : écrire les tests** :
  - `.pptx` et `.odp` : 400, avec un message demandant d'exporter en PDF.
  - Un fichier `.pdf` contenant du texte, ou un `.png` qui n'a pas la bonne signature : `ValueError`.
  - Dépôt interdit à un praticien, permis à `secretariat`.
  - `commande_isolee` contient `--unshare-net`, et un seul `--bind` en écriture sur le dossier de travail.
  - Sans `bwrap` : la commande non isolée est renvoyée avec un avertissement ; avec `exiger=True`, `RuntimeError` et un message clair.
  - Avec `pdftoppm` présent (`skipUnless`), un PDF de test donne des PNG. PDF de 101 pages : refusé.
- [ ] **Step 2 : vérifier l'échec**.
- [ ] **Step 3 : implémenter** : `-l 101` sur `pdftoppm` pour détecter le dépassement ; `resource.setrlimit` (mémoire 1 Go, CPU 300 s, taille de fichier 1 Go) dans `preexec_fn`. Le code LibreOffice est supprimé. Une ancienne configuration garde ses PNG déjà convertis.
- [ ] **Step 4 : vérifier** : tests au vert.
- [ ] **Step 5 : commit** : `Dépôt limité aux PDF et images, conversion isolée par bubblewrap`.

---

## Phase 2 : pages

### Tâche 9 : sortir scripts et styles des pages, sans changement visuel

**Files :** Create `static/js/{accueil,appel,contenus,ecran,certificat}.js`, `static/css/{accueil,appel,contenus,ecran,certificat}.css` ; Modify les pages de `static/`, `static/commun.js`, `patiento/http.py`

**Interfaces :**
- Produces : `chargerAcces() -> Promise<moi>` et `envoyerJson`, qui ajoute `X-Patiento-Jeton`, dans `commun.js` ; `XMLHttpRequest` du dépôt idem.

- [ ] **Step 1 : capturer l'état avant** : Playwright dans un environnement virtuel du dossier temporaire de session (jamais dans le dépôt), toutes les pages, avec des données fictives.
- [ ] **Step 2 : déplacer** chaque `<style>` et `<script>` vers son fichier, et remplacer tous les attributs `style=` par des classes. Variables CSS et valeurs inchangées.
- [ ] **Step 3 : adapter l'en-tête** : `/certificat` reçoit l'exception `connect-src` nécessaire à son test vers HTTPS, et rien d'autre.
- [ ] **Step 4 : comparer** : captures identiques, console vide, aucune violation CSP sur chaque page.
- [ ] **Step 5 : commit** : `Scripts et styles sortis des pages pour une politique CSP stricte`.

### Tâche 10 : maquettes à valider par Alan

**Files :** aucun fichier du dépôt modifié ; captures dans le dossier temporaire de session.

- [ ] **Step 1 : produire les captures** des vraies pages, en injectant le rendu proposé (méthode de `memory.md`) : `/autoriser`, verrouillage du PC partagé (choix du nom et code), page d'appel dans les trois formats et case « Appel discret », section Postes et utilisateurs de Contenus, nouveaux réglages, dépôt PDF et image, écran TV avec et sans pôle et praticien, écran sans « Derniers appels ».
- [ ] **Step 2 : présenter les captures et attendre la validation d'Alan.** Ne pas continuer sans elle.

### Tâche 11 : appliquer les pages validées

**Files :** Create `static/autoriser.html`, `static/js/autoriser.js`, `static/css/autoriser.css` ; Modify `static/js/{appel,contenus,ecran}.js`, les pages et CSS concernées, `PAGES` dans `patiento/http.py`

**Interfaces :**
- Consumes : routes de la tâche 6, `chargerAcces`.
- Produces : côté écran, `version_application` dans l'état (via `patiento.__init__.VERSION` et un identifiant de démarrage).

- [ ] **Step 1 : page d'appel** : formulaire selon `format_appel`, case « Appel discret », champ facultatif de prononciation, écran de verrouillage et bouton de fermeture de session sur poste partagé. Choix limité aux salles de `moi.salles`.
- [ ] **Step 2 : Contenus** : sections selon le rôle, postes (ajout avec affichage du code, révocation), utilisateurs, journal, réglages de confidentialité avec l'avertissement sur le format, dépôt limité aux PDF et images.
- [ ] **Step 3 : écran TV** : `EventSource("/evenements?vue=ecran")`, affichage selon l'état reçu, `suite` vide géré, aucune voix si `vocal` est vide, rechargement si `version_application` change, rechargement à 3 h du matin si aucun appel n'est en cours.
- [ ] **Step 4 : vérifier avec Playwright** : console vide, aucune violation CSP, parcours complet avec le nom `Zzztestnom` : autorisation, appel, rappel, annulation, verrouillage, déverrouillage. Puis `grep -ri "Zzztestnom" <dossier de données>` ne renvoie rien.
- [ ] **Step 5 : commit** : `Pages : autorisation des postes, verrouillage, formats d'appel et réglages de confidentialité`.

---

## Phase 3 : installation

### Tâche 12 : installeur générique et poste kiosque

**Files :** Modify `installer/install.sh`, `installer/certificats.sh` ; Create `installer/patiento-tv`

**Interfaces :**
- Produces : services `patiento` et `patiento-kiosque`, compte `patiento-ecran`, commandes `/usr/local/sbin/patiento-admin` (lance `--code-admin` sous l'utilisateur du service) et `/usr/local/sbin/patiento-tv on|off`.

- [ ] **Step 1 : détection du système** : Raspberry Pi OS, Debian, Ubuntu via `/etc/os-release`. Chromium en snap : arrêt avec une explication. Autres systèmes : arrêt.
- [ ] **Step 2 : paquets** : retirer `libreoffice-impress` et les polices associées, ajouter `bubblewrap`, `cage`. Copier `server.py`, `patiento/`, `static/`. Poser `APPEL_ISOLATION=obligatoire`.
- [ ] **Step 3 : kiosque** : compte sans `sudo` ni mot de passe, `patiento-kiosque.service` (`PAMName=login`, `TTYPath=/dev/tty7`, `Restart=always`, `cage -s -- chromium --kiosk … http://localhost/ecran`), groupes `audio`, `video`, `render`. `systemctl set-default multi-user.target`. L'ancien autostart `appel-kiosque.desktop` et `appel-kiosque` sont retirés lors d'une mise à jour.
- [ ] **Step 4 : `patiento-tv`** : `cec-ctl` si disponible, sinon extinction de la sortie sous `cage` ; code de sortie et message clair si rien ne fonctionne. Minuteurs suivant les horaires par défaut, documentés.
- [ ] **Step 5 : premier administrateur** : si aucun admin n'existe, afficher le code et l'adresse `/autoriser` à la fin de l'installation.
- [ ] **Step 6 : messages neutres** : « Raspberry Pi » et « Pi » remplacés par « la machine » dans les scripts.
- [ ] **Step 7 : vérifier** : `bash -n installer/install.sh installer/certificats.sh installer/patiento-tv`.
- [ ] **Step 8 : commit** : `Installeur Linux générique et kiosque sous compte sans droits`.

### Tâche 13 : durcissement et chaîne d'installation

**Files :** Modify `installer/install.sh` ; Create `installer/piper-amd64.txt`, `installer/piper-arm64.txt`

- [ ] **Step 1 : service** : `MemoryMax`, `SystemCallFilter=@system-service`, `RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX`, `LimitCORE=0`, `UMask=0027`.
- [ ] **Step 2 : système** : `unattended-upgrades` ; table `nftables` propre à Patiento, chargée par son propre service, sans toucher à `/etc/nftables.conf`. Ports 80 et 443, plus SSH si `sshd` est actif, avec l'option `--reseau CIDR`. Swap disque désactivé et `zram-tools`, avec l'option `--garder-swap`.
- [ ] **Step 3 : voix** : version et empreintes de `piper-tts` (`pip --require-hashes`), une liste par architecture. URL du modèle sur une révision fixe, avec contrôle `sha256sum -c`. Générer les listes sur chaque architecture (tâche 14).
- [ ] **Step 4 : vérifier** : `bash -n installer/install.sh`.
- [ ] **Step 5 : commit** : `Durcissement du service et du système, voix Piper verrouillée par empreintes`.

### Tâche 14 : validation sur le Pi et sur une VM Debian

**Files :** corrections dans `installer/install.sh` selon les résultats ; Modify `README.md` (limites constatées), sans commit avant la tâche 15

- [ ] **Step 1 : demander à Alan** l'accès SSH au Pi et à une VM Debian (amd64), avec au minimum 8 Go de disque. Les données existantes du Pi peuvent être remplacées (accord d'Alan).
- [ ] **Step 2 : VM** : installation neuve, `systemctl status patiento`, `curl` HTTPS avec `--cacert`, pare-feu actif, connexion SSH toujours possible, relance de l'installation sans perte, `--avec-voix`.
- [ ] **Step 3 : Pi** : mise à jour depuis la version actuelle (configuration, certificat et voix conservés), kiosque au démarrage, **son**, voix Piper, relance de Chromium (`pkill chromium`), `patiento-tv`, minuteur des certificats, conversion d'un PDF sous `bwrap`, `SystemCallFilter` compatible avec Piper.
- [ ] **Step 4 : parcours réel** : autoriser un poste, appeler, révoquer ; PC partagé avec code et verrouillage ; `grep -ri "<nom de test>" /var/lib/patiento` ne renvoie rien.
- [ ] **Step 5 : noter** ce qui reste à vérifier sur un vrai mini PC : son et extinction de l'écran.
- [ ] **Step 6 : commit** des corrections : `Installeur : corrections après essais sur Raspberry Pi et Debian`.

---

## Phase 4 : documents et qualité

### Tâche 15 : README, manuel, modèles de conformité

**Files :** Modify `README.md`, `docs/manuel-utilisateur.md`, `docs/*.jpg` si l'interface a changé ; Create `docs/conformite/{affichette,registre,violation,analyse-impact-et-roles,questions-a-trancher}.md`

- [ ] **Step 1 : README** : corriger les promesses (« accessible depuis le réseau local » : le réseau et l'autorisation protègent ; « jamais écrits sur le disque » : nuance swap et vidage mémoire). Documenter postes, PC partagé, réglages, Linux, API, PDF et images, limites du mini PC. Noter les licences de Piper et de la voix, après relecture, ou « à vérifier ».
- [ ] **Step 2 : manuel** : conserver le travail d'Alan, ajouter l'autorisation d'un poste, le PC partagé et ses limites, l'appel discret, l'export PDF, le verrouillage de session, la checklist du poste (BIOS, USB, boîtier, onduleur, VLAN).
- [ ] **Step 3 : modèles** : reprendre le texte d'affichette de l'audit, adapté au réglage choisi ; fiche de registre, procédure de violation, analyse d'impact et rôles, questions de l'audit à trancher par le cabinet. Chaque modèle dit qu'il ne remplace pas l'avis d'un DPO, de l'ordre ou d'un avocat.
- [ ] **Step 4 : `memory.md` et `CLAUDE.md`** : les deux règles modifiées, l'architecture, l'API, les commandes de test. Ces fichiers ne sont pas versionnés.
- [ ] **Step 5 : vérifier** : recherche des mentions d'origine (voir Global Constraints), liens internes du manuel.
- [ ] **Step 6 : commit** : `Documentation et modèles de conformité`. Avant de commiter, montrer à Alan que le README et le manuel y incluent ses modifications en attente.

### Tâche 16 : qualité du projet

**Files :** Create `SECURITY.md`, `CHANGELOG.md`, `.github/workflows/qualite.yml` ; Modify `patiento/__init__.py`

- [ ] **Step 1 : `SECURITY.md`** : comment signaler une faille, délais de traitement, rappel des délais du Cyber Resilience Act (alerte sous 24 h, notification sous 72 h) en cas de commercialisation. Canal de contact neutre, sans adresse personnelle (à confirmer par Alan).
- [ ] **Step 2 : CI** : Python 3.9 et une version récente, `unittest`, `ruff`, `bandit -r patiento server.py`, `pip-audit -r installer/piper-amd64.txt`, `bash -n`, et la recherche des mentions d'origine limitée au dépôt public.
- [ ] **Step 3 : version** : `VERSION = "2.0.0"`, `CHANGELOG.md`.
- [ ] **Step 4 : vérifier** : les outils en local dans un environnement virtuel temporaire ; corriger les alertes justifiées et noter les exclusions.
- [ ] **Step 5 : commit** : `Qualité du projet : intégration continue, politique de sécurité et journal des versions`. L'étiquette signée `v2.0.0` reste à poser par Alan, avec sa clé.

### Tâche 17 : revue finale contre l'audit

**Files :** corrections si nécessaire ; `memory.md` (état du projet)

- [ ] **Step 1 : relire l'audit** section par section (document Claude Docs) avec le tableau de traçabilité, et confirmer pour chaque ligne : fait et preuve, ou écart assumé.
- [ ] **Step 2 : vérifier** : tous les tests, `py_compile`, `bash -n`, `curl` de `CLAUDE.md` en HTTP et HTTPS, `grep` du nom de test dans les données.
- [ ] **Step 3 : présenter à Alan** le bilan : ce qui est fait, les écarts, ce qui reste à la structure (avis juridique, affichette, registre) et à vérifier sur un mini PC.
- [ ] **Step 4 : attendre sa décision** pour la fusion, le push et la publication sur `patiento-app`. Après l'essai, procédure de publication de `memory.md`.
