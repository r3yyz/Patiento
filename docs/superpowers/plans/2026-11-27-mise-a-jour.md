# Mise à jour simple de Patiento : plan de réalisation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** une commande `sudo patiento-maj` qui installe une version publiée et signée de Patiento depuis le dépôt public, sans rien reconfigurer, avec sauvegarde et retour arrière automatique.

**Architecture :** un script bash `installer/patiento-maj` (copié en `/usr/local/sbin/patiento-maj` par `install.sh`) orchestre : copie git dédiée `/opt/patiento-source`, choix de l'étiquette, vérification de signature, sauvegarde, `install.sh` de l'étiquette, redémarrage, vérification, retour arrière. La logique testable (tri des versions, nouveautés du journal, version du code, signature) vit dans `patiento/versions.py` (bibliothèque standard + appels `git`), appelée par `python3 -m patiento.versions`. `install.sh` est modifié pour ne plus écraser les réglages locaux.

**Tech Stack :** bash, git (signatures SSH, `gpg.format=ssh`), Python 3.9+ bibliothèque standard, `unittest`.

**Spec :** `docs/superpowers/specs/2026-11-27-mise-a-jour-design.md`

## Global Constraints

- Bibliothèque standard Python uniquement ; outils système : `bash`, `git`, `curl`, `tar`, `ssh-keygen` (déjà présents sur Debian avec `openssh-client`).
- Tout en français : messages, commentaires, noms de fonctions et de variables, documentation.
- Rien d'automatique : aucun minuteur, aucune vérification périodique.
- Dépôt par défaut : `https://github.com/r3yyz/patiento-app.git`, sans authentification ; seules les étiquettes `vX.Y.Z` sont installables, jamais `main`.
- Signature vérifiée avec `/opt/patiento/installer/signataires` **de la version installée**, jamais avec celui de la version téléchargée.
- Aucun nom de patient dans `/var/log/patiento-maj.log` ni ailleurs.
- Sauvegardes : `/var/backups/patiento/AAAA-MM-JJ-<version>.tar.gz`, droits 600, les 3 dernières gardées, sans `diapos/`.
- Code, README et `DEFAULT_CONFIG` neutres : aucune mention de la structure d'origine (dépôt public).
- Git : commits uniquement à la demande d'Alan, messages en français. Les étapes « Point d'arrêt » ci-dessous remplacent les commits.

## Review Focus

1. **Étiquette non signée ou signée par une clé inconnue** : refus avant toute modification (test dans la tâche 1, essai dans la tâche 6).
2. **Tri des versions** : `v2.10.0` passe après `v2.9.0` ; une étiquette hors format (`v2.1`, `essai`, `v2.1.0-rc1`) est ignorée (test dans la tâche 1).
3. **Réseau coupé pendant `git fetch`** : arrêt avant la sauvegarde, rien de modifié, message clair (essai dans la tâche 6).
4. **Nouvelle version qui ne démarre pas** : retour arrière automatique, l'ancienne version répond de nouveau (essai dans la tâche 6, étiquette volontairement cassée).
5. **Praticien en train de saisir un nom au moment de la mise à jour** : pas de rechargement, bandeau à la place (vérification dans la tâche 4).

---

### Tâche 1 : `patiento/versions.py`, logique testable

**Files :**
- Create : `patiento/versions.py`
- Test : `tests/test_versions.py`

**Interfaces :**
- Produces :
  - `cle_version(etiquette: str) -> tuple[int, int, int]` : accepte `"v2.1.0"` ou `"2.1.0"`, lève `ValueError` sinon.
  - `derniere_version(etiquettes: list[str]) -> str | None` : la plus haute étiquette valide (forme `vX.Y.Z`), étiquettes invalides ignorées.
  - `nouveautes(changelog: str, depuis: str, jusqu_a: str) -> str` : sections `## X.Y.Z` de `CHANGELOG.md` strictement après `depuis` et jusqu'à `jusqu_a` inclus, dans l'ordre du fichier ; `""` si aucune (retour arrière).
  - `version_du_code(texte_init: str) -> str` : valeur de `VERSION = "…"` d'un `patiento/__init__.py`, `ValueError` si absente.
  - `verifier_signature(depot: str, etiquette: str, signataires: str) -> bool` : `git -C depot -c gpg.ssh.allowedSignersFile=signataires tag -v etiquette`, `True` seulement si code retour 0.
  - CLI `python3 -m patiento.versions <commande>` :
    - `derniere` : lit les étiquettes sur l'entrée standard (une par ligne), écrit la dernière ou rien (code 1 si aucune).
    - `nouveautes CHANGELOG DEPUIS JUSQU_A` : écrit les sections.
    - `version FICHIER_INIT` : écrit la version.
    - `signature DEPOT ETIQUETTE SIGNATAIRES` : code 0 si valide, 1 sinon.
    - `compare A B` : écrit `plus_recente`, `identique` ou `plus_ancienne` (B par rapport à A).

