# Mise à jour simple de Patiento : conception

Date : 27/11/2026. Statut : validée par Alan le 27/11/2026.

## Intention

Les structures qui utilisent Patiento suivent le dépôt public sur GitHub. Quand une nouvelle version les intéresse, la personne qui gère la machine (la structure ou son prestataire) doit pouvoir l'installer **simplement**, sans connaître git, sans lien ni identifiant à saisir, et **sans rien reconfigurer**. Rien n'est automatique : c'est toujours un humain qui décide et lance la mise à jour. Une fois lancée, elle doit se dérouler seule et sans surprise.

## Objectifs

- Une commande sur la machine : `sudo patiento-maj`. Elle dit quelle version est installée, laquelle est disponible et ce qu'elle apporte, demande une confirmation, puis fait tout le reste.
- Conserver **tout** ce qui a été configuré : salles, praticiens, messages, réglages, diaporama, postes autorisés, certificat (autorité locale ou certificat fourni), voix Piper, options de l'installeur, **horaires de la TV**, choix du kiosque.
- Pas de redémarrage de la machine : le service redémarre, l'écran de la TV se recharge seul.
- Si la nouvelle version ne démarre pas, revenir seul à la version précédente.
- Pouvoir choisir une version précise (`sudo patiento-maj v2.1.0`), y compris plus ancienne (retour arrière volontaire).

## Non-objectifs

