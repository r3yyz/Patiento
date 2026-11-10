# Journal des versions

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