- [ ] **Étape 1 : écrire les tests** dans `tests/test_versions.py` (`unittest`, comme les autres tests) :
  - `test_cle_version` : `cle_version("v2.10.0") == (2, 10, 0)` ; `cle_version("2.1.0") == (2, 1, 0)` ; `ValueError` pour `"v2.1"`, `"essai"`, `"v2.1.0-rc1"`.
  - `test_derniere_version` : `derniere_version(["v2.9.0", "v2.10.0", "essai", "v2.1"]) == "v2.10.0"` ; `derniere_version(["essai"]) is None`.
  - `test_nouveautes` : avec un journal à sections `## 2.2.0`, `## 2.1.0`, `## 2.0.0`, `nouveautes(j, "2.0.0", "2.2.0")` contient `## 2.2.0` et `## 2.1.0`, pas `## 2.0.0` ; `nouveautes(j, "2.2.0", "2.1.0") == ""`.
  - `test_version_du_code` : `version_du_code('"""x"""\nVERSION = "2.1.0"\n') == "2.1.0"` ; `ValueError` sans `VERSION`.
  - `test_signature` (ignoré avec `skipUnless(shutil.which("git") and shutil.which("ssh-keygen"))`) : dans un dossier temporaire, deux clés `ssh-keygen -t ed25519 -N ""` (« bonne », « autre »), un dépôt `git init` avec un commit ; étiquette `v1.0.0` signée avec la bonne clé (`-c gpg.format=ssh -c user.signingkey=<bonne.pub> tag -s v1.0.0 -m x`), `v1.0.1` signée avec l'autre, `v1.0.2` non signée (`tag -a`). Fichier `signataires` : `patiento namespaces="git" <contenu de bonne.pub>`. Attendu : `True` pour `v1.0.0`, `False` pour `v1.0.1` et `v1.0.2`.
  - `test_cli_derniere` : `subprocess.run([sys.executable, "-m", "patiento.versions", "derniere"], input="v2.0.0\nv2.1.0\n")` écrit `v2.1.0`.

- [ ] **Étape 2 : lancer** `python3 -m unittest tests.test_versions -v` : échec attendu (module absent).

- [ ] **Étape 3 : écrire `patiento/versions.py`** avec les signatures ci-dessus. Expression des étiquettes : `^v?(\d+)\.(\d+)\.(\d+)$`. Les sections du journal se repèrent aux lignes `## X.Y.Z` ; une section va jusqu'à la suivante.

- [ ] **Étape 4 : lancer** `python3 -m unittest discover -s tests` : tout passe (102 + nouveaux).

- [ ] **Point d'arrêt** : montrer le diff à Alan.

### Tâche 2 : `install.sh` ne reconfigure plus rien

**Files :**
- Modify : `installer/install.sh` (options l. 1-90, kiosque l. 244-289, TV l. 297-323, mises à jour l. 325-329, messages finaux l. 427-450)

**Interfaces :**
- Produces : option mémorisée `sans_kiosque=0|1` dans `/etc/patiento/options` ; `/opt/patiento/installer/signataires` ; `/usr/local/sbin/patiento-maj` (copié depuis `installer/patiento-maj`, tâche 3) ; variable `PREMIERE_INSTALLATION=1|0`.

