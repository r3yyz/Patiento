# Patiento

**Système d'appel des patients pour salle d'attente**, destiné aux cabinets médicaux, paramédicaux et aux maisons de santé.

Le praticien appelle son patient depuis son PC ou son smartphone. La TV de la salle d'attente affiche « Mme Martin est attendue en salle 3 », joue un carillon et fait une annonce vocale. Entre deux appels, elle montre un diaporama, les messages de la structure et la liste des salles avec leur praticien.

![Écran de la salle d'attente pendant un appel](docs/ecran-appel.jpg)

| Écran au repos | Page du praticien |
| --- | --- |
| ![Écran au repos : diaporama, derniers appels, salles et messages](docs/ecran-repos.jpg) | ![Page d'appel du praticien](docs/praticien.jpg) |

*Captures réalisées avec des données fictives.*

> **Pour les utilisateurs** (praticiens, secrétariat, administrateur) : le [manuel utilisateur](docs/manuel-utilisateur.md) explique pas à pas toutes les manipulations du quotidien. Ce README couvre l'installation et la technique.

## Points forts

- **Simple à installer** : un Raspberry Pi branché derrière la TV, un script d'installation, et c'est prêt.
- **Sans abonnement ni cloud** : tout fonctionne sur le réseau local, même sans accès à Internet.
- **Respectueux de la confidentialité** : les noms des patients restent en mémoire vive : Patiento ne les écrit ni dans un fichier ni dans un journal (voir les limites dans [Confidentialité et sécurité](#confidentialité-et-sécurité)). Les échanges sont chiffrés en HTTPS et chaque poste doit être autorisé.
- **Lisible de loin** : police conçue pour la lisibilité (Atkinson Hyperlegible Next), contrastes élevés, nom du patient affiché en très grand.
- **Adaptable** : nombre de salles, pôles, praticiens, horaires et messages se règlent depuis une page web, sans toucher au code.
- **Léger et maintenable** : un seul programme Python sans dépendance, des pages HTML/CSS/JavaScript sans framework, pas de base de données.

## Sommaire

- [Fonctionnement](#fonctionnement)
- [Les pages](#les-pages)
- [Matériel nécessaire](#matériel-nécessaire)
- [Essayer sur un PC](#essayer-sur-un-pc)
- [Installer sur le Raspberry Pi](#installer-sur-le-raspberry-pi)
  - [Connexion sécurisée (HTTPS)](#connexion-sécurisée-https)
- [Première configuration](#première-configuration)
- [Adapter Patiento à votre structure](#adapter-patiento-à-votre-structure)
- [Utilisation au quotidien](#utilisation-au-quotidien)
- [Confidentialité et sécurité](#confidentialité-et-sécurité)
- [Maintenance](#maintenance)
- [Mettre à jour Patiento](#mettre-à-jour-patiento)
- [Réglages avancés](#réglages-avancés)
- [Dépannage](#dépannage)
- [Contenu du dépôt](#contenu-du-dépôt)
- [Licence et crédits](#licence-et-crédits)

## Fonctionnement

```
 PC / smartphone du praticien              Raspberry Pi                    TV (HDMI)
┌──────────────────────────┐        ┌──────────────────────┐        ┌───────────────────┐
│ https://IP-DU-PI/appel   │ appel  │  server.py           │ temps  │ Chromium (kiosque)│
│ ?salle=3                 ├───────▶│  - appels en mémoire │ réel   │ /ecran            │
│ « Mme Martin »  [Appeler]│ HTTPS  │  - config.json       ├───────▶│ carillon + voix   │
└──────────────────────────┘        │  - voix (option)     │  SSE   │ diaporama,        │
                                    └──────────────────────┘        │ messages, salles  │
                                                                    └───────────────────┘
```

1. Le praticien ouvre la page d'appel de **sa salle**, choisit M. ou Mme, saisit le nom de famille (et, en cas d'homonymes, l'initiale du prénom), puis clique sur **Appeler**.
2. Le serveur enregistre l'appel **en mémoire vive uniquement** et prévient immédiatement l'écran par un flux d'événements (`/evenements`, Server-Sent Events). L'affichage est instantané, sans actualisation périodique.
3. La TV affiche la phrase en plein écran pendant la durée réglée (25 s par défaut), joue le carillon et lit l'annonce à voix haute. Si plusieurs praticiens appellent en même temps, les appels passent l'un après l'autre.
4. Si l'encart « Derniers appels » est activé (désactivé par défaut), l'appel y reste ensuite 5 minutes par défaut, puis disparaît. Le praticien garde sa propre liste pour **rappeler** (l'annonce est rejouée) ou **annuler** un appel.
5. Sans appel en cours, la TV affiche le diaporama, les messages qui défilent, la liste des salles et des praticiens (regroupés par pôle) et l'horloge. En dehors des horaires réglés, la page de l'écran passe au noir (la TV elle-même s'éteint selon ses propres minuteurs, voir [Réglages de la TV](#réglages-de-la-tv)).

Les salles, les praticiens, les messages, le diaporama et les réglages sont enregistrés dans `config.json`. Les postes autorisés et les utilisateurs sont dans un fichier distinct (`postes.json`, codes hachés). Aucun nom de patient n'est écrit dans ces fichiers ni dans `journal.log`.

### Annonce vocale

Deux modes, au choix à l'installation :

- **Voix du navigateur** (par défaut) : la TV utilise la synthèse vocale intégrée à Chromium.
- **Voix Piper** (`--avec-voix`) : synthèse vocale française hors ligne, plus naturelle. La voix est générée en mémoire, sans fichier sur le disque, et envoyée à l'écran via `/api/voix/<id>`.

L'annonce reprend la phrase affichée, avec « Madame » ou « Monsieur » en toutes lettres.

### Diaporama

Les **PDF** et les images (`.png`, `.jpg`) se déposent depuis la page **Contenus**, un ou plusieurs à la fois (200 Mo et 100 pages par fichier ; 20 documents et 200 diapositives en tout). Le serveur convertit le PDF en images avec `pdftoppm`, dans un bac à sable (`bubblewrap`), puis la TV les fait défiler. Les présentations PowerPoint ou OpenDocument ne sont **plus acceptées** : les exporter d'abord en PDF. Chaque document s'ajoute à la suite ; la liste de la page Contenus permet d'en changer l'ordre ou d'en retirer un.

Conseils pour des diapositives lisibles depuis le fond de la salle :

- format **16:9**, **gros caractères**, peu de texte ;
- rien d'important dans le **coin inférieur droit** : si l'encart « Derniers appels » est activé (il ne l'est pas par défaut), il s'y superpose pendant quelques minutes après chaque appel.

## Les pages

| Adresse | Pour qui | Rôle |
| --- | --- | --- |
| `/` | Tous | Accueil avec les liens vers les autres pages |
| `/appel?salle=3` | Praticien | Appeler, rappeler ou annuler un appel pour sa salle (PC ou smartphone) |
| `/contenus` | Secrétariat, gestionnaire, administrateur | Diaporama, messages et liens d'appel (secrétariat) ; salles et praticiens, postes, réglages et journal (administrateur seulement) |
| `/ecran` | TV | Affichage de la salle d'attente |
| `/certificat` | Nouveaux postes | Guide d'installation du certificat HTTPS, affiché automatiquement si besoin |

<img src="docs/praticien-mobile.jpg" alt="Page d'appel sur smartphone" width="260">

## Matériel nécessaire

| Élément | Recommandation |
| --- | --- |
| Ordinateur | Raspberry Pi 4 ou 5, 4 Go de mémoire conseillés (la conversion des PDF est gourmande), carte microSD de 32 Go |
| Système | Debian 13 (essayé sur Raspberry Pi 5) ; Raspberry Pi OS et Ubuntu non essayés. Voir [Ce qui a été essayé](#ce-qui-a-été-essayé) |
| Écran | TV Full HD avec entrée HDMI, de préférence avec HDMI-CEC et une mise en veille automatique désactivable |
| Son | haut-parleurs de la TV (le son passe par le HDMI) |
| Réseau | prise Ethernet près de la TV et **adresse IP fixe** pour le Pi (réservation DHCP) |
| Postes des praticiens | n'importe quel navigateur récent, sur le même réseau local |

Le Pi a besoin d'Internet **uniquement pendant l'installation** (paquets système et, en option, voix Piper).

## Essayer sur un PC

Il faut Python 3.9 ou plus récent, sans aucune bibliothèque à installer.

```bash
python3 server.py
```

Puis :

1. relever le code administrateur : `python3 server.py --code-admin` (dans un autre terminal), puis le saisir sur `http://localhost:8080/autoriser` ;
2. ouvrir `http://localhost:8080/contenus` pour renseigner les salles (sans autorisation, cette page renvoie à l'accueil) ;
3. ouvrir `http://localhost:8080/ecran` dans une autre fenêtre (touche F11 pour le plein écran) ;
4. cliquer une fois sur la page écran pour autoriser le son ;
5. faire les appels depuis `http://localhost:8080/appel`.

Sans fichier `data/config.json`, le serveur démarre avec une configuration minimale : 3 salles (1 à 3), sans pôle ni nom de praticien, à adapter dans la page Contenus. Pour partir d'un exemple rempli (12 salles en 4 pôles, noms fictifs) :

```bash
cp data/config.example.json data/config.json
```

Si le port 8080 est déjà pris : `APPEL_PORT=8081 python3 server.py`.

La conversion du diaporama nécessite `pdftoppm` (paquet `poppler-utils`, ou `brew install poppler` sur Mac) ; `bubblewrap` isole la conversion sous Linux (sans lui, la conversion tourne sans bac à sable, sauf si `APPEL_ISOLATION=obligatoire`). Sans `pdftoppm`, tout fonctionne sauf le dépôt de PDF.

Sur un PC de test, les pages protégées demandent un poste autorisé : `python3 server.py --code-admin` affiche le code administrateur, à saisir sur `/autoriser` (voir [Postes autorisés et rôles](#postes-autorisés-et-rôles)).

### Tester le HTTPS sur un PC

Sur un PC de test, le serveur fonctionne en HTTP. Pour essayer le HTTPS et la page de guide du certificat :

```bash
PATIENTO_IPS="$(hostname -I 2>/dev/null || ipconfig getifaddr en0)" \
  bash installer/certificats.sh data/tls "$(whoami)"         # crée l'autorité et le certificat dans data/tls
APPEL_PORT=8080 APPEL_PORT_HTTPS=8443 python3 server.py
```

Ouvrir ensuite `http://IP-DU-PC:8080/appel` depuis un autre appareil du réseau : le guide s'affiche, puis bascule sur `https://IP-DU-PC:8443` une fois le certificat (`data/tls/ca.crt`) installé. Pour revenir au HTTP seul : `rm -r data/tls`. Le dossier `data/` n'est jamais versionné.


## Installer sur le Raspberry Pi

### Installation

1. Copier ce dossier sur le Pi, ou le cloner :

   ```bash
   git clone https://github.com/r3yyz/patiento-app.git
   ```

2. Depuis un compte administrateur, lancer le script avec `sudo` (il affiche à la fin l'adresse et le code administrateur) :

   ```bash
   cd patiento-app
   sudo ./installer/install.sh              # options ci-dessous
   sudo reboot
   ```

Au redémarrage, la TV affiche directement l'écran de la salle d'attente. Les praticiens utilisent `https://IP-DU-PI/appel?salle=N`. À leur première connexion, un guide leur fait installer le certificat de la structure (voir [Connexion sécurisée](#connexion-sécurisée-https)). Le script affiche ces adresses et l'empreinte du certificat à la fin de l'installation.

Pour utiliser un certificat fourni par l'établissement plutôt que l'autorité locale : `sudo ./installer/install.sh --certificat patiento.crt --cle patiento.key` (voir [Utiliser le certificat de l'établissement](#utiliser-le-certificat-de-létablissement)).

Options de `install.sh` : `--avec-voix` (voix Piper), `--certificat X --cle Y` (certificat de l'établissement), `--reseau CIDR` (limiter 80/443 à ce réseau), `--garder-swap` (ne pas remplacer le swap disque par zram), `--hote NOM` (nom DNS d'un certificat d'établissement, voir [Utiliser le certificat de l'établissement](#utiliser-le-certificat-de-létablissement)), `--tous-reseaux`, `--sans-garder-swap` et `--avec-pare-feu` (annulent respectivement `--reseau`, `--garder-swap` et `--sans-pare-feu`), `--sans-pare-feu` (ne pas installer le pare-feu : pour une machine partagée avec d'autres services, car il refuse tout ce qui n'est pas 80, 443 et SSH et couperait par exemple un DNS ou un accès VNC ; à gérer alors par ailleurs).

### Ce qui a été essayé

| Essai réel | Résultat |
| --- | --- |
| Raspberry Pi 5 sous Debian 13 (image, son, voix, HDMI-CEC, kiosque) | fonctionne |
| Conteneur Debian 13 arm64 (pare-feu, conversion de fichiers) | fonctionne ; un conteneur masque certaines restrictions |
| Machine virtuelle Debian 13 amd64 neuve (installation complète : pare-feu, kiosque, zram, voix `installer/piper-amd64.txt`) | fonctionne ; image et voix vérifiées, son et HDMI-CEC non testables en VM |
| Ubuntu, vrai mini PC | **pas encore essayé** : aucune compatibilité n'est annoncée sans essai |

### Ce que fait le script

| Étape | Détail |
| --- | --- |
| Paquets | Python 3, OpenSSL, poppler-utils, bubblewrap, nftables, cage, kbd (changement de console du kiosque), Chromium, mises à jour de sécurité automatiques (`unattended-upgrades`) |
| HTTPS | autorité locale autosignée et certificat du Pi (ou certificat fourni avec `--certificat`) dans `/var/lib/patiento/tls`, minuteur mensuel `patiento-certificats.timer` pour le renouvellement |
| Application | copiée dans `/opt/patiento`, données dans `/var/lib/patiento` |
| Service | utilisateur système dédié `appel`, service systemd `patiento` démarré au boot et relancé en cas de plantage, avec des protections systemd (système en lecture seule, pas d'accès aux dossiers personnels) |
| Voix (option) | environnement Python dédié, Piper et la voix `fr_FR-siwis-medium` dans `/opt/patiento/voix` |
| Écran | kiosque (cage + Chromium, service `patiento-kiosque`) qui **remplace le bureau** : la machine démarre en `multi-user.target`. Une politique Chromium système coupe la traduction et les rapports d'usage. La TV s'allume et s'éteint par HDMI-CEC (`patiento-tv`, minuteurs `patiento-tv-on/off`) |
| Pare-feu | table nftables `inet patiento` : seuls 80, 443 et SSH sont ouverts (80/443 limités à `--reseau` si fourni) |
| Mémoire | swap disque remplacé par zram |

Relancer le script met l'application à jour **sans toucher aux données**, au certificat ni à la voix déjà installée (voir [Mettre à jour Patiento](#mettre-à-jour-patiento)).

### Réglages de la TV

- Désactiver la **mise en veille automatique**, sinon la TV s'éteint après quelques heures sans utilisation de la télécommande.
- **Horaires de la TV, deux réglages distincts.** Le Pi éteint et rallume la TV par HDMI-CEC avec deux minuteurs systemd, `patiento-tv-off.timer` et `patiento-tv-on.timer`, réglés à **21 h et 8 h** tous les jours. Ils sont **indépendants** des horaires de la page Contenus (qui ne font passer au noir que la page de l'écran). **Une TV éteinte n'affiche aucun appel** : une structure ouverte plus tard que 21 h doit changer les minuteurs.
  - Voir les minuteurs : `systemctl list-timers 'patiento-tv-*'`.
  - Changer l'heure : `sudo systemctl edit --full patiento-tv-on.timer` (ou `-off`), modifier `OnCalendar=`, puis `sudo systemctl restart patiento-tv-on.timer patiento-tv-off.timer`. Relancer `install.sh` remet 8 h et 21 h.
  - Allumer ou éteindre tout de suite : `sudo patiento-tv on` ou `sudo patiento-tv off`.
- Si le HDMI-CEC ne fonctionne pas avec le modèle de TV, brancher la TV sur une **prise programmable** (minuterie) réglée sur les horaires d'ouverture.
- Laisser la TV **hors réseau** : seul le Pi est connecté.
- Fixer la TV en hauteur, visible de toute la salle, et vérifier la lisibilité depuis la place la plus éloignée.

### Connexion sécurisée (HTTPS)

Sur le Pi, Patiento fonctionne **en HTTPS** : les échanges entre les postes et le Pi sont chiffrés, ce qui empêche toute personne connectée au même Wi-Fi de lire les noms des patients. Deux modes sont possibles :

| Mode | Pour qui | Sur les postes |
| --- | --- | --- |
| **Autorité locale autosignée** (par défaut) | structures sans service informatique | chaque poste installe une fois le certificat, avec un guide affiché automatiquement |
| **Certificat de l'établissement** (`--certificat`) | établissements qui ont déjà leur propre autorité de certification | rien à installer, si les postes font déjà confiance à cette autorité |

#### Mode par défaut : autorité locale autosignée

Le script d'installation crée une **autorité de certification locale**, propre à la structure. Son certificat est **autosigné** : c'est l'autorité elle-même qui le signe, et non un organisme reconnu par les navigateurs comme Let's Encrypt ou une autorité commerciale. Cette autorité signe ensuite le **certificat du Pi**, qui couvre son IP, son nom (`nom-du-pi.local`) et `localhost`.

Conséquences :

- **Le chiffrement est le même** qu'avec un certificat commercial.
- **Les navigateurs ne connaissent pas cette autorité** : chaque poste doit lui faire confiance une fois, sinon il affiche un avertissement de sécurité.
- **Aucun service extérieur** n'est utilisé : pas de nom de domaine à acheter, pas d'accès à Internet pour renouveler le certificat.
- L'autorité est valable **10 ans** et ne sert qu'à cette installation. Le certificat du Pi (825 jours) est vérifié **chaque mois** par un minuteur, puis renouvelé s'il expire dans moins de 60 jours ou si l'IP du Pi a changé. L'autorité ne change pas : **rien à refaire sur les postes**.
- La clé privée de l'autorité reste sur le Pi, lisible par le compte administrateur uniquement.

**Ce que voit l'utilisateur.** Le praticien ouvre son lien habituel (`http://IP-DU-PI/appel?salle=3`, favori) ; sans poste autorisé, il est ensuite envoyé vers `/autoriser` (voir [Postes autorisés et rôles](#postes-autorisés-et-rôles)) :

- si son poste fait déjà confiance à l'autorité, il bascule **automatiquement et sans rien voir** en HTTPS ;
- sinon, au lieu de l'avertissement du navigateur, une page **« Une étape avant de continuer »** s'affiche. Elle détecte l'appareil (Windows, Mac, iPhone, iPad, Android, Firefox) et donne les étapes correspondantes, avec un bouton de téléchargement. Une fois le certificat installé, le bouton **« C'est fait, continuer »** vérifie la connexion et ouvre la page demandée.

Sous Windows, le guide installe le certificat pour **l'utilisateur actuel** : **aucun droit d'administrateur n'est nécessaire**. Le guide est aussi accessible à tout moment à l'adresse `http://IP-DU-PI/certificat`, et depuis la page Contenus, pour équiper un nouvel appareil.

Pour vérifier qu'on installe le bon certificat, comparer son **empreinte** avec celle affichée à la fin de l'installation. Windows montre l'empreinte SHA-1 dans l'onglet **Détails** du certificat. Sur le Pi : `openssl x509 -in /var/lib/patiento/tls/ca.crt -noout -fingerprint -sha256` (ou `-sha1`).

<details>
<summary>Étapes détaillées par appareil (identiques à celles du guide intégré)</summary>

Télécharger d'abord le certificat à l'adresse `http://IP-DU-PI/certificat.crt`, puis :

| Appareil | Étapes |
| --- | --- |
| **Windows** (Edge, Chrome) | Ouvrir le fichier › **Installer le certificat…** › **Utilisateur actuel** › **Placer tous les certificats dans le magasin suivant** › **Parcourir** › **Autorités de certification racines de confiance** › **Terminer**, puis répondre **Oui** à l'avertissement. Fermer et rouvrir le navigateur si besoin. |
| **Mac** (Safari, Chrome) | Ouvrir le fichier : **Trousseaux d'accès** s'ouvre, l'ajouter au trousseau **session**. Double-cliquer sur « Patiento - autorité locale » › **Se fier** › **Toujours approuver**, fermer et saisir le mot de passe. |
| **iPhone, iPad** | Dans **Safari**, télécharger › **Autoriser** › **Réglages** › **Profil téléchargé** › **Installer**. Puis **Réglages** › **Général** › **Informations** › **Réglages des certificats** › activer « Patiento - autorité locale ». |
| **Android** | **Paramètres** › **Sécurité** › **Chiffrement et identifiants** › **Installer un certificat** › **Certificat CA**, puis choisir le fichier. Le chemin varie selon la marque. |
| **Firefox** (ordinateur) | **Paramètres** › **Vie privée et sécurité** › **Certificats** › **Afficher les certificats** › **Autorités** › **Importer**, cocher **Confirmer cette AC pour identifier des sites web**. |

</details>

#### Utiliser le certificat de l'établissement

Si l'établissement dispose de sa propre autorité de certification, déjà installée sur ses postes (par stratégie de groupe, gestion de parc…), il peut fournir un certificat pour le Pi. Les postes le reconnaissent alors directement, **sans aucune installation** ni page intermédiaire.

1. Demander au service informatique un certificat pour le Pi. Ce certificat doit couvrir, dans le champ *Subject Alternative Name*, l'adresse que les praticiens utiliseront : son nom DNS (`patiento.etablissement.fr`, par exemple) et/ou son IP. Il faut deux fichiers au format PEM :
   - le **certificat**, suivi des certificats intermédiaires s'il y en a (chaîne complète) ;
   - la **clé privée**, non chiffrée.
2. Installer, ou réinstaller, en indiquant ces fichiers :

   ```bash
   sudo ./installer/install.sh --certificat patiento.crt --cle patiento.key   # (+ --avec-voix si besoin)
   ```

Si les postes utilisent un nom DNS (`patiento.etablissement.fr`), ajouter `--hote patiento.etablissement.fr` : sans cela, le serveur refuse les envois de formulaire faits sous ce nom (« Hôte non autorisé »), donc l'autorisation des postes. Le script vérifie que le certificat et la clé correspondent, remplace l'autorité locale, puis désactive le renouvellement automatique. Le minuteur mensuel affiche seulement un avertissement dans le journal (`journalctl -u patiento-certificats`) quand le certificat expire dans moins de 30 jours. **Pour le renouveler**, relancer la même commande avec le nouveau certificat.

Pour revenir à l'autorité locale : `sudo rm -r /var/lib/patiento/tls`, puis relancer `sudo ./installer/install.sh` sans `--certificat`. Une nouvelle autorité est créée : les postes devront l'installer à nouveau.

#### Bon à savoir

- Les anciennes adresses en `http://` (favoris, raccourcis) **restent valables** : elles passent par la vérification, puis basculent en HTTPS. Le code d'autorisation n'est accepté qu'en HTTPS sur une installation avec certificat ; sans certificat (PC de test), le serveur écoute en HTTP seul, avec un avertissement au démarrage, et le code et le cookie circulent en clair.
- La TV reste en `http://localhost` : elle est branchée sur le Pi lui-même, donc rien ne passe par le réseau.
- Le HTTPS protège les échanges ; l'accès est contrôlé par l'**autorisation des postes** et les rôles. Réserver quand même ce réseau au personnel.
- **Désactiver le HTTPS** (déconseillé avec du Wi-Fi) : `sudo systemctl disable --now patiento-certificats.timer`, `sudo rm -r /var/lib/patiento/tls`, puis `sudo systemctl restart patiento`. Sans certificat, le serveur fonctionne en HTTP seul, comme sur un PC de test.

## Première configuration

Depuis un poste du réseau, ouvrir `http://IP-DU-PI/autoriser` (le poste est guidé pour installer le certificat s'il ne l'a pas encore, puis bascule en HTTPS), saisir le **code administrateur** affiché par l'installeur (`sudo patiento-admin` en crée un nouveau, valable 15 minutes), puis ouvrir `/contenus` :

1. **Réglages** : saisir le nom affiché en haut de l'écran, la durée d'un appel, la durée par diapositive, la durée de visibilité des derniers appels et les horaires d'allumage de l'écran.
2. **Salles, pôles et praticiens** : pour chaque salle, indiquer le numéro, le pôle et le praticien, puis **Enregistrer les salles**. Voir [Les salles](#les-salles) pour le détail.
3. **Liens d'appel des praticiens** : créer pour chaque poste un **code d'autorisation** (rôle et salles permises), puis le praticien l'enregistre sur `/autoriser`, met en favori le lien de sa salle, ou télécharge le **raccourci bureau** (`.url`).
4. **Messages** (facultatif) : ajouter un texte et, si besoin, une date de fin. Le message disparaît de l'écran après cette date.
5. **Diaporama** (facultatif) : déposer un PDF (exporter d'abord une présentation en PDF) ou une image.

Le bouton « Voir l'écran ↗ » ouvre l'affichage de la salle d'attente pour contrôler le résultat.

## Adapter Patiento à votre structure

Tout ce qui change d'une structure à l'autre, et où le modifier :

| Ce qui change | Où le modifier | Redémarrage |
| --- | --- | --- |
| Nom affiché en haut de l'écran | page Contenus › Réglages | non |
| Nombre de salles, numéros, pôles, praticiens | page Contenus › Salles | non |
| Durée d'un appel, d'une diapositive, des derniers appels | page Contenus › Réglages | non |
| Horaires de la page de l'écran (noir en dehors) | page Contenus › Réglages | non |
| Horaires d'allumage et d'extinction de la TV | minuteurs `patiento-tv-on/off` (voir [Réglages de la TV](#réglages-de-la-tv)) | non |
| Messages et diaporama | page Contenus | non |
| Configuration de départ d'une nouvelle installation | `data/config.example.json` ou `DEFAULT_CONFIG` dans `patiento/etat.py` | avant le premier démarrage |
| Port, adresse d'écoute, dossier des données | variables d'environnement (voir [Réglages avancés](#réglages-avancés)) | oui |
| Voix de l'annonce | option `--avec-voix` et variables `VOIX_NOM` / `VOIX_URL` de `installer/install.sh` | oui (relancer le script) |
| Couleurs | variables du `:root` dans `static/commun.css` (pages PC) et `static/css/ecran.css` (TV) | non (recharger les pages) |
| Volume | télécommande de la TV | non |

### Les salles

Une « salle » est un lieu où l'on appelle un patient : un cabinet de consultation, un box, une salle de soins. Dans la page Contenus, section **Salles, pôles et praticiens** :

- **Ajouter une salle** : bouton « + Ajouter une salle », remplir la ligne, puis **Enregistrer les salles**.
- **Retirer une salle** : bouton « Retirer » sur la ligne, puis **Enregistrer les salles**. Il faut garder au moins une salle.
- **Numéro** : texte libre de 10 caractères au maximum. Des chiffres (`3`), une lettre (`B`) ou un mot court (`Soins`) conviennent : l'écran affichera « est attendue en salle B ». Chaque numéro doit être unique.
- **Pôle** : texte libre de 40 caractères au maximum (« Médecine », « Podologie », « Sages-femmes »…). Les salles d'un même pôle sont regroupées en bas de l'écran **dans l'ordre de la liste** : garder les salles d'un même pôle à la suite. Pour un cabinet sans pôles, laisser le champ vide : les salles s'affichent simplement les unes après les autres.
- **Praticien** : 60 caractères au maximum (« Dr Dupont », « Cabinet infirmier »). Laisser vide pour masquer la salle en bas de l'écran ; on peut toujours y appeler un patient.

> **Attention aux liens des praticiens.** Le lien d'appel contient le numéro de salle (`/appel?salle=3`). Si on renumérote ou retire une salle, l'ancien lien affiche « La salle 3 n'existe pas » : redonner au praticien son nouveau lien ou son nouveau raccourci (l'autorisation du poste, elle, reste valable). Changer seulement le nom du praticien ne casse pas le lien.

Exemples :

| Structure | Salles à saisir |
| --- | --- |
| Petit cabinet, 5 praticiens | salles `1` à `5`, pôle vide, un praticien par salle |
| Cabinet médical, 3 médecins et 1 infirmière | salles `1` à `3` en « Médecine », salle `Soins` en « Infirmiers » |
| Configuration par défaut | salles `1` à `3`, sans pôle ni praticien (à compléter dans la page Contenus) |
| Exemple `data/config.example.json` | 12 salles, noms fictifs, regroupées en 4 pôles |

### Préparer la configuration avant l'installation

Pour déployer sans tout ressaisir sur place :

1. Copier `data/config.example.json` dans `data/config.json` et l'éditer : nom (`cabinet`), salles, durées, horaires. Les durées sont bornées : `duree_appel` de 5 à 120 s, `duree_diapo` de 3 à 120 s, `duree_historique` de 1 à 30 min ; `horaires` au format `HH:MM`.
2. Installer le Pi normalement, puis copier ce fichier dans `/var/lib/patiento/config.json` et redémarrer le service :

   ```bash
   sudo cp data/config.json /var/lib/patiento/config.json
   sudo chown appel:appel /var/lib/patiento/config.json
   sudo systemctl restart patiento
   ```

Pour modifier `config.json` à la main sur un Pi en service, **arrêter le service avant** (`sudo systemctl stop patiento`), sinon le serveur réécrit le fichier à la prochaine modification faite depuis la page Contenus. Un champ absent du fichier reprend sa valeur par défaut.

Pour changer la configuration de départ de toutes les futures installations (sans `config.json`), modifier `DEFAULT_CONFIG` en haut de `patiento/etat.py`.

### Valeurs fixées dans le code

Ce qui se change au quotidien se règle dans la page Contenus. Les valeurs ci-dessous sont plus rarement modifiées : elles sont écrites dans le code et se changent en éditant le fichier indiqué. Sur le Pi, relancer ensuite `sudo ./installer/install.sh` pour copier la nouvelle version.

| Valeur | Défaut | Fichier |
| --- | --- | --- |
| Texte au-dessus du nom de la structure quand il n'y a pas de diaporama | « Bienvenue » | `static/ecran.html` (bloc `.bienvenue`) |
| Nombre de derniers appels affichés sur la TV | 3 | `static/js/ecran.js` (`afficherRecents`, `slice(0, 3)`) |
| Vitesse de la voix du navigateur | 0,92 | `static/js/ecran.js` (`phrase.rate`) |
| Vitesse de défilement des messages | 120 px/s | `static/js/ecran.js` (`afficherMessages`) |
| Carillon (notes, durée, volume relatif) | 3 notes | `static/js/ecran.js` (fonction `carillon`) |
| Civilités proposées (et accord « attendu / attendue ») | M. et Mme | `static/appel.html`, `static/js/appel.js` et `patiento/etat.py` (`CIVILITES`, validation, annonce « Madame / Monsieur ») |
| Caractères autorisés et longueur du nom | lettres, espaces, tirets, apostrophes ; 40 | `patiento/etat.py` (`NOM_VALIDE`) |
| Taille maximale d'un diaporama | 200 Mo | `patiento/http.py` (`MAX_UPLOAD`) |
| Largeur des diapositives converties | 1920 px | `patiento/conversion.py` (`pdftoppm -scale-to-x 1920`) |
| Bornes des durées réglables | appel 5–120 s, diapositive 3–120 s, derniers appels 1–30 min | `patiento/etat.py` (`definir_reglages`) |
| Délai avant d'afficher « Connexion au serveur perdue » | 5 s | `static/js/ecran.js` (minuterie de l'alerte de connexion) |
| Durée de l'autorité locale et du certificat du Pi | 10 ans et 825 jours | `installer/certificats.sh` (`-days`) |
| Renouvellement du certificat du Pi | moins de 60 jours avant l'expiration | `installer/certificats.sh` (`-checkend`) |
| Alerte d'expiration d'un certificat fourni | 30 jours avant | `installer/certificats.sh` |

### Couleurs, voix et son

- **Couleurs** : toutes les couleurs sont des variables CSS en tête de `static/commun.css` (`--accent`, `--fond`, `--encre`…) et de `static/css/ecran.css` (`--nuit`, `--accent`, `--accent-vif`…). Changer ces valeurs suffit. Vérifier le contraste du texte sur la TV, qui doit rester lisible à plusieurs mètres.
- **Voix** : sans l'option `--avec-voix`, l'annonce utilise la voix du navigateur. Avec l'option, le script installe la voix Piper `fr_FR-siwis-medium` ; une autre voix française du [catalogue Piper](https://huggingface.co/rhasspy/piper-voices/tree/main/fr/fr_FR) s'utilise en changeant `VOIX_NOM` et `VOIX_URL` en tête de `installer/install.sh`, puis en relançant le script.
- **Son** : le volume se règle sur la TV. Le carillon est généré dans `static/js/ecran.js` (fonction `carillon`).

## Utilisation au quotidien

**Praticien** : ouvrir la page de sa salle, choisir **Mme** ou **M.**, saisir le nom de famille, cliquer sur **Appeler**. En cas de patients homonymes, renseigner l'initiale du prénom. L'aperçu montre la phrase exacte avant l'envoi. Les boutons de la liste permettent de rappeler ou d'annuler un appel. Appeler à nouveau un patient déjà en attente ne crée pas de doublon ; s'il est déjà à l'écran, l'annonce est rejouée.

**Secrétariat** : la page `/contenus` sert à changer un message ou gérer les documents du diaporama. **Administrateur** : en plus, modifier les salles et les praticiens, les réglages et les postes, sans toucher à l'installation.

**Navigation** : sur toutes les pages, le logo **+** en haut à gauche ramène à l'accueil.

**TV** : rien à faire. Elle affiche l'écran au démarrage et se reconnecte toute seule si le service redémarre.

## Confidentialité et sécurité

Les noms des patients, associés à une structure de soins, sont des données de santé indirectes. Patiento est conçu pour en conserver le moins possible :

- Les noms restent **en mémoire vive** : Patiento ne les écrit ni dans un fichier ni dans les journaux, et les efface de la liste après quelques minutes (5 par défaut) et à chaque redémarrage. Limites : le système peut, dans des cas rares, copier la mémoire sur le disque (swap) ou en faire un vidage (plantage). C'est pourquoi l'installeur remplace le swap disque par un swap compressé en mémoire (zram), sauf avec `--garder-swap`. Ce n'est pas une garantie absolue : un disque chiffré reste conseillé.
- L'annonce vocale est générée **en mémoire**, sans fichier audio.
- Par défaut, seuls la civilité et le nom de famille sont affichés, avec l'initiale du prénom en cas d'homonymes. Le format (civilité et nom, initiale et nom, ou numéro remis au patient), l'annonce vocale (complète, salle seule, aucune), l'affichage du pôle et du praticien sur l'appel et l'encart « Derniers appels » (désactivés par défaut) se règlent dans Contenus › Réglages, rubrique « Confidentialité de l'écran ».
- Sur un poste personnel, chaque utilisateur doit aussi **verrouiller la session du système** (Windows + L) en s'absentant : le verrouillage de Patiento ne protège que Patiento.
- Les échanges entre les postes et le Pi sont **chiffrés en HTTPS**, avec un certificat propre à la structure.
- Aucune ressource n'est chargée depuis Internet : polices, scripts et sons sont servis par le Pi.
- Patiento n'est pas fait pour Internet : **ne pas l'exposer**. Le réseau local ne suffit pas à protéger l'accès : chaque appareil doit être **autorisé** par l'administrateur (voir ci-dessous). Réserver tout de même ce réseau au personnel (pas de Wi-Fi partagé avec les patients), et limiter les ports 80 et 443 au réseau de la structure avec `--reseau`.

### Postes autorisés et rôles

Un appareil sans autorisation n'obtient que la page `/autoriser` (et `/certificat`). L'administrateur obtient un code avec `sudo patiento-admin` (chaque appel en crée un nouveau, valable 15 minutes) (ou `python3 server.py --code-admin`), s'autorise depuis `/autoriser`, puis crée dans Contenus des codes à usage unique (valables 15 minutes) pour les autres postes. Chaque poste reçoit un rôle :

| Rôle | Peut |
| --- | --- |
| `praticien` | appeler, rappeler et annuler, pour ses salles seulement |
| `secretariat` | en plus : messages et diaporama (pas les salles ni les réglages : réservés à l'administrateur) |
| `admin` | tout : salles, réglages, postes, utilisateurs, journal, voix |
| `ecran` | la TV : lecture seule |

Un poste révoqué perd l'accès immédiatement. Cinq mauvais codes bloquent l'adresse quelques minutes.

**PC partagé** : un poste marqué « partagé » est verrouillé par défaut. Le praticien y ouvre une session avec son nom d'utilisateur et son code personnel (`/api/session`), appelle uniquement ses salles, puis ferme sa session. Limites : le verrouillage protège Patiento, pas le reste du PC ; l'écran d'un PC partagé reste visible de qui passe derrière le praticien.

**Appel discret** : à la demande d'un patient, le praticien coche « discret » et saisit un numéro (10 caractères au maximum) : l'écran affiche « N° 12, salle 3 », la voix dit le numéro, et le nom n'est ni saisi ni conservé. **Format de l'appel** (`format_appel`) : `civilite_nom` (par défaut), `initiale_nom` ou `numero`. **Annonce vocale** (`annonce_vocale`) : `complete` (par défaut, le nom est prononcé), `salle` (seulement la salle) ou `aucune`. Le réglage par défaut prononce le nom : le dire aux patients (voir [`docs/conformite/`](docs/conformite/)).

**Journal** : `journal.log` consigne les actions (poste, salle, type d'action) sans jamais de nom de patient, conservé environ 6 mois et consultable par l'administrateur (`/api/journal`).

**Conformité** : des modèles (affichette, registre, violation, analyse d'impact, questions à trancher) sont dans [`docs/conformite/`](docs/conformite/). Ils aident, ils ne remplacent pas l'avis d'un DPO, de l'ordre ou d'un avocat, et rien ici ne dit qu'une structure est conforme.

Pour signaler une faille : voir [`SECURITY.md`](SECURITY.md).

## Maintenance

| Besoin | Commande |
| --- | --- |
| État du service | `systemctl status patiento` |
| Journal | `journalctl -u patiento -e` |
| Redémarrer | `sudo systemctl restart patiento` |
| Mettre à jour | `git pull` puis `sudo ./installer/install.sh` et `sudo reboot` (voir [Mettre à jour Patiento](#mettre-à-jour-patiento)) |
| Sauvegarder la configuration | copier `/var/lib/patiento/config.json`, `/var/lib/patiento/postes.json` (postes autorisés : sans lui, tous les postes sont à réautoriser), le dossier `/var/lib/patiento/diapos` pour le diaporama et le dossier `/var/lib/patiento/tls` pour garder la même autorité HTTPS en cas de réinstallation |
| Vérifier le certificat | `systemctl list-timers patiento-certificats` et `openssl x509 -in /var/lib/patiento/tls/serveur.crt -noout -enddate` |
| Renouveler le certificat maintenant | `sudo /usr/local/sbin/patiento-certificats /var/lib/patiento/tls appel --redemarrer` |

Après installation, une image de la carte microSD permet de remettre le boîtier en service en quelques minutes.

### Désinstaller

```bash
sudo systemctl disable --now patiento patiento-kiosque patiento-certificats.timer \
     patiento-tv-on.timer patiento-tv-off.timer patiento-parefeu 2>/dev/null   # une unité absente n'est pas une erreur
sudo rm -f /etc/systemd/system/patiento*.service /etc/systemd/system/patiento*.timer \
        /usr/local/sbin/patiento-certificats /usr/local/sbin/patiento-admin /usr/local/sbin/patiento-tv \
        /etc/chromium/policies/managed/patiento.json
sudo rm -rf /etc/patiento                     # options mémorisées et règles du pare-feu
sudo systemctl daemon-reload
sudo rm -r /opt/patiento                      # application
sudo rm -r /var/lib/patiento                  # données (config, diaporama, postes) : à sauvegarder avant
sudo userdel appel; sudo userdel -r patiento-ecran   # comptes système du service et de l'écran
sudo systemctl set-default graphical.target   # retrouver le bureau, si la machine en avait un
sudo nft delete table inet patiento 2>/dev/null   # pare-feu de Patiento (sinon retiré au prochain démarrage)
```

Restent en place, car utiles à la machine : les mises à jour automatiques (`/etc/apt/apt.conf.d/20auto-upgrades`, à supprimer si on n'en veut pas), le swap compressé zram s'il a été installé, et les paquets (cage, Chromium, poppler-utils…).

## Mettre à jour Patiento

La mise à jour remplace l'application (serveur et pages web) et **conserve tout le reste** :

- la configuration : salles, praticiens, messages, réglages ;
- les postes autorisés et les utilisateurs (`postes.json`) : aucun poste à réautoriser ;
- le diaporama ;
- le certificat HTTPS : les postes n'ont **rien à réinstaller** ;
- la voix Piper et le certificat de l'établissement, s'ils ont été installés : inutile de répéter `--avec-voix` ou `--certificat`.

Le Pi doit avoir accès à Internet pendant la mise à jour : le script récupère la nouvelle version et vérifie les paquets système.

### Étapes

1. **Sauvegarder les données** (recommandé, quelques secondes) :

   ```bash
   sudo tar czf ~/patiento-sauvegarde-$(date +%F).tar.gz -C /var/lib patiento
   ```

   L'archive contient la clé privée du certificat : la garder sur le Pi ou dans un endroit sûr.

2. **Récupérer la nouvelle version**, depuis le dossier cloné lors de l'installation :

   ```bash
   cd ~/patiento-app
   git pull
   ```

3. **Relancer l'installation** :

   ```bash
   sudo ./installer/install.sh
   ```

   Les options `--reseau`, `--hote`, `--garder-swap` et `--sans-pare-feu` de la première installation sont **mémorisées** dans `/etc/patiento/options` (format `clé=valeur`, sans secret) et reprises automatiquement. Une option passée de nouveau remplace la valeur mémorisée ; `--tous-reseaux`, `--sans-garder-swap` et `--avec-pare-feu` annulent une option mémorisée. La voix, le certificat fourni et les postes autorisés (`postes.json`) sont conservés. Seuls les minuteurs de la TV reprennent leurs heures par défaut.

4. **Redémarrer le Pi**, pour que la TV charge les nouvelles pages :

   ```bash
   sudo reboot
   ```

   Sur les postes des praticiens, actualiser la page (touche F5) si l'affichage semble ancien.

### Vérifier

| Vérification | Commande ou action |
| --- | --- |
| Version installée | `git log -1 --oneline` dans le dossier cloné |
| Service démarré | `systemctl status patiento` |
| Messages de démarrage (dont « Voix chargée ») | `journalctl -u patiento -e` |
| Fonctionnement | faire un appel de test depuis une page praticien |

### Revenir à la version précédente

```bash
cd ~/patiento-app
git log --oneline                 # repérer la version voulue (ex. : 5d747be)
git checkout 5d747be
sudo ./installer/install.sh && sudo reboot
```

Pour revenir ensuite à la dernière version : `git checkout main && git pull`, puis relancer l'installation.

Pour restaurer aussi les données sauvegardées :

```bash
sudo systemctl stop patiento
sudo tar xzf ~/patiento-sauvegarde-AAAA-MM-JJ.tar.gz -C /var/lib
sudo systemctl start patiento
```

### Sans git

Si Patiento a été copié sur le Pi sans `git clone` : télécharger la nouvelle version (bouton **Code › Download ZIP** sur la page du dépôt), la décompresser sur le Pi, puis lancer `sudo ./installer/install.sh` depuis ce nouveau dossier. Les données ne sont pas dans ce dossier : rien n'est perdu.

### Ajouter ou changer une option

| Besoin | Commande |
| --- | --- |
| Ajouter la voix Piper | `sudo ./installer/install.sh --avec-voix` |
| Changer de voix | modifier `VOIX_NOM` et `VOIX_URL` en tête de `installer/install.sh`, puis `sudo ./installer/install.sh --avec-voix` |
| Installer ou remplacer le certificat de l'établissement | `sudo ./installer/install.sh --certificat patiento.crt --cle patiento.key` |

## Réglages avancés

Le serveur se configure par variables d'environnement (le script d'installation les renseigne dans le service systemd) :

| Variable | Rôle | Défaut |
| --- | --- | --- |
| `APPEL_PORT` | port d'écoute HTTP | `8080` (le script d'installation utilise `80`) |
| `APPEL_PORT_HTTPS` | port d'écoute HTTPS, utilisé seulement si `tls/serveur.crt` et `tls/serveur.key` existent dans le dossier des données | `443` |
| `APPEL_HOST` | adresse d'écoute | `0.0.0.0` |
| `APPEL_DATA` | dossier des données | `./data` (`/var/lib/patiento` après installation) |
| `APPEL_TTS_MODEL` | chemin d'une voix Piper (`.onnx`) | vide : voix du navigateur |
| `APPEL_HOTES` | noms DNS acceptés en plus de l'adresse du Pi, séparés par des virgules (le script d'installation l'écrit avec `--hote`) | vide |
| `PATIENTO_IPS` | (script `certificats.sh` uniquement) adresses IP à inclure dans le certificat, si `hostname -I` n'existe pas | IP détectées automatiquement |

Pour installer sur un autre port : `sudo APPEL_PORT=8080 ./installer/install.sh` (le pare-feu ouvre alors ce port et le 443). Avec `sudo`, vérifier que la variable est bien transmise (`sudo --preserve-env=APPEL_PORT` si nécessaire).

### API

Les pages s'appuient sur une API JSON simple, utilisable pour des tests ou une intégration :

| Méthode | Chemin | Corps ou rôle |
| --- | --- | --- |
| GET | `/evenements` | flux SSE de l'état |
| GET | `/api/etat` | état (JSON) filtré selon le rôle : sans nom de patient pour un poste verrouillé ou une salle qui n'est pas la sienne, texte de l'annonce réservé à l'écran |
| GET | `/api/voix/<id>` | WAV de l'annonce (si Piper est installé) |
| GET | `/raccourci/<salle>.url` | raccourci bureau Windows |
| GET | `/certificat` | guide d'installation du certificat, avec vérification automatique de la connexion HTTPS |
| GET | `/certificat.crt` | certificat de l'autorité locale (mode par défaut), accessible aussi en HTTP |
| POST | `/api/appel` | `{salle, civilite: "Mme"\|"M.", nom, precision}` |
| POST | `/api/rappel` | `{id}` |
| POST | `/api/annulation` | `{id}` |
| POST | `/api/messages` | `{texte, jusqu_au: "AAAA-MM-JJ"\|""}` |
| POST | `/api/messages/suppression` | `{id}` |
| POST | `/api/salles` | `{salles: [{salle, pole, praticien}]}` |
| POST | `/api/reglages` | `{cabinet, duree_appel, duree_diapo, duree_historique, horaires: {debut, fin}}` |
| POST | `/api/diaporama` | fichier brut dans le corps, nom dans l'en-tête `X-Nom-Fichier` (encodé en URL) |
| POST | `/api/diaporama/suppression` | `{}` (retire tous les documents) |
| POST | `/api/diaporama/document/suppression` | `{id}` (retire un document) |
| POST | `/api/diaporama/ordre` | `{ids: [...]}` (tous les documents, dans le nouvel ordre) |
| GET | `/api/moi` | poste, rôle et salles de l'appareil |
| GET | `/api/postes`, `/api/journal` | liste des postes, journal d'actions (admin) |
| POST | `/api/autoriser` | `{code, ...}` : autoriser un appareil (public, limité) |
| POST | `/api/postes` | `{nom, role, salles, partage, titulaire}` : crée un code à usage unique (admin) |
| POST | `/api/postes/revocation` | `{id}` (admin) |
| POST | `/api/utilisateurs`, `/code`, `/suppression` | gestion des utilisateurs de PC partagé (admin) |
| POST | `/api/session`, `/api/session/fin` | ouvrir et fermer une session sur un PC partagé |

`/api/appel` accepte aussi `numero`, `discret` et `prononciation`. Les pages et l'API exigent un poste autorisé (cookie) et un jeton anti-CSRF pour les écritures : l'exemple `curl` ci-dessous montre la séquence complète sur un serveur de test. Les diaporamas acceptent les PDF et les images (PNG, JPG), pas les présentations : exporter en PDF depuis PowerPoint ou LibreOffice (100 pages au maximum).

Codes de réponse : `200` (succès), `201` (appel créé), `202` (diaporama reçu, conversion lancée), `400` (saisie invalide), `401` (poste non autorisé), `403` (droits insuffisants, poste verrouillé, jeton anti-CSRF absent, origine ou hôte refusé), `404` (salle, appel ou page introuvable), `409` (une conversion est déjà en cours), `415` (type de contenu refusé), `429` (trop d'essais ou trop de requêtes), `500` (écriture impossible sur le disque). Les erreurs renvoient `{"erreur": "…"}` avec un message en français.

```bash
# Serveur de test : code administrateur, autorisation du poste (cookie), jeton anti-CSRF, puis appel.
CODE=$(python3 server.py --code-admin)
curl -s -c cookies.txt -X POST localhost:8080/api/autoriser -H 'Content-Type: application/json' -d "{\"code\":\"$CODE\"}"
JETON=$(curl -s -b cookies.txt localhost:8080/api/moi | python3 -c 'import json,sys; print(json.load(sys.stdin)["jeton_csrf"])')
curl -s -b cookies.txt -X POST localhost:8080/api/appel -H 'Content-Type: application/json' \
  -H "X-Patiento-Jeton: $JETON" -d '{"salle":"3","civilite":"Mme","nom":"Martin"}'
```

Supprimer ensuite `cookies.txt`.

## Dépannage

| Problème | Solution |
| --- | --- |
| « La connexion n'est pas privée » ou « Avertissement : risque probable de sécurité » | Le poste ne fait pas confiance au certificat. Ouvrir `http://IP-DU-PI/certificat` et suivre le guide. Si l'avertissement apparaît sur tous les postes d'un coup, vérifier que l'adresse utilisée est bien l'IP ou le nom du Pi. |
| « Certificat non reconnu » avec un certificat d'établissement | Le poste n'a pas l'autorité de l'établissement, ou l'adresse utilisée n'est pas couverte par le certificat : voir avec le service informatique. |
| Le guide réapparaît après « C'est fait » | Fermer et rouvrir le navigateur. Sous Firefox, importer le certificat dans Firefox lui-même. |
| Pas de son sur le PC de test | Cliquer une fois sur l'écran : le navigateur bloque le son tant qu'on n'a pas interagi avec la page. Le kiosque du Pi est lancé avec l'option qui lève ce blocage. |
| « Les présentations ne sont plus acceptées » ou diaporama refusé | Exporter la présentation en PDF (PowerPoint ou LibreOffice : Fichier, Exporter) et déposer le PDF ; 100 pages et 200 Mo au maximum. |
| Poste renvoyé vers `/autoriser`, ou « Poste non autorisé » | Le poste n'est pas (ou plus) autorisé : l'administrateur crée un code dans Contenus, ou en obtient un nouveau avec `sudo patiento-admin`. Cinq mauvais codes bloquent l'adresse quelques minutes. |
| Poste partagé verrouillé | Choisir son nom et saisir son code personnel ; en cas d'oubli, l'administrateur change le code dans Contenus. |
| « Connexion au serveur perdue » sur la TV | Vérifier que le service tourne (`systemctl status patiento`). L'écran se reconnecte tout seul. |
| L'écran reste noir | Vérifier les minuteurs de la TV (`systemctl list-timers 'patiento-tv-*'`, 21 h et 8 h par défaut), les horaires dans `/contenus` (la page passe au noir en dehors de la plage réglée) et l'heure du Pi. |
| Page inaccessible depuis un poste | Vérifier que le poste est sur le même réseau que le Pi (et dans `--reseau` s'il a été fourni) et que l'IP du Pi n'a pas changé (réservation DHCP). |
| « La salle N n'existe pas » | La salle a été renumérotée ou retirée : redonner au praticien son nouveau lien depuis `/contenus`. |
| « Impossible d'écouter sur le port » au lancement | Le port est déjà utilisé par un autre programme : relancer sur un autre port, par exemple `APPEL_PORT=8081 python3 server.py`. |

## Contenu du dépôt

```
Patiento/
├── server.py                 point d'entrée du serveur (bibliothèque standard Python uniquement)
├── patiento/                 serveur : état, postes, journal, conversion, HTTP
├── tests/                    tests (`python3 -m unittest discover -s tests`)
├── static/                   pages web : accueil, appel, contenus, écran, certificat
│   ├── commun.css, commun.js styles et utilitaires partagés
│   ├── css/, js/             styles et scripts propres à chaque page
│   ├── autoriser.html        autorisation d'un poste
│   └── polices/              police Atkinson Hyperlegible Next, servie en local
├── installer/install.sh      installation complète sur Raspberry Pi
├── installer/certificats.sh  autorité locale et certificat HTTPS du Pi
├── data/config.example.json  exemple de configuration (noms fictifs)
├── docs/conformite/          modèles pour la structure (affichette, registre…)
├── docs/                     manuel utilisateur et captures d'écran du README (données fictives)
├── LICENSE                   licence MIT
└── README.md
```

Le fichier `data/config.json`, le diaporama et tout le reste de `data/` ne sont **pas versionnés** (voir `.gitignore`) : la configuration réelle d'une structure ne part jamais dans le dépôt.

## Licence et crédits

Patiento est distribué sous **licence MIT** (voir [`LICENSE`](LICENSE)) : il peut être utilisé, modifié et redistribué librement, y compris dans un cadre professionnel, à condition de conserver la mention de copyright. Il est fourni sans garantie.

- Police [Atkinson Hyperlegible Next](https://github.com/googlefonts/atkinson-hyperlegible-next), sous licence SIL Open Font License 1.1 (`static/polices/LICENCE-OFL.txt`).
- Synthèse vocale facultative : [Piper](https://github.com/rhasspy/piper) et ses voix françaises. `piper-tts` 1.8.0 est sous licence **GPL-3.0-or-later** ([PyPI](https://pypi.org/project/piper-tts/1.8.0/)) : ses obligations ne s'appliquent qu'en cas de redistribution, pas à une utilisation sur sa propre machine. La voix `fr_FR-siwis-medium` vient du dépôt `rhasspy/piper-voices` (MIT) et de données SIWIS sous **CC-BY 4.0** ([fiche du modèle](https://huggingface.co/rhasspy/piper-voices/blob/main/fr/fr_FR/siwis/medium/MODEL_CARD)), qui autorise tout usage avec mention de la source. Ni l'un ni l'autre n'est inclus dans le dépôt : ils ne s'installent qu'avec l'option `--avec-voix`.