- Mise à jour automatique, minuteur, vérification périodique : exclus (choix d'Alan).
- Bouton de mise à jour dans l'interface web : exclu (le serveur tourne sans droits ; lui donner la main sur une installation root ouvrirait une porte depuis le réseau).
- Mise à jour hors ligne (clé USB) : hors périmètre ; la procédure « Sans git » du README reste possible.

## Anti-objectifs (échec même si « ça marche »)

- Une mise à jour qui oblige à réautoriser les postes, réinstaller le certificat sur les postes ou ressaisir les salles.
- Une mise à jour qui installe du travail en cours (la branche `main`) au lieu d'une version publiée.
- Une mise à jour qui casse une machine partagée (prism : bureau, VNC, DNS) en réactivant le kiosque.
- Un nom de patient écrit dans un journal de mise à jour.

## Contraintes

- Bibliothèque standard et outils de base uniquement : `bash`, `git`, `curl`, `tar`. Pas de nouvelle dépendance Python.
- Dépôt source : le dépôt **public** (`https://github.com/r3yyz/patiento-app.git`), sans authentification.
- La machine doit avoir accès à Internet pendant la mise à jour (déjà le cas aujourd'hui : `apt` et `pip`).
- Tout en français (messages, commentaires, documentation).

## Approches considérées

| | Principe | Pour | Contre |
|---|---|---|---|
| **A. Commande `patiento-maj` (retenue)** | Script installé sur la machine : récupère une version publiée, sauvegarde, relance l'installeur, vérifie, revient en arrière si besoin | Simple pour l'utilisateur, uniquement des versions publiées, retour arrière, pas de dossier cloné à retrouver | Un script de plus à maintenir |
| B. Procédure actuelle améliorée | `git pull` + `install.sh` + redémarrage, mieux documentés | Presque rien à écrire | Il faut retrouver le clone, `git pull` prend `main`, redémarrage, pas de retour arrière |
| C. Bouton dans Contenus | Le serveur déclenche la mise à jour | Le plus simple à l'usage | Donne au serveur web un chemin vers root : refusé pour la sécurité |

Alan a choisi A le 27/11/2026 (« pas forcément une seule commande mais ça devra être simple »).

## Conception

### Utilisation

```
$ sudo patiento-maj
Patiento installé : 2.0.0
Dernière version publiée : 2.1.0

Nouveautés (CHANGELOG.md) :
  ## 2.1.0
  - …

Installer la version 2.1.0 ? Rien ne sera reconfiguré. [o/N] o
==> Sauvegarde (/var/backups/patiento/2026-12-03-2.0.0.tar.gz)
==> Installation de la version 2.1.0
==> Redémarrage du service
==> Vérification
Patiento 2.1.0 est installé. L'écran de la salle d'attente s'est rechargé ;
sur les postes des praticiens, actualiser la page (F5) si besoin.
```

- `sudo patiento-maj` : dernière version publiée.
- `sudo patiento-maj v2.1.0` : version précise (plus récente ou plus ancienne).
- `sudo patiento-maj --liste` : versions publiées disponibles, avec la version installée.
- `--oui` : sans question (pour un prestataire qui scripte).
- Déjà à jour : « Patiento 2.1.0 est déjà la dernière version. » et rien d'autre.

### Ce qu'est une « version publiée »

Une étiquette git `vX.Y.Z` sur le dépôt public, posée par Alan. `main` n'est jamais installé par `patiento-maj`. Le numéro installé est lu dans `/opt/patiento/patiento/__init__.py` (`VERSION`). L'étiquette et `VERSION` doivent concorder : `patiento-maj` refuse une étiquette dont le `VERSION` diffère.

### Source

- Copie git dédiée : `/opt/patiento-source` (clone du dépôt public, appartenant à root). Créée au premier lancement de `patiento-maj` si absente ; ensuite `git fetch --tags`. L'utilisateur n'y touche jamais.
- Adresse du dépôt : mémorisée dans `/etc/patiento/depot` (fichier à part, car `install.sh` réécrit `/etc/patiento/options` à chaque passage), par défaut le dépôt public. Une structure qui suit un fork peut la changer (`sudo patiento-maj --depot URL`, mémorisé).

### Vérification de la signature (décidée le 27/11/2026)

Les étiquettes sont signées par Alan avec une clé SSH (`git tag -s`, `gpg.format=ssh`). **Une clé par poste de publication** : `installer/signataires` (format `allowed_signers` de git) liste une ligne par poste autorisé. Ajouter un poste = une version signée depuis un poste déjà autorisé ; retirer un poste perdu = supprimer sa ligne dans la version suivante. Alan garde une copie de secours de sa clé principale dans son gestionnaire de mots de passe. Les étiquettes sont créées en ligne de commande (`git tag -s`), jamais depuis l'interface web de GitHub (non signées). `patiento-maj` vérifie l'étiquette avec le fichier `signataires` **de la version déjà installée** (`/opt/patiento/installer/signataires`, copié par `install.sh`), jamais avec celui de la version téléchargée : un dépôt compromis ne peut pas remplacer la clé. Étiquette non signée ou signature invalide : arrêt, sans rien modifier. Option `--sans-signature` pour un fork qui ne signe pas, avec avertissement.

Raison : la commande exécute du code téléchargé en root sur une machine qui affiche des noms de patients ; sans signature, un compte GitHub compromis suffit à compromettre toutes les installations.

### Déroulé

1. Contrôles : root, Internet (`git ls-remote`), espace disque.
2. Choix de la version, affichage des nouveautés (sections de `CHANGELOG.md` entre la version installée et la cible), confirmation.
3. Vérification de la signature (ci-dessus).
4. Sauvegarde : `tar` de `/opt/patiento`, `/etc/patiento` et `/var/lib/patiento` (sans `diapos/`, lourd et inchangé par une mise à jour) dans `/var/backups/patiento/AAAA-MM-JJ-<version>.tar.gz`, droits 600 (contient la clé du certificat). Garder les 3 dernières.
5. `git checkout` de l'étiquette dans `/opt/patiento-source`, puis `installer/install.sh` de cette version, **avec les options mémorisées** (aucune option passée). Sortie complète dans `/var/log/patiento-maj.log` (aucun nom de patient : l'installeur n'en manipule pas), étapes résumées à l'écran.
6. Redémarrage : `systemctl restart patiento`, et `patiento-kiosque` s'il est actif (l'écran se recharge de toute façon quand la version change). Pas de `reboot`.
7. Vérification (30 s max) : `http://localhost/api/etat` répond et `version_application` commence par la nouvelle version ; `http://localhost/ecran` répond 200.
8. Échec à l'étape 5 ou 7 : retour arrière automatique. Si la version précédente correspond à une étiquette, relancer `install.sh` de cette étiquette ; sinon (installation faite à la main depuis `main`), restaurer `/opt/patiento` et `/etc/patiento` depuis la sauvegarde de l'étape 4 et redémarrer le service. Puis message clair et chemin du journal. Si le retour arrière échoue aussi : message indiquant la sauvegarde à restaurer et la commande.

### Changements de l'installeur pour « rien à reconfigurer »

- **Horaires de la TV** : ne plus réécrire `patiento-tv-on.timer` / `patiento-tv-off.timer` s'ils existent déjà (aujourd'hui, une mise à jour remet 8 h et 21 h).
- **Kiosque** : nouvelle option mémorisée `--sans-kiosque` / `--avec-kiosque`. Avec `--sans-kiosque`, l'installeur ne change pas la cible de démarrage, n'active pas `patiento-kiosque` ni les minuteurs TV (cas prism et machines partagées).
- **Mises à jour système** : `20auto-upgrades` n'est écrit que s'il n'existe pas (respecter un choix local).
- Copier `installer/signataires` et `patiento-maj` (`/usr/local/sbin/patiento-maj`) lors de l'installation.
- Ne plus afficher « Redémarrez la machine » lors d'une mise à jour (seulement à la première installation).