- [ ] **Étape 1 : options.** Ajouter `--sans-kiosque` (`SANS_KIOSQUE=1`) et `--avec-kiosque` (`SANS_KIOSQUE=0`) à l'en-tête d'aide et au `case` ; lecture `sans_kiosque) [[ -z "$SANS_KIOSQUE" && "$valeur" =~ ^[01]$ ]] && …` ; défaut `0` ; ajouter `sans_kiosque=%s` au `printf` qui écrit `/etc/patiento/options`.
- [ ] **Étape 2 : première installation.** Avant l'étape « Application » : `PREMIERE_INSTALLATION=1` si `/opt/patiento/server.py` n'existe pas, sinon `0`.
- [ ] **Étape 3 : kiosque.** Si `SANS_KIOSQUE=1` : écrire quand même l'unité, mais `systemctl disable --now patiento-kiosque` au lieu de `set-default multi-user.target` + `enable`, et ne pas activer les minuteurs TV (`systemctl disable --now patiento-tv-on.timer patiento-tv-off.timer`). Message : `Kiosque non activé (--sans-kiosque) : le bureau reste en place.`
- [ ] **Étape 4 : horaires TV.** N'écrire `/etc/systemd/system/patiento-tv-$sens.timer` que s'il n'existe pas ; sinon message `Horaires de la TV conservés.`
- [ ] **Étape 5 : mises à jour système.** N'écrire `/etc/apt/apt.conf.d/20auto-upgrades` que s'il n'existe pas.
- [ ] **Étape 6 : fichiers de mise à jour.** À l'étape « Application » : `install -d "$APP_DIR/installer"`, `install -m 644 "$APP_SRC/installer/signataires" "$APP_DIR/installer/signataires"` et `install -m 755 "$APP_SRC/installer/patiento-maj" /usr/local/sbin/patiento-maj`. (Le fichier `signataires` est créé à la tâche 5 ; d'ici là, un fichier vide suffit pour tester.)
- [ ] **Étape 7 : message final.** « Redémarrez la machine… » et la ligne « TV : horaires par défaut… » seulement si `PREMIERE_INSTALLATION=1`. Sinon : `Mise à jour terminée : rien à redémarrer.`
- [ ] **Étape 8 : vérifier** `bash -n installer/install.sh` (aucune sortie).
- [ ] **Étape 9 : essai sur prism** (rsync comme le 27/11/2026, puis `sudo ./installer/install.sh --sans-kiosque`) :
  - `cat /etc/patiento/options` contient `sans_kiosque=1` ;
  - `systemctl get-default` affiche `graphical.target` ; `systemctl is-enabled patiento-kiosque patiento-tv-on.timer` affiche `disabled` deux fois ;
  - modifier `OnCalendar` de `patiento-tv-on.timer` à `07:30`, relancer l'installeur sans option : l'heure reste `07:30` et `sans_kiosque=1` est conservé ;
  - `20auto-upgrades` absent avant reste absent.
- [ ] **Point d'arrêt** : montrer le diff et le résultat de l'essai à Alan.

### Tâche 3 : `installer/patiento-maj`

**Files :**
- Create : `installer/patiento-maj` (bash, exécutable)

**Interfaces :**
- Consumes : `python3 -m patiento.versions …` (tâche 1), exécuté avec `PYTHONPATH=/opt/patiento` (la version **installée**) ; `/etc/patiento/options`, `/opt/patiento/installer/signataires`, `install.sh` de l'étiquette (tâche 2).
- Produces : commande `sudo patiento-maj [vX.Y.Z] [--liste] [--oui] [--depot URL] [--sans-signature]` ; fichier `/etc/patiento/depot` (adresse mémorisée, une ligne) ; journal `/var/log/patiento-maj.log`.

