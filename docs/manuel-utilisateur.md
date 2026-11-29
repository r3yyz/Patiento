# Manuel utilisateur de Patiento

Ce manuel explique, pas à pas, toutes les manipulations du quotidien. Il s'adresse à trois profils :

| Profil | Ce qu'il fait | Chapitres utiles |
| --- | --- | --- |
| **Praticien** | appelle ses patients depuis son PC ou son smartphone | [1](#1-premiers-pas), [2](#2-praticien--appeler-un-patient), [7](#7-questions-fréquentes), [aide-mémoire](#aide-mémoire-du-praticien) |
| **Secrétariat, gestionnaire** | gère ce qu'affiche l'écran : messages et diaporama (les salles, les réglages et les postes sont réservés à l'administrateur) | [1](#1-premiers-pas), [3](#3-secrétariat--gérer-lécran), [4](#4-comprendre-lécran-de-la-salle-dattente), [7](#7-questions-fréquentes) |
| **Administrateur** | installe, équipe les postes, met à jour, sauvegarde | tous, en particulier [5](#5-administrateur) et [l'annexe](#annexe--installer-le-certificat-sur-un-appareil) |

L'installation technique est décrite dans le [README](../README.md). Ce manuel suppose que Patiento est déjà installé.

## Sommaire

1. [Premiers pas](#1-premiers-pas)
2. [Praticien : appeler un patient](#2-praticien--appeler-un-patient)
3. [Secrétariat : gérer l'écran](#3-secrétariat--gérer-lécran)
4. [Comprendre l'écran de la salle d'attente](#4-comprendre-lécran-de-la-salle-dattente)
5. [Administrateur](#5-administrateur)
6. [Bonnes pratiques de confidentialité](#6-bonnes-pratiques-de-confidentialité)
7. [Questions fréquentes](#7-questions-fréquentes)
8. [Annexe : installer le certificat sur un appareil](#annexe--installer-le-certificat-sur-un-appareil)
9. [Aide-mémoire du praticien](#aide-mémoire-du-praticien)

### Vocabulaire

| Terme | Signification |
| --- | --- |
| **Écran** ou **TV** | la télévision de la salle d'attente, pilotée par un petit boîtier (Raspberry Pi) |
| **Salle** | un lieu où l'on appelle un patient : cabinet de consultation, box, salle de soins. Elle porte un numéro (`3`) ou un nom court (`Soins`) |
| **Pôle** | un regroupement de salles (« Médecine », « Kinésithérapie »…), facultatif |
| **Appel** | l'affichage en grand d'un patient sur la TV, avec carillon et annonce vocale |
| **Derniers appels** | l'encart qui rappelle, sur la TV, les trois derniers patients appelés |
| **Adresse de Patiento** | l'adresse à taper dans le navigateur, fournie par l'administrateur, par exemple `https://192.168.1.50` |

---

## 1. Premiers pas

### 1.1 Ouvrir Patiento

Patiento s'utilise dans un **navigateur web** (Edge, Chrome, Safari, Firefox), depuis n'importe quel poste ou smartphone connecté au **réseau de la structure**. Il n'y a rien à installer, à part le certificat de sécurité et l'autorisation de l'appareil la première fois (voir 1.2).

1. Ouvrir le navigateur.
2. Taper l'adresse de Patiento fournie par l'administrateur.
3. La page d'accueil propose trois choix :
   - **Appeler un patient** : choisir sa salle, puis appeler ;
   - **Contenus de l'écran** : messages, diaporama, salles et réglages ;
   - **Écran de la salle d'attente** : voir ce qu'affiche la TV (s'ouvre dans un nouvel onglet). Ce choix n'est proposé qu'aux administrateurs.

Sur toutes les pages, le **logo « + »** en haut à gauche ramène à l'accueil.

### 1.2 Première connexion sur un nouvel appareil

Les échanges avec Patiento sont **chiffrés**, et chaque appareil doit être **autorisé** par l'administrateur avant d'être utilisé. Deux étapes, à faire **une seule fois par appareil** :

1. **Faire confiance au certificat de la structure.** Si la page **« Une étape avant de continuer »** s'affiche, suivre les étapes indiquées (adaptées à l'appareil : Windows, Mac, iPhone, Android…), puis cliquer sur **C'est fait, continuer**. Sous Windows, aucun droit d'administrateur n'est nécessaire.
2. **Saisir le code d'autorisation.** La page **Autoriser cet appareil** (`/autoriser`) demande un code de 8 caractères, donné par l'administrateur (valable 15 minutes, à usage unique). Le saisir, puis valider. L'appareil reçoit le rôle prévu (praticien, secrétariat…) et, pour un praticien, ses salles.

Sans autorisation, l'appareil n'a accès à aucune page de Patiento. Après 5 codes faux, l'appareil est bloqué quelques minutes. Si l'appareil est perdu ou change de main, prévenir l'administrateur : il le révoque.

Le détail par appareil est dans l'[annexe](#annexe--installer-le-certificat-sur-un-appareil).

### 1.3 Le voyant de connexion

En haut à droite des pages, un voyant indique l'état de la liaison avec l'écran :

| Voyant | Signification |
| --- | --- |
| 🟢 **Connecté** | tout fonctionne, les informations sont à jour en temps réel |
| 🟠 **Reconnexion…** | la liaison est coupée (Wi-Fi instable, boîtier qui redémarre). La page se reconnecte toute seule en quelques secondes |

Si le voyant reste orange plus d'une minute, voir [Questions fréquentes](#7-questions-fréquentes).

---

## 2. Praticien : appeler un patient

### 2.1 Ouvrir sa page d'appel

Chaque salle a sa propre page. Trois façons de l'ouvrir :

- **Le favori** (recommandé) : sur un appareil déjà autorisé (voir 1.2), ouvrir le lien de sa salle une première fois, puis l'ajouter aux favoris du navigateur (étoile dans la barre d'adresse, ou Ctrl + D / ⌘ + D).
- **Le raccourci sur le bureau** (Windows) : le secrétariat peut fournir un fichier « Appel salle N » à placer sur le bureau. Un double-clic ouvre la page.
- **Depuis l'accueil** : **Appeler un patient**, puis cliquer sur sa salle dans la liste **Choisissez votre salle**.

En haut de la page s'affichent le numéro de la salle (« Salle 3 ») ainsi que, si l'administrateur l'a activé (désactivé par défaut), le pôle et le praticien.

> **Sur smartphone**, ajouter la page à l'écran d'accueil pour l'ouvrir comme une application. Sur iPhone : bouton **Partager** › **Sur l'écran d'accueil**. Sur Android : menu **⋮** › **Ajouter à l'écran d'accueil**.

### 2.2 Appeler un patient

1. **Civilité** : cliquer sur **Mme** ou **M.** (obligatoire).
2. **Nom de famille** : saisir le nom du patient.
   - Lettres, espaces, tirets et apostrophes uniquement, 40 caractères au maximum.
   - Les majuscules sont corrigées automatiquement : « MARTIN » ou « martin » devient « Martin ».
3. **Initiale prénom** (facultatif) : seulement en cas d'**homonymes** présents en même temps, par exemple deux « Mme Martin ». Saisir « J » pour afficher « Mme Martin J. ».
4. Vérifier l'**aperçu**, qui montre la phrase exacte qui s'affichera : « M. Dubois est attendu en salle 3 ».
5. Cliquer sur **Appeler** (ou appuyer sur Entrée).

Une notification confirme l'envoi : « Appel envoyé : M. Dubois ». Le formulaire se vide, prêt pour le patient suivant.

### 2.3 Ce qui se passe ensuite

- La TV affiche le nom du patient **en plein écran**, avec la salle, pendant **25 secondes** (durée réglable par l'administrateur).
- Un **carillon** retentit, puis une **voix** annonce : « Madame Martin est attendue en salle 3 ».
- Si plusieurs praticiens appellent en même temps, les appels **passent l'un après l'autre**, dans l'ordre d'arrivée.
- Si l'administrateur a activé l'encart **Derniers appels** (désactivé par défaut), le patient y reste quelques minutes (5 par défaut). Sinon, le nom disparaît de la TV à la fin de l'affichage.

### 2.4 Suivre ses appels

Sous le formulaire, la liste **Appels de la salle N** montre les appels récents de **votre salle uniquement** :

| Étiquette | Signification |
| --- | --- |
| **En attente** | l'appel attend son tour, un autre patient est affiché |
| **À l'écran** | le patient est affiché en ce moment sur la TV |
| **Affiché à l'instant** / **Affiché il y a 3 min** | l'appel est terminé, le patient est dans les derniers appels |

Un appel disparaît de la liste au bout de quelques minutes (5 par défaut). Pour rappeler ce patient plus tard, il suffit de refaire un appel.

### 2.5 Rappeler un patient

Le patient n'est pas venu ? Cliquer sur **Rappeler** à côté de son nom :

- s'il est encore **à l'écran**, l'affichage repart pour une durée complète et l'annonce est rejouée ;
- si son appel est **terminé**, il est remis dans la file et réaffiché dès que possible.

Le même résultat s'obtient en refaisant un appel avec le même nom : Patiento ne crée pas de doublon.

### 2.6 Annuler un appel

Cliquer sur **Annuler** à côté du nom. L'appel est retiré immédiatement de la file, de l'écran s'il y est affiché, et de la liste des derniers appels.

**Faute de frappe dans le nom ?** Annuler l'appel erroné, puis refaire l'appel avec le bon nom.

### 2.7 Messages d'erreur possibles

| Message | Que faire |
| --- | --- |
| « Choisissez M. ou Mme. » | cliquer sur une civilité avant d'appeler |
| « Nom invalide… » | retirer les chiffres ou les caractères spéciaux du nom (40 caractères au maximum) |
| « La salle N n'existe pas. » | le lien de la salle a changé : demander le nouveau lien au secrétariat |
| « Salle inconnue. » | même cause : la salle a été renommée ou retirée |
| Voyant orange **Reconnexion…** | attendre quelques secondes ; si cela dure, prévenir l'administrateur |

### 2.8 Appel discret et PC partagé

- **Appel discret** : si un patient préfère ne pas être nommé, cocher **Appel discret** dans le formulaire, puis saisir un numéro (10 caractères au maximum) que le patient connaît. L'écran et la voix donnent ce numéro à la place du nom. Le numéro reste en mémoire, comme un nom.
- **PC partagé** : sur un poste partagé, la page affiche **Poste verrouillé**. Choisir son nom, saisir son code personnel, puis **Déverrouiller**. À la fin, cliquer sur **Fermer ma session** : le poste se verrouille. Ne jamais laisser une session ouverte en s'éloignant.

---

## 3. Secrétariat : gérer l'écran

Tout se fait depuis la page **Contenus de l'écran**, accessible depuis l'accueil. En haut de la page, une barre de raccourcis (**Diaporama**, **Messages**, **Salles**, **Liens d'appel**, **Réglages**) mène directement à chaque section. Elle reste visible quand on fait défiler la page.

Les sections **Salles**, **Postes**, **Réglages** et **Journal** sont réservées à l'administrateur : le secrétariat ne voit que le diaporama, les messages et les liens d'appel. Le bouton **Voir l'écran ↗** (administrateur seulement) ouvre, dans un nouvel onglet, exactement ce qu'affiche la TV. C'est pratique pour contrôler une modification.

Les modifications s'appliquent **immédiatement** sur la TV, sans redémarrage.

### 3.1 Messages défilants

Les messages défilent en bas de la TV : fermeture exceptionnelle, campagne de vaccination, rappel de la carte Vitale…

**Ajouter un message**

1. Section **Messages** › champ **Texte** : saisir le message (200 caractères au maximum).
2. **Jusqu'au (facultatif)** : choisir une date de fin si le message est temporaire. Le message est affiché **jusqu'à ce jour inclus**, puis retiré automatiquement le lendemain.
3. Cliquer sur **Ajouter**. La notification « Message ajouté. » confirme l'ajout.

**Comprendre la liste des messages**

| Étiquette | Signification |
| --- | --- |
| **Permanent** | pas de date de fin, affiché jusqu'à suppression |
| **Jusqu'au 15/11/2026** | affiché jusqu'à cette date incluse |
| **Expiré** | la date est passée : il n'est plus affiché sur la TV. Il sera nettoyé automatiquement au prochain ajout de message |

**Supprimer un message** : bouton **Supprimer** sur sa ligne.

> Plusieurs messages s'enchaînent sur la même bande, séparés par un point. Des messages courts se lisent mieux de loin.

### 3.2 Diaporama

> **Export PDF** : les présentations PowerPoint ou LibreOffice ne sont plus acceptées. Les exporter d'abord en PDF (Fichier › Exporter au format PDF, 100 pages au maximum), ou déposer des images PNG ou JPG.

Entre deux appels, la TV fait défiler un diaporama : informations de santé, horaires, présentation de l'équipe…

**Préparer la présentation**

- Format **16:9**.
- **Gros caractères**, peu de texte par diapositive : la TV est lue de loin.
- Ne rien mettre d'important dans le **coin inférieur droit** : l'encart « Derniers appels » s'y superpose pendant quelques minutes après chaque appel.
- Les **animations, transitions, vidéos et sons ne sont pas repris** : chaque diapositive devient une image fixe.

**Formats acceptés** : PDF (100 pages au maximum) ou image seule (`.png`, `.jpg`), 200 Mo par fichier. Le diaporama peut contenir jusqu'à 20 documents et 200 diapositives en tout. Les fichiers PowerPoint et LibreOffice doivent d'abord être exportés en PDF.

**Ajouter des documents**

1. Section **Diaporama** : glisser un ou plusieurs fichiers dans le cadre **Glisser les fichiers ici, ou cliquer pour les choisir**, ou cliquer dans le cadre pour les sélectionner (touche Ctrl ou Cmd pour en choisir plusieurs).
2. Les fichiers partent l'un après l'autre (« Fichier 2 sur 3 : … ») ; une barre montre l'envoi, puis l'état de la conversion. Compter de quelques secondes à quelques minutes selon la taille.
3. Chaque document s'ajoute **à la suite** des autres dans la liste **Documents du diaporama**. Un fichier refusé (format, taille) n'empêche pas les autres d'être ajoutés : un message indique lequel et pourquoi.

**Gérer les documents** : la liste montre pour chacun un aperçu, son nom, son nombre de diapositives et sa date d'ajout. La TV les passe dans l'ordre de la liste.
- **↑ / ↓** : changer la place d'un document ;
- **Retirer** : enlever un document (après confirmation) ;
- **Voir toutes les diapositives** : vignettes de toutes les pages, dans l'ordre de passage ;
- **Tout retirer** : vider le diaporama. La TV affiche alors « Bienvenue » et le nom de la structure.

**La durée de chaque diapositive** se règle dans **Réglages** (10 secondes par défaut).

| Problème | Solution |
| --- | --- |
| « Une conversion est déjà en cours. » | attendre la fin de la conversion précédente, puis recommencer |
| « Les présentations ne sont plus acceptées… » ou format refusé | exporter en PDF (PowerPoint : Fichier › Exporter) |
| « Fichier vide ou trop volumineux (200 Mo maximum). » | compresser les images avant l'export en PDF |
| Polices ou mise en page différentes | vérifier le PDF avant de le déposer : le rendu sera identique |
| « Échec de la conversion » ou « La conversion a pris trop de temps. » | réessayer avec la version PDF ; si le problème persiste, prévenir l'administrateur |

### 3.3 Salles, pôles et praticiens

*Section réservée à l'administrateur.* Par défaut, une installation neuve propose 3 salles (1 à 3), sans pôle ni praticien, à adapter au bâtiment.

Cette liste s'affiche en permanence en bas de la TV (« Salle 3 Dr Moreau »), regroupée par pôle.

Chaque ligne comporte trois champs :

| Champ | Contenu | Remarques |
| --- | --- | --- |
| **N° salle** | `3`, `B`, `Soins`… (10 caractères au maximum) | doit être unique ; figure dans le lien du praticien |
| **Pôle** | « Médecine », « Dentaire »… (facultatif) | les salles d'un même pôle doivent se **suivre** dans la liste pour être regroupées |
| **Praticien** | « Dr Dupont », « Cabinet infirmier »… | **vide = salle masquée** en bas de l'écran (on peut toujours y appeler) |

**Après toute modification, cliquer sur Enregistrer les salles.** La notification « Salles enregistrées. » confirme l'enregistrement. Tant qu'on n'a pas enregistré, la saisie en cours est conservée à l'écran, mais elle est perdue si on quitte la page.

**Cas courants**

| Situation | Manipulation |
| --- | --- |
| Un praticien remplace un collègue (congés, remplacement) | modifier le champ **Praticien** de la salle, puis **Enregistrer les salles**. Le lien de la salle ne change pas |
| Une salle est inoccupée | vider le champ **Praticien**, puis enregistrer : elle disparaît du bas de l'écran |
| Nouvelle salle | **+ Ajouter une salle**, remplir la ligne, puis enregistrer. Donner ensuite son lien au praticien (3.4) |
| Salle supprimée | **Retirer** sur sa ligne, puis enregistrer. Il faut garder au moins une salle |
| Renuméroter une salle | changer le **N° salle**, puis enregistrer. **Attention** : l'ancien lien du praticien ne fonctionne plus, il faut lui donner le nouveau (3.4) |

### 3.4 Liens d'appel des praticiens

La section **Liens d'appel des praticiens** liste l'adresse de chaque salle.

- **Copier** : copie l'adresse, à coller dans un e-mail ou une messagerie pour le praticien.
- **Raccourci bureau** : télécharge un fichier « Appel salle N » à placer sur le bureau du poste (Windows).

À faire à l'arrivée d'un nouveau praticien, à la création d'une salle ou après une renumérotation.

Un nouveau poste qui ouvre son lien est guidé automatiquement pour installer le certificat (voir 1.2). Le lien **Voir le guide d'installation**, dans cette section, ouvre ce guide pour équiper un appareil à l'avance.

### 3.5 Réglages

*Section réservée à l'administrateur.*

| Réglage | Rôle | Valeur par défaut | Limites |
| --- | --- | --- | --- |
| **Nom affiché en haut de l'écran** | nom de la structure, en haut de la TV | — | 80 caractères |
| **Durée d'un appel (s)** | temps d'affichage plein écran d'un appel | 25 s | 5 à 120 s |
| **Durée par diapositive (s)** | temps d'affichage de chaque diapositive | 10 s | 3 à 120 s |
| **Derniers appels visibles (min)** | temps pendant lequel un appel reste dans les derniers appels (et dans la liste du praticien) | 5 min | 1 à 30 min |
| **Écran allumé de … à …** | plage horaire de la **page** de l'écran ; en dehors, la page passe au noir (voir l'encadré ci-dessous : cela ne pilote pas la TV) | 08:00 à 21:00 | une plage qui passe minuit est possible, par exemple 22:00 à 06:00 |
| **Verrouillage des PC partagés après (min)** | inactivité avant le verrouillage d'une session sur un PC partagé | 5 min | 1 à 30 min |

Cliquer sur **Enregistrer les réglages**. La notification « Réglages enregistrés. » confirme l'enregistrement.

> **Les horaires de la page ne pilotent pas la TV.** Même en dehors des horaires, la page de l'écran affiche toujours un appel. Mais la TV elle-même s'éteint et se rallume à des heures fixées sur le boîtier (8 h et 21 h par défaut, voir 5.12), indépendantes de ce réglage : **une TV éteinte n'affiche aucun appel**. Si la structure change ses horaires, changer aussi les minuteurs de la TV.

**Réglages de confidentialité de l'écran** (même formulaire, rubrique « Confidentialité de l'écran »). L'écran est vu de toute la salle d'attente : ces choix sont à décider par la structure.

| Réglage | Valeur par défaut | Effet |
| --- | --- | --- |
| **Format de l'appel** | civilité et nom | « Mme Martin est attendue en salle 3 ». Autres formats : initiale du prénom et nom (l'initiale devient obligatoire), ou numéro remis au patient (aucun nom saisi ni affiché) |
| **Afficher le pôle et le praticien sur l'appel** | non | ajoute « pôle · praticien » sous le numéro de salle, en plein écran |
| **Afficher l'encart « Derniers appels »** | non | laisse des noms visibles après l'appel ; les praticiens gardent leur propre liste pour rappeler |
| **Annonce vocale** | complète | complète (nomme le patient), salle seulement (« Patient attendu en salle 3 ») ou aucune (carillon seulement) |
| **Verrouillage des PC partagés** | 5 min | voir ci-dessus |

---

## 4. Comprendre l'écran de la salle d'attente

La TV fonctionne **toute seule** : elle n'a ni clavier ni souris, démarre automatiquement et se reconnecte en cas de coupure.

### 4.1 Au repos

```
┌──────────────────────────────────────────────────────────────┐
│ ▌Nom de la structure                  Jeudi 29 octobre 10:49 │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│              Diaporama (ou « Bienvenue »)                    │
│                                          ┌─────────────────┐ │
│                                          │ DERNIERS APPELS │ │
│                                          │ Mme Martin  S. 3│ │
│                                          └─────────────────┘ │
├──────────────────────────────────────────────────────────────┤
│ MÉDECINE  Salle 1 Dr Lefèvre   Salle 2 Dr Nguyen   DENTAIRE …│
├──────────────────────────────────────────────────────────────┤
│ Messages défilants…                                          │
└──────────────────────────────────────────────────────────────┘
```

- **En haut** : le nom de la structure, la date et l'heure.
- **Au centre** : le diaporama. Sans diaporama, « Bienvenue » et le nom de la structure s'affichent.
- **En bas à droite du diaporama** : l'encart **Derniers appels** (trois au maximum), visible quelques minutes après chaque appel, **seulement si l'administrateur l'a activé** (désactivé par défaut).
- **Bande du bas** : les salles et leur praticien, regroupés par pôle, puis les messages qui défilent.

### 4.2 Pendant un appel

Le nom du patient s'affiche en très grand, avec « est attendu(e) en » et la salle dans un bloc de couleur, ainsi que le pôle et le praticien. Une fine barre en bas de l'écran indique le temps d'affichage restant. Les noms longs sont réduits automatiquement pour tenir sur une ligne.

### 4.3 Situations particulières

| Ce que montre la TV | Signification | Que faire |
| --- | --- | --- |
| Écran **noir** | on est en dehors des horaires réglés | rien ; vérifier les horaires dans **Réglages** si ce n'est pas normal |
| « **Connexion au serveur perdue, reconnexion…** » | le boîtier redémarre ou le service est arrêté | attendre une minute ; si le message reste, prévenir l'administrateur |
| « **Cliquer ici pour activer le son** » | le navigateur bloque le son (arrive surtout sur un PC de test) | cliquer une fois sur l'écran avec une souris ; sur le boîtier installé, ce message ne devrait pas apparaître |
| Pas de son, mais l'affichage fonctionne | volume de la TV coupé ou trop bas | régler le volume avec la télécommande de la TV |
| La TV affiche « Aucun signal » | la TV n'est pas sur la bonne entrée ou le boîtier est éteint | choisir l'entrée HDMI du boîtier ; vérifier son alimentation |

---

## 5. Administrateur

Les commandes ci-dessous se tapent sur le Raspberry Pi, dans un terminal (directement ou à distance par SSH). Le détail technique complet est dans le [README](../README.md).

### 5.1 Équiper un nouveau poste ou un nouveau smartphone

1. Dans **Contenus**, créer un **code d'autorisation** : nom du poste, rôle, salles permises (voir 5.9).
2. Sur l'appareil, ouvrir `http://ADRESSE-DE-PATIENTO/autoriser` (en `http://`, comme le README : sur un appareil neuf, l'adresse en `https://` affiche l'avertissement du navigateur au lieu du guide). Le guide **« Une étape avant de continuer »** s'affiche d'abord si le certificat n'est pas encore installé : suivre les étapes (voir l'[annexe](#annexe--installer-le-certificat-sur-un-appareil)).
3. Saisir le code sur la page **Autoriser cet appareil**.
4. Ajouter la page d'appel aux favoris, ou placer le raccourci bureau (section **Liens d'appel** de la page Contenus).

Pour vérifier qu'on installe le bon certificat, comparer son empreinte avec celle affichée à la fin de l'installation, ou obtenue sur le Pi :

```bash
openssl x509 -in /var/lib/patiento/tls/ca.crt -noout -fingerprint -sha256
```

### 5.2 Redémarrer

| Besoin | Commande |
| --- | --- |
| Redémarrer seulement Patiento (quelques secondes) | `sudo systemctl restart patiento` |
| Redémarrer tout le boîtier (TV comprise) | `sudo reboot` |
| Vérifier que Patiento tourne | `systemctl status patiento` |
| Lire les derniers messages du service | `journalctl -u patiento -e` |

Les appels en cours sont effacés à chaque redémarrage. C'est voulu : aucun nom n'est conservé.

### 5.3 Mettre à jour Patiento

La mise à jour conserve la configuration, le diaporama, le certificat, la voix, les postes autorisés (`postes.json`) et les options de la première installation. Celles-ci (`--reseau`, `--hote`, `--garder-swap`, `--sans-pare-feu`) sont mémorisées dans `/etc/patiento/options` ; une option passée remplace la valeur mémorisée, et `--tous-reseaux`, `--sans-garder-swap`, `--avec-pare-feu` les annulent.

```bash
sudo tar czf ~/patiento-sauvegarde-$(date +%F).tar.gz -C /var/lib patiento   # sauvegarde
cd /chemin/du/dossier/patiento                                              # dossier cloné à l'installation
git pull
sudo ./installer/install.sh
sudo reboot
```

Si `git pull` refuse avec « Your local changes… would be overwritten », un fichier a été modifié sur le Pi. Regarder ce qui a changé avec `git diff`. S'il ne s'agit que d'un changement de droits (`old mode` / `new mode`), annuler avec `git checkout -- <fichier>`, puis refaire `git pull`.

La procédure complète, avec le retour à une version précédente, est dans le README, section « Mettre à jour Patiento ».

### 5.4 Sauvegarder et restaurer

Tout ce qui est propre à la structure se trouve dans `/var/lib/patiento` : configuration, diaporama, certificats, **postes autorisés** (`postes.json`) et journal des actions. Les noms des patients n'y figurent jamais.

```bash
# Sauvegarder
sudo tar czf ~/patiento-sauvegarde-$(date +%F).tar.gz -C /var/lib patiento

# Restaurer
sudo systemctl stop patiento
sudo tar xzf ~/patiento-sauvegarde-AAAA-MM-JJ.tar.gz -C /var/lib
sudo systemctl start patiento
```

L'archive contient la clé privée du certificat : la conserver dans un endroit sûr. Restaurer le dossier `tls` évite de réinstaller le certificat sur tous les postes, et restaurer `postes.json` évite de réautoriser chaque poste. Les options d'installation sont dans `/etc/patiento/options` (à sauvegarder aussi).

### 5.5 Remplacer le boîtier

1. Sauvegarder `/var/lib/patiento` sur l'ancien boîtier (5.4), si possible.
2. Installer Patiento sur le nouveau boîtier (README, « Installer sur le Raspberry Pi »), avec les mêmes options (`--avec-voix`…).
3. Restaurer la sauvegarde (5.4), puis redémarrer. **Sans `postes.json` restauré, aucun poste n'est reconnu** : chaque poste (et le premier administrateur, avec `sudo patiento-admin`) doit être réautorisé (5.9).
4. Donner au nouveau boîtier **la même adresse IP** que l'ancien (réservation DHCP) : les favoris et raccourcis des praticiens continueront de fonctionner.

Sans sauvegarde du dossier `tls`, une nouvelle autorité de certification est créée : chaque poste repassera une fois par le guide du certificat.

### 5.6 Le boîtier a changé d'adresse IP

- Les favoris et raccourcis des praticiens contiennent l'ancienne adresse : il faut leur redonner les liens (page Contenus › **Liens d'appel**).
- Le certificat est refait automatiquement lors de la vérification mensuelle. Pour le refaire tout de suite :

  ```bash
  sudo /usr/local/sbin/patiento-certificats /var/lib/patiento/tls appel --redemarrer
  ```

  Les postes n'ont rien à réinstaller : l'autorité de certification ne change pas.

Pour éviter ce cas, demander au gestionnaire du réseau une **réservation DHCP** pour le boîtier.

### 5.7 Le certificat

| Besoin | Commande ou action |
| --- | --- |
| Voir la date d'expiration du certificat du Pi | `openssl x509 -in /var/lib/patiento/tls/serveur.crt -noout -enddate` |
| Vérifier le renouvellement automatique (mensuel) | `systemctl list-timers patiento-certificats.timer` (une date doit figurer dans la colonne NEXT) |
| Forcer une vérification | `sudo systemctl start patiento-certificats.service`, puis `systemctl status patiento-certificats.service` (`status=0/SUCCESS` attendu) |
| Utiliser le certificat de l'établissement | `sudo ./installer/install.sh --certificat patiento.crt --cle patiento.key` (README, « Utiliser le certificat de l'établissement »). Si les postes utilisent un nom DNS, ajouter `--hote NOM` |

### 5.8 La voix

| Besoin | Commande ou action |
| --- | --- |
| Installer la voix naturelle (Piper) | `sudo ./installer/install.sh --avec-voix` |
| Vérifier qu'elle est utilisée | `journalctl -u patiento -e` doit afficher « Voix chargée » |
| Changer de voix | modifier `VOIX_NOM` et `VOIX_URL` en tête de `installer/install.sh`, puis `sudo ./installer/install.sh --avec-voix` |
| Régler le volume | télécommande de la TV |

Sans Piper, ou si Piper ne répond pas, la TV utilise automatiquement la voix intégrée au navigateur, plus robotique.

### 5.9 Autoriser un poste

Depuis la mise en conformité, un appareil du réseau n'a plus accès à Patiento tant qu'il n'est pas autorisé.

1. Sur le boîtier, créer un code administrateur : `sudo patiento-admin` (chaque appel en crée un **nouveau**, valable 15 minutes ; l'ancien n'est pas affiché de nouveau). S'autoriser une première fois depuis `/autoriser` sur un poste d'administration.
2. Dans Contenus, créer un code d'autorisation : nom du poste, rôle (praticien, secrétariat, administrateur), salles permises. Le code est à usage unique et valable 15 minutes.
3. Sur le poste à équiper, ouvrir `/autoriser` et saisir le code. Cinq mauvais codes bloquent l'adresse quelques minutes.
4. Pour retirer un poste (perte, départ) : le révoquer, l'accès cesse aussitôt.

### 5.10 PC partagé et ses limites

Pour un PC utilisé par plusieurs personnes : créer le poste en « partagé », puis un utilisateur par personne (nom, salles, code personnel). Le verrouillage protège Patiento seulement : il ne protège ni le reste du PC ni ce que l'écran affiche pendant une session. Préférer un poste par praticien dès que possible.

**Verrouiller aussi la session du système.** Le verrouillage de Patiento ne remplace pas celui de Windows ou du Mac : chaque utilisateur d'un poste personnel doit verrouiller sa session du système (Windows + L, ou Ctrl + Commande + Q) dès qu'il quitte son poste, et le système doit se verrouiller seul après quelques minutes d'inactivité.

### 5.11 Checklist du poste (boîtier derrière la TV)

- [ ] Mot de passe du BIOS/UEFI, démarrage uniquement sur le disque interne.
- [ ] Ports USB inaccessibles ou désactivés, boîtier fermé (local fermé à clé).
- [ ] Onduleur pour éviter une coupure brutale.
- [ ] Réseau séparé du Wi-Fi des patients (VLAN ou réseau dédié), `--reseau` à l'installation.
- [ ] Disque chiffré si possible ; adresse IP fixe.
- [ ] Écran de la salle orienté pour ne pas être lisible de l'extérieur.
- [ ] Prise programmable (minuterie) ou, à défaut, minuteurs de la TV réglés sur les horaires réels (5.12).

Des modèles pour les documents de la structure (affichette, registre, violation) sont dans `docs/conformite/` : ils ne remplacent pas l'avis d'un DPO, de l'ordre ou d'un avocat.

### 5.12 Horaires de la TV

La TV s'éteint et se rallume par deux minuteurs du boîtier (`patiento-tv-off.timer` et `patiento-tv-on.timer`), à **21 h et 8 h** par défaut, tous les jours. Ils sont **indépendants** des horaires de la page Contenus : changer l'un ne change pas l'autre. Une TV éteinte n'affiche aucun appel.

| Besoin | Commande |
| --- | --- |
| Voir les minuteurs et leur prochaine échéance | `systemctl list-timers 'patiento-tv-*'` |
| Changer l'heure d'allumage ou d'extinction | `sudo systemctl edit --full patiento-tv-on.timer` (ou `patiento-tv-off.timer`), modifier la ligne `OnCalendar=`, puis `sudo systemctl restart patiento-tv-on.timer patiento-tv-off.timer` |
| Allumer ou éteindre la TV tout de suite | `sudo patiento-tv on` ou `sudo patiento-tv off` |

Une relance de `install.sh` remet les heures par défaut : refaire alors le réglage. Une **prise programmable** sur l'alimentation de la TV est un complément simple si la commande HDMI-CEC ne fonctionne pas sur le modèle de TV.

---

## 6. Bonnes pratiques de confidentialité

Les noms des patients, associés à une structure de soins, sont des données de santé. Patiento les protège : ils restent en mémoire, ne sont écrits ni dans un fichier ni dans le journal, et s'effacent au bout de quelques minutes et à chaque redémarrage. Le système peut, dans de rares cas, copier la mémoire sur le disque (swap, vidage après un plantage) : l'installation remplace le swap disque par un swap en mémoire, mais un disque chiffré reste conseillé. Quelques réflexes complètent cette protection :

- **Saisir uniquement le nom de famille**, et l'initiale du prénom seulement en cas d'homonymes. Jamais de prénom complet, de date de naissance ou de motif de consultation.
- **Ne pas transmettre les liens** de Patiento en dehors de la structure. Ils ne fonctionnent que sur le réseau local, et seuls les appareils **autorisés** par l'administrateur peuvent ouvrir les pages. Ne pas laisser un appareil autorisé sans surveillance ; en cas de perte, le faire révoquer (5.9).
- **Verrouiller la session du système** (Windows + L) en quittant son poste, même sans PC partagé.
- **Réserver le réseau (Wi-Fi) au personnel.** Ne pas connecter Patiento à un Wi-Fi ouvert aux patients.
- **Annuler un appel erroné** plutôt que de le laisser s'afficher.
- **Prévenir l'administrateur** si un poste affiche un avertissement de sécurité alors qu'il était déjà équipé.

---

## 7. Questions fréquentes

**Le patient n'a pas entendu son nom.**
Cliquer sur **Rappeler** dans la liste de la salle (2.5).

**J'ai fait une faute dans le nom.**
**Annuler** l'appel, puis refaire l'appel correctement (2.6).

**J'ai cliqué deux fois sur Appeler.**
Aucun problème : Patiento ne crée pas de doublon. Si le patient était déjà à l'écran, l'annonce est simplement rejouée.

**Ma page affiche « La salle N n'existe pas ».**
La salle a été renumérotée ou retirée. Demander le nouveau lien au secrétariat (3.4).

**Le navigateur affiche « La connexion n'est pas privée » ou un autre avertissement de sécurité.**
Le certificat n'est pas installé sur cet appareil. Ouvrir l'adresse de Patiento en commençant par `http://`, suivie de `/certificat` (par exemple `http://192.168.1.50/certificat`), et suivre le guide (annexe).

**Le guide du certificat réapparaît alors que je l'ai suivi.**
Fermer complètement le navigateur, puis le rouvrir. Sous Firefox, importer le certificat dans Firefox lui-même (annexe).

**Le voyant reste sur « Reconnexion… ».**
Vérifier que l'appareil est bien connecté au réseau de la structure (et pas au réseau mobile ou à un Wi-Fi invité). Si tous les postes sont concernés, prévenir l'administrateur : le boîtier est peut-être éteint ou en cours de redémarrage.

**La TV est noire.**
Vérifier les minuteurs de la TV (5.12) et les horaires dans **Réglages** (3.5). Si on est dans les horaires, vérifier que la TV est allumée, sur la bonne entrée HDMI, et que le boîtier est alimenté.

**La voix est robotique.**
La voix naturelle (Piper) n'est pas installée ou ne répond pas : prévenir l'administrateur (5.8).

**Le diaporama ne ressemble pas à ma présentation.**
Exporter la présentation en PDF depuis PowerPoint, puis déposer le PDF (3.2).

**Un praticien est absent aujourd'hui.**
Demander à l'administrateur de vider son nom dans **Salles** (section réservée à l'administrateur) et d'enregistrer pour masquer sa salle de l'écran, ou y inscrire le nom de son remplaçant (3.3). Ne pas oublier de rétablir à son retour.

**Faut-il éteindre quelque chose le soir ?**
Non. La TV s'éteint et se rallume seule par les minuteurs du boîtier (21 h et 8 h par défaut, 5.12), et le boîtier reste allumé en permanence. Si la structure ferme plus tard que 21 h, changer les minuteurs.

---

## Annexe : installer le certificat sur un appareil

À faire **une seule fois par appareil**. Le plus simple est d'ouvrir `http://ADRESSE-DE-PATIENTO/autoriser` (en `http://`) sur l'appareil : le guide intégré s'affiche, avec les étapes propres à l'appareil et le bouton **Télécharger le certificat**. Le certificat peut aussi être téléchargé directement à l'adresse `http://ADRESSE-DE-PATIENTO/certificat.crt`.

Après l'installation, cliquer sur **C'est fait, continuer** dans le guide, ou rouvrir le lien de la salle. L'appareil doit ensuite être autorisé avec un code (1.2).

### Windows (Edge, Chrome)

1. Cliquer sur **Télécharger le certificat**, puis ouvrir le fichier téléchargé.
2. Cliquer sur **Installer le certificat…**, choisir **Utilisateur actuel**, puis **Suivant**.
3. Choisir **Placer tous les certificats dans le magasin suivant**, cliquer sur **Parcourir**, sélectionner **Autorités de certification racines de confiance**, puis **OK**, **Suivant** et **Terminer**.
4. Répondre **Oui** à l'avertissement de sécurité de Windows.
5. Si le navigateur affiche encore un avertissement, le fermer complètement et le rouvrir.

Aucun droit d'administrateur n'est nécessaire. À refaire pour chaque session Windows qui utilise Patiento.

### Mac (Safari, Chrome)

1. Cliquer sur **Télécharger le certificat**, puis ouvrir le fichier : **Trousseaux d'accès** s'ouvre. L'ajouter au trousseau **session**.
2. Dans Trousseaux d'accès, chercher « Patiento » et double-cliquer sur **Patiento - autorité locale**.
3. Déplier **Se fier** et régler **Lors de l'utilisation de ce certificat** sur **Toujours approuver**.
4. Fermer la fenêtre et saisir le mot de passe du Mac.

Alternative en une commande, dans le Terminal :

```bash
curl -o ~/Downloads/certificat-patiento.crt http://ADRESSE-DE-PATIENTO/certificat.crt
security add-trusted-cert -r trustRoot -k ~/Library/Keychains/login.keychain-db ~/Downloads/certificat-patiento.crt
```

### iPhone, iPad

1. Dans **Safari** (pas un autre navigateur), toucher **Télécharger le certificat**, puis **Autoriser**.
2. Ouvrir **Réglages** › **Profil téléchargé** › **Installer**, et saisir le code de l'appareil.
3. Ouvrir **Réglages** › **Général** › **Informations** › **Réglages des certificats**, et activer **Patiento - autorité locale**.
4. Revenir dans Safari et toucher **C'est fait, continuer**.

### Android

1. Toucher **Télécharger le certificat**.
2. Ouvrir **Paramètres** › **Sécurité** › **Chiffrement et identifiants** › **Installer un certificat** › **Certificat CA**, puis choisir le fichier téléchargé.
3. Revenir dans le navigateur et toucher **C'est fait, continuer**.

Le chemin dans les paramètres varie selon la marque : chercher « certificat » dans la barre de recherche des paramètres.

### Firefox (ordinateur)

Firefox peut utiliser sa propre liste de certificats :

1. Télécharger le certificat.
2. **Paramètres** › **Vie privée et sécurité** › **Certificats** › **Afficher les certificats** › onglet **Autorités** › **Importer**, puis choisir le fichier.
3. Cocher **Confirmer cette AC pour identifier des sites web**, puis **OK**.

### Retirer le certificat

Si un appareil quitte la structure : Windows, `certmgr.msc` › **Autorités de certification racines de confiance** › **Certificats** › supprimer « Patiento - autorité locale » ; Mac, Trousseaux d'accès › clic droit › **Supprimer** ; iPhone, **Réglages** › **Général** › **VPN et gestion de l'appareil** › profil › **Supprimer** ; Android, **Chiffrement et identifiants** › **Identifiants de l'utilisateur**.

---

## Aide-mémoire du praticien

*À imprimer et à garder près du poste.*

| Je veux… | Je fais… |
| --- | --- |
| **Appeler un patient** | **Mme** ou **M.** › nom de famille › **Appeler** |
| Distinguer deux homonymes | ajouter l'**initiale du prénom** |
| Appeler sans dire le nom | cocher **Appel discret**, saisir un numéro |
| Quitter un PC partagé | **Fermer ma session** |
| Vérifier avant d'envoyer | lire l'**aperçu** sous le formulaire |
| **Rappeler** un patient qui n'est pas venu | bouton **Rappeler** à côté de son nom |
| Corriger une faute dans le nom | **Annuler**, puis refaire l'appel |
| Retrouver ma page | favori du navigateur, raccourci du bureau, ou accueil › **Appeler un patient** |
| Revenir à l'accueil | logo **+** en haut à gauche |
| Le voyant est orange | attendre quelques secondes ; si cela dure, prévenir l'administrateur |
| Avertissement de sécurité | ouvrir `http://ADRESSE-DE-PATIENTO/certificat` et suivre le guide |

**Rappel** : nom de famille uniquement, jamais de prénom complet ni de motif de consultation.