### Pages des praticiens

Comme `ecran.js`, la page praticien et Contenus se rechargent d'elles-mêmes quand `version_application` change (dans `ecouterEtat` de `commun.js`), **sauf si un champ du formulaire est en cours de saisie** (un nom de patient tapé ne doit pas être perdu) : dans ce cas, un bandeau « Nouvelle version installée : actualiser » s'affiche.

### Première fois (machines déjà installées)

Les machines en 2.0.0 n'ont pas `patiento-maj`. La version qui l'introduit (2.1.0) s'installe une dernière fois avec l'ancienne procédure (`git pull` ou nouveau clone, puis `sudo ./installer/install.sh`), ce qui installe `patiento-maj` et `signataires`. Les versions suivantes passent par `sudo patiento-maj`. Les nouveautés affichées couvrent les sections de `CHANGELOG.md` strictement après la version installée, jusqu'à la cible incluse.

### Côté Alan : publier une version

Documenté dans `memory.md` (non public) et résumé dans le README :
1. Mettre à jour `VERSION` et `CHANGELOG.md` (section `## X.Y.Z`).
2. Exporter vers `patiento-app` (procédure actuelle), commit.
3. Étiquette signée sur `patiento-app` : `git tag -s vX.Y.Z -m "Patiento X.Y.Z"`, puis `git push --tags`. Même étiquette sur le dépôt privé.

### Documentation

README, section « Mettre à jour Patiento » réécrite autour de `sudo patiento-maj` (l'ancienne procédure manuelle passe en « Sans patiento-maj »). Manuel utilisateur : un paragraphe. `CHANGELOG.md` devient la source des nouveautés affichées.

### Tests

- `tests/` : vérification de version (étiquette ↔ `VERSION`), extraction des nouveautés du `CHANGELOG.md`, choix de la dernière étiquette (`v2.10.0` > `v2.9.0`) : petites fonctions testables, en Python si `patiento-maj` y délègue, sinon `bash -n` et un essai réel.
- Essai réel sur prism avec deux étiquettes de test signées sur un dépôt de test : mise à jour, déjà à jour, retour arrière volontaire, échec simulé (vérification forcée à échouer) avec retour arrière automatique, `--sans-kiosque` respecté, horaires TV modifiés conservés.

## Laissé au réalisateur

- Langage de `patiento-maj` : bash (cohérent avec `install.sh`) ; une petite partie Python stdlib est acceptable pour le tri des versions et l'extraction du journal si c'est plus simple et testable.
- Format exact des messages, dans l'esprit de `install.sh` (`==> étape`).

## Décisions d'Alan

- 27/11/2026 : rien d'automatique ; dépôt public ; approche A ; versions signées, une clé SSH par poste, copie de secours dans le gestionnaire de mots de passe.