- [ ] **Étape 1 : écrire le script**, dans le style de `install.sh` (`set -euo pipefail`, `etape()`, `arret()`, messages en français). Déroulé exact (spec, section « Déroulé ») :
  1. Root obligatoire. Dépôt : `--depot` (mémorisé dans `/etc/patiento/depot`), sinon contenu de `/etc/patiento/depot`, sinon `https://github.com/r3yyz/patiento-app.git`.
  2. Source : `git clone` dans `/opt/patiento-source` si absent, sinon `git -C /opt/patiento-source fetch --tags --force origin` (adresse mise à jour si elle a changé). Échec : `arret "Impossible de joindre le dépôt <URL> : vérifiez l'accès à Internet. Rien n'a été modifié."`
  3. Version installée : `python3 -m patiento.versions version /opt/patiento/patiento/__init__.py`. Cible : argument, sinon `git tag -l 'v*' | … derniere`. `--liste` : afficher les étiquettes triées, la version installée marquée `(installée)`, puis quitter. Cible identique : `Patiento X est déjà la dernière version.` (ou `déjà installé` si cible explicite) et quitter avec code 0.
  4. Contrôle : `version_du_code` de `git show <étiquette>:patiento/__init__.py` doit égaler la cible, sinon arrêt.
  5. Signature : `verifier_signature` avec `/opt/patiento/installer/signataires`. Échec ou fichier absent : arrêt (`La version vX n'est pas signée par une clé autorisée : installation refusée.`), sauf `--sans-signature` (avertissement en rouge, puis confirmation obligatoire même avec `--oui`).
  6. Affichage : version installée, cible, sens (`plus_recente` → « Nouveautés », `plus_ancienne` → « Retour à une version précédente »), `nouveautes` du `CHANGELOG.md` de l'étiquette. Question `Installer la version X ? Rien ne sera reconfiguré. [o/N]`, sautée avec `--oui`.
  7. Sauvegarde : `tar czf` de `/opt/patiento`, `/etc/patiento`, `/var/lib/patiento` avec `--exclude=var/lib/patiento/diapos`, vers `/var/backups/patiento/$(date +%F)-<version installée>.tar.gz`, `chmod 600`, ne garder que les 3 plus récentes.
  8. Installation : `git -C /opt/patiento-source checkout --quiet --force <étiquette>` puis `/opt/patiento-source/installer/install.sh` **sans option**, sortie ajoutée à `/var/log/patiento-maj.log` (`chmod 600`), lignes `==>` reprises à l'écran.
  9. Redémarrage : `systemctl restart patiento` ; `systemctl try-restart patiento-kiosque`.
  10. Vérification, 30 s max : `curl -fs http://localhost:${APPEL_PORT:-80}/api/etat` dont `version_application` commence par `<cible>-`, et `/ecran` en 200.
  11. Échec en 8 ou 10 : retour arrière. Si l'ancienne version a une étiquette `v<ancienne>` : `checkout` + `install.sh` + redémarrage. Sinon : `systemctl stop patiento`, extraction de `opt/patiento` et `etc/patiento` depuis la sauvegarde, `systemctl start patiento`. Message : `La version X n'a pas démarré : retour à la version Y effectué. Détails : /var/log/patiento-maj.log`. Si le retour échoue : afficher la commande de restauration manuelle de la sauvegarde.
  12. Succès : `Patiento X est installé. L'écran de la salle d'attente s'est rechargé ; sur les postes des praticiens, actualiser la page si besoin.`
- [ ] **Étape 2 : vérifier** `bash -n installer/patiento-maj` et `chmod +x installer/patiento-maj`.
- [ ] **Point d'arrêt** : montrer le script à Alan (l'essai réel est la tâche 6).

### Tâche 4 : rechargement des pages praticien et Contenus

**Files :**
- Modify : `static/commun.js` (`ecouterEtat`), `static/commun.css` (bandeau)

**Interfaces :**
- Consumes : champ `version_application` de l'état (déjà présent).
- Produces : comportement uniquement ; `ecran.js` garde sa propre logique (ligne 211).

