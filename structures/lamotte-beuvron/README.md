# Déploiement : maison de santé de Lamotte-Beuvron

Fiche de déploiement propre à la [maison de santé pluriprofessionnelle de Lamotte-Beuvron](https://www.coeurdesologne.com/jentreprends/chercher-un-local/la-maison-de-sante-pluriprofessionnelle/). **Ce dossier reste dans le dépôt privé** : il n'est jamais publié dans `patiento-app`.

Le fonctionnement général, l'installation et la maintenance sont décrits dans le [README principal](../../README.md). Version installée : **2.1.0** (29/11/2026, VM 900 ; diaporama en plusieurs documents, l'ancien diaporama est devenu le premier document) (postes autorisés, rôles, pare-feu, kiosque, HDMI-CEC).

## Déploiement provisoire (depuis le 28/11/2026)

En attendant le Pi sur place, Patiento est **hébergé chez Alan** et la MSP y accède par Internet. Le Pi décrit plus bas reste la cible.

| Élément | Valeur |
| --- | --- |
| Machine | VM 900 `patiento-lamotte` sur nexus (Proxmox), Debian 13 amd64, 2 vCPU, 2 Go, 16 Go (`nvme-vms`), démarrage automatique, agent QEMU (sauvegardes avec gel du disque), fuseau Europe/Paris |
| Adresse | `192.168.0.150/24` **fixe** (cloud-init), passerelle `192.168.0.254`, DNS `192.168.0.201` puis `192.168.0.211` |
| Adresse publique | `https://msp.lystria.fr` |
| Installation | `install.sh --avec-voix --hote msp.lystria.fr --reseau 192.168.0.100/32` (options mémorisées) + `config.json` de ce dossier ; kiosque et minuteurs TV **désactivés** (`systemctl disable --now patiento-kiosque patiento-tv-on.timer patiento-tv-off.timer`) |
| Écran | navigateur intégré de la Hisense (VIDAA) sur `https://msp.lystria.fr/ecran`, poste au rôle **écran** ; la TV est donc sur le réseau de la MSP |
| Postes | praticiens uniquement, dont un au rôle administrateur |
| Sauvegarde | tâche Proxmox de 2 h vers PBS (VM 900 ajoutée le 28/11/2026, première sauvegarde réussie) |

Chemin d'accès, trois filtres successifs :
1. **Cloudflare** (proxy orange) : règle WAF qui bloque `msp.lystria.fr` pour toute IP autre que l'IP publique de la MSP.
2. **NPM** (CT 100, `192.168.0.100`) : proxy host `msp.lystria.fr` → `https://192.168.0.150:443`, certificat Let's Encrypt (DNS Cloudflare), liste d'accès limitée à l'IP de la MSP. NPM lit l'IP réelle dans `CF-Connecting-IP`, seulement pour les plages Cloudflare.
3. **Pare-feu de la VM** : 80 et 443 ouverts à NPM seul, SSH depuis le réseau local.

L'IP publique de la MSP n'est écrite que dans Cloudflare et NPM, jamais dans le dépôt. Si elle change, mettre à jour les deux.

Exploitation :
- Code administrateur : `ssh admin@192.168.0.150 sudo patiento-admin`, à saisir depuis un PC **de la MSP** (seule IP autorisée).
- Mise à jour : copier le code sur la VM puis `sudo ./installer/install.sh` (les options mémorisées sont reprises), puis `sudo systemctl disable --now patiento-kiosque patiento-tv-on.timer patiento-tv-off.timer` (l'installeur les réactive).
- Retour arrière : snapshots Proxmox `avant-statique-20261128`, `avant-correctifs-20261128`, `avant-2-0-1-20261129`, `avant-2-1-0-20261129` ou sauvegarde PBS.
- Après un changement d'IP ou de nom : `sudo systemctl start patiento-certificats.service` (le certificat ne se refait sinon qu'une fois par mois).

