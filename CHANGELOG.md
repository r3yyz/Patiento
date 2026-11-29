# Journal des versions

## 2.1.0

- Diaporama en plusieurs documents : on dépose un ou plusieurs PDF ou images à la fois, chacun s'ajoute à la suite au lieu de remplacer le diaporama. Liste « Documents du diaporama » dans la page Contenus : aperçu, nombre de diapositives, date, boutons ↑ / ↓ pour l'ordre, Retirer, Tout retirer, Voir toutes les diapositives. Un fichier refusé n'empêche pas les autres d'être ajoutés.
- Limites : 100 pages et 200 Mo par fichier (inchangé), 20 documents et 200 diapositives en tout.
- API : `/api/diaporama/document/suppression` `{id}` et `/api/diaporama/ordre` `{ids}`. Le diaporama déjà en ligne devient le premier document de la liste lors de la mise à jour.
- Le message de conversion est effacé quand on vide le diaporama.
- Intégration continue : Ubuntu 24.04 (Python 3.9 n'est plus fourni sur ubuntu-latest), une version de Python en échec n'annule plus l'autre, analyse des dépendances de la voix sans les installer.

## 2.0.1

Corrections issues des essais sur une machine virtuelle Debian 13 amd64.

- Serveur : file d'attente des connexions portée de 5 à 128. Avec plusieurs postes ou derrière un relais, des connexions étaient coupées et une page pouvait s'afficher sans style ni police.
- Installeur : paquet `kbd` ajouté (la commande `chvt` du kiosque manquait sur une Debian minimale, l'écran restait noir).
- Installeur : le pare-feu démarre sans les dépendances par défaut de systemd, ce qui supprime un cycle de démarrage avec cloud-init sur les machines virtuelles.
- Guide du certificat : un bouton par appareil (Windows, Mac, iPhone/iPad, Android, Firefox), l'appareil détecté est présélectionné ; étapes revues.
- Mobile : la notification s'affiche en haut de l'écran et ne cache plus la liste des appels.
- README : licences de la voix précisées, procédure de désinstallation complète, essai amd64.
- Essais réels : machine virtuelle Debian 13 amd64 ajoutée (installation complète, pare-feu, kiosque, voix).

## 2.0.0

Mise en conformité suite à un audit de sécurité et de conformité.

- Postes autorisés par code à usage unique, rôles (praticien, secrétariat, administrateur, écran), PC partagé avec sessions et verrouillage, révocation.
- Journal d'actions sans nom de patient.
- Formats d'appel (civilité et nom, initiale et nom, numéro), appel discret, annonce vocale réglable.
- Diaporama : PDF et images seulement (100 pages au maximum), conversion isolée.
- En-têtes de sécurité, limites de requêtes, protection CSRF.
- Installeur : pare-feu nftables, swap compressé (zram), kiosque à la place du bureau, pilotage de la TV en HDMI-CEC, options `--reseau`, `--garder-swap`, `--sans-pare-feu`, dépendances Piper épinglées avec empreintes.
- Documentation : manuel, modèles de conformité (`docs/conformite/`), `SECURITY.md`.
- Essais réels : Raspberry Pi 5 sous Debian 13 et conteneur Debian 13 arm64. Non essayé : amd64, Ubuntu, mini PC.

## 1.0.0

Première version publiée.