- [ ] **Étape 1 : maquette** (règle 8 du projet : montrer avant d'appliquer) : capture 1280×720 de `/appel` avec le bandeau `Nouvelle version installée.` + bouton `Actualiser`, sur une copie de `static/`, montrée à Alan.
- [ ] **Étape 2 : implémenter** dans `ecouterEtat` : mémoriser la première `version_application` reçue ; si une suivante diffère : recharger (`location.reload()`) sauf si un `input` ou `textarea` non vide de la page a le focus ou une valeur saisie ; dans ce cas afficher le bandeau (texte par `textContent`, couleurs par variables du `:root`), avec un bouton qui recharge.
- [ ] **Étape 3 : vérifier** avec le serveur local : ouvrir `/appel?salle=3` (poste autorisé), taper un nom sans valider, redémarrer `python3 server.py` : bandeau, nom conservé ; recommencer sans rien taper : la page se recharge seule. Console sans erreur.
- [ ] **Point d'arrêt** : montrer à Alan.

### Tâche 5 : signataires, version 2.1.0 et documentation

**Files :**
- Create : `installer/signataires`
- Modify : `patiento/__init__.py` (`VERSION = "2.1.0"`), `CHANGELOG.md` (section `## 2.1.0`), `README.md` (« Mettre à jour Patiento », options de `install.sh`, « Désinstaller » : ajouter `/usr/local/sbin/patiento-maj`, `/opt/patiento-source`, `/var/backups/patiento`), `docs/manuel-utilisateur.md` (un paragraphe), `memory.md` (procédure de publication)

- [ ] **Étape 1 : clé d'Alan** (action d'Alan, guidée) : `ssh-keygen -t ed25519 -C "patiento-signature <poste>" -f ~/.ssh/patiento_signature`, copie de secours dans son gestionnaire de mots de passe ; `git config gpg.format ssh` et `git config user.signingkey ~/.ssh/patiento_signature.pub` dans les deux dépôts. `installer/signataires` : une ligne par poste, `r3yyz namespaces="git" <clé publique>` (format `allowed_signers`), précédée d'un commentaire `# Clés autorisées à signer les versions de Patiento : une ligne par poste.`
- [ ] **Étape 2 : version et journal.** `VERSION = "2.1.0"` ; `CHANGELOG.md` : `## 2.1.0` avec : commande `patiento-maj` ; horaires de la TV et mises à jour système conservés ; option `--sans-kiosque` ; pages qui se rechargent après une mise à jour ; nouveau guide du certificat par appareil ; notification mobile en haut ; désinstallation complète.
- [ ] **Étape 3 : README.** Réécrire « Mettre à jour Patiento » autour de `sudo patiento-maj` (exemples `--liste`, `vX.Y.Z`, `--oui`), ce qui est conservé, la sauvegarde, le retour arrière automatique et volontaire, la vérification de signature en une phrase ; l'ancienne procédure devient « Première mise à jour vers 2.1.0 et mise à jour sans patiento-maj ». Ajouter `--sans-kiosque` / `--avec-kiosque` aux options. Aucune mention de la structure d'origine.
- [ ] **Étape 4 : memory.md** (non public) : procédure de publication : `VERSION` + `CHANGELOG.md` ; export vers `patiento-app` (procédure existante) ; `git tag -s vX.Y.Z -m "Patiento X.Y.Z"` dans `patiento-app` puis `git push --tags` ; même étiquette dans le dépôt privé ; jamais d'étiquette créée depuis l'interface web de GitHub ; ajouter un poste = nouvelle ligne dans `signataires` publiée depuis un poste déjà autorisé.
- [ ] **Étape 5 : vérifier** `python3 -m unittest discover -s tests` (le test de version suit `VERSION`) et la recherche de mentions d'origine sur les fichiers publics (`memory.md`, procédure « Présentation publique ») : aucune.
- [ ] **Point d'arrêt** : montrer le diff à Alan.

### Tâche 6 : essai réel sur prism

Dépôt d'essai local au Pi (`file:///home/admin/patiento-depot-essai.git`, dépôt nu), clé d'essai dédiée listée dans un `signataires` d'essai : aucune étiquette n'est publiée sur GitHub pendant l'essai.

- [ ] **Étape 1 : préparer** : dépôt nu d'essai alimenté par le code de la tâche 5 ; étiquettes signées `v2.1.0` et `v2.1.1` (VERSION et CHANGELOG ajustés) ; étiquette `v2.1.2` signée mais cassée (`server.py` qui quitte en erreur) ; étiquette `v2.1.3` non signée. Installer `v2.1.0` à la main (procédure « première mise à jour »), avec le `signataires` d'essai.
- [ ] **Étape 2 : scénarios** avec `sudo patiento-maj --depot file:///home/admin/patiento-depot-essai.git` :
  - `--liste` : quatre étiquettes, `2.1.0 (installée)` ;
  - sans argument → propose `v2.1.3` → **refus de signature**, rien modifié (`version_application` toujours 2.1.0) ;
  - `v2.1.1` : nouveautés de 2.1.1 affichées, installation, vérification OK, horaires TV et `sans_kiosque=1` conservés, postes autorisés toujours valides (Safari d'Alan connecté sans réautorisation), écran de la TV rechargé sans redémarrage ;
  - `v2.1.1` de nouveau : « déjà installé » ;
  - `v2.1.2` : échec de vérification → **retour arrière automatique** vers 2.1.1, service actif ;
  - réseau coupé (`--depot file:///inexistant`) : arrêt clair, rien modifié ;
  - `v2.1.0` : retour arrière volontaire, message « Retour à une version précédente » ;
  - `/var/backups/patiento` : au plus 3 archives, droits 600 ; `grep -ri` d'un nom de test appelé pendant l'essai sur `/var/log/patiento-maj.log` et `/var/backups/patiento` : rien.
- [ ] **Étape 3 : remettre prism** : version de travail réinstallée, dépôt d'essai et clé d'essai supprimés, `signataires` réel en place, bureau et lanceur `ecran-salle-attente` intacts.
- [ ] **Point d'arrêt** : bilan à Alan ; mise à jour de `memory.md` et de la fiche Lamotte-Beuvron (mise à jour par `patiento-maj` à prévoir après la mise en service).