Points d'attention :
- **Hébergement de données de santé** chez un tiers (obligation HDS, article L.1111-8 du code de la santé publique) : **à faire valider** (DPO, ordre, juriste) et à mentionner dans le registre.
- Disponibilité : une coupure de la connexion, de nexus ou de la VM arrête les appels à la MSP ; l'écran se reconnecte seul au retour.
- Diaporama : Cloudflare (offre gratuite) refuse les envois de plus de **100 Mo**.
- Toute la MSP sort par la même IP : la limite de 10 essais de code par minute vaut pour toute la structure.
- Son de la TV après un rechargement de la page (mise à jour, coupure) : non testé dans le navigateur VIDAA ; un clic de télécommande peut être nécessaire.

## La structure

- Patiento sert le **pôle kinésithérapie** seul : **8 salles**.
- Logiciel métier : **Kiné+4000** (Cegedim). Aucune intégration : la saisie du nom est manuelle.
- Horaires d'ouverture : **8 h à 21 h**.
- Un **responsable informatique** existe, mais il n'est pas encore informé du projet : à rencontrer avant la mise en service (réseau, IP fixe, rôles RGPD).

## Décisions de la structure (connues au 27/11/2026)

| Question (voir `docs/conformite/questions-a-trancher.md`) | Réponse |
| --- | --- |
| Format d'appel | civilité et nom : « Mme Martin est attendue en salle 3 » (`format_appel` = `civilite_nom`) |
| Annonce vocale | nom prononcé (`annonce_vocale` = `complete`) : **affichette obligatoire** pour informer les patients |
| Visibilité de l'écran | la TV n'est pas visible depuis l'extérieur de la salle d'attente |
| Appel discret | **à définir** (comment le patient le demande, qui l'indique au praticien) |
| Responsable, registre, violation | **à voir avec le responsable informatique** |
| Analyse d'impact, DPO, validation de l'affichage nominatif | **à voir plus tard** |
| Postes | **PC personnels**, rôle **praticien** uniquement (pas de PC partagé, pas de secrétariat) |
| Mise à jour du diaporama | les praticiens s'organisent entre eux |

## Configuration

Fichier : [`config.json`](config.json). Il ne contient aucun nom de praticien ni de patient : les noms et la numérotation définitive des salles se saisissent **sur place**, dans la page Contenus.

| Réglage | Valeur |
| --- | --- |
| Nom affiché | Maison de santé de Lamotte-Beuvron (à confirmer sur place) |
| Salles 1 à 8 | Kinésithérapie |
| Format d'appel | civilité et nom |
| Annonce vocale | complète (nom prononcé) |
| Durée d'un appel | 25 s |
| Durée par diapositive | 10 s |
| Derniers appels visibles | 5 min |
| Écran allumé | de 08:00 à 21:00 (minuteurs TV `patiento-tv-on/off` : 8 h et 21 h) |

## Matériel

| Élément | Choix |
| --- | --- |
| Ordinateur | Raspberry Pi 5, 4 Go, Debian 13 / Raspberry Pi OS (le bureau est remplacé par le kiosque) |
| Réseau | câble Ethernet, IP fixe par réservation DHCP auprès du responsable informatique |
| TV | **Hisense 40A5S** (40", Full HD, VIDAA, HDMI-CEC), fixée en hauteur sur un mur visible de toute la salle, support inclinable |
| Son | haut-parleurs de la TV, par le HDMI |

### Réglages de la Hisense 40A5S

- Désactiver la **mise en veille automatique** (sinon la TV s'éteint après quelques heures sans télécommande).
- Activer le **HDMI-CEC** : le Pi allume la TV à 8 h et l'éteint à 21 h. Si le CEC ne répond pas, prise programmable.
- Laisser la TV **hors réseau** : seul le Pi est connecté.

## Mise en service

Le Pi d'essai (prism) n'est pas dans l'état final : bureau et ancien kiosque restaurés, Patiento 2.0 installé **sans pare-feu**, aucun poste autorisé. Le réinstaller proprement :

```bash
git clone https://github.com/r3yyz/Patiento.git    # dépôt privé
cd Patiento
sudo ./installer/install.sh --avec-voix --avec-pare-feu   # ajouter --reseau CIDR si le responsable informatique le fournit
sudo cp structures/lamotte-beuvron/config.json /var/lib/patiento/config.json
sudo chown appel:appel /var/lib/patiento/config.json
sudo systemctl restart patiento
sudo reboot
```

Noter le **code administrateur** et l'**empreinte du certificat** affichés à la fin de l'installation (`sudo patiento-admin` redonne un code, valable 15 minutes). Puis :

1. Depuis le PC de l'administrateur : `http://IP-DU-PI/autoriser`, saisir le code, installer le certificat (guide automatique), ouvrir `/contenus`.
2. Saisir les salles et les praticiens.
3. Pour chaque praticien : créer un **code d'autorisation** au rôle *praticien*, limité à sa salle. Le praticien le saisit sur `/autoriser` depuis son PC, installe le certificat, puis met en favori le lien de sa salle ou télécharge le raccourci bureau.
4. Poser l'**affichette** (`docs/conformite/affichette.md`, variante nom prononcé) une fois le contact du responsable connu.

Connexion sécurisée : pas d'autorité de certification ni de domaine Windows, donc **autorité locale autosignée** (mode par défaut). Comparer l'empreinte sur chaque poste.

## Rappels pour la mise en place

- [ ] Prise électrique et prise réseau à hauteur de la TV (sinon goulotte).
- [ ] Mise en veille de la Hisense désactivée, allumage et extinction par CEC testés.
- [ ] IP fixe et, si possible, réseau à indiquer à `--reseau` : voir avec le responsable informatique.
- [ ] Réinstallation propre du Pi en 2.0 (pare-feu compris), voir ci-dessus.
- [ ] Première mise à jour réelle (`git pull`, `install.sh`, `reboot`) : la voix et le certificat sont-ils conservés ?
- [ ] Guide du certificat sur Android (Windows, Mac et iPhone validés).
- [ ] Procédure d'appel discret décidée et expliquée aux praticiens.
- [ ] Documents de conformité complétés (affichette, registre, violation) avec le responsable.
- [ ] Hébergement provisoire chez Alan : avis sur l'obligation HDS, mention au registre.
- [ ] Son de la TV après rechargement de la page dans le navigateur VIDAA.

Déjà fait : minuteur des certificats (exécuté le 01/11/2026 sur le Pi d'essai) ; désinstallation puis réinstallation de la 2.0 le 27/11/2026 (HTTPS, codes admin et praticien, salle refusée hors autorisation, appel, rappel, annulation, voix Piper, kiosque, aucun nom sur disque) ; lisibilité depuis le fond de la salle, carillon, volume et voix Piper ; gêne de l'encart « Derniers appels » ; ports 80 et 443 ; kiosque au démarrage ; guide du certificat sur Windows, Mac et iPhone.

## Licences de la voix

Usage interne dans la structure : **aucune restriction** (vérifié le 27/11/2026).

- `piper-tts` 1.8.0 : **GPL-3.0-or-later** ([PyPI](https://pypi.org/project/piper-tts/1.8.0/)). Les obligations de la GPL ne s'appliquent qu'en cas de **redistribution** du logiciel ; l'installer et l'utiliser sur le Pi n'en déclenche aucune. Patiento ne l'inclut pas : il est téléchargé à part avec `--avec-voix`.
- Voix `fr_FR-siwis-medium` : dépôt `rhasspy/piper-voices` sous **MIT** ; données d'origine SIWIS sous **CC-BY 4.0** ([fiche du modèle](https://huggingface.co/rhasspy/piper-voices/blob/main/fr/fr_FR/siwis/medium/MODEL_CARD)), qui autorise tout usage avec mention de la source.
