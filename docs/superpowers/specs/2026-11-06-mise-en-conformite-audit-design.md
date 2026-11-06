# Mise en conformité de Patiento avec l'audit du 4 novembre 2026

## Intention

Patiento devient un produit **vierge**, utilisable par n'importe quelle structure, et conforme à l'audit, fonctionnellement et réglementairement. L'audit concluait qu'il ne devait pas être installé dans un vrai cabinet tant qu'il n'avait ni authentification ni affichage discret par défaut.

L'audit porte sur un commit public ancien (`acbbd6f`). Chaque constat a donc été relu sur le code actuel (section « Traçabilité »). Il se trouve dans Claude Docs (document « Audit Patiento — améliorations, sécurité et conformité », accès privé d'Alan) ; l'annexe de ce document reprend ses 13 tests.

## Décisions d'Alan

- Tout ce que l'audit aborde est traité ; en cas de doute, on suit l'audit.
- Essais sur Raspberry Pi, déploiement sur tout mini PC **Linux**, installé par Alan. Pas d'autre structure prévue pour l'instant.
- Le praticien n'a rien ou presque rien à faire pour s'identifier au quotidien : rien sur un poste personnel, un code personnel sur un PC partagé.
- Les deux usages existent : un poste par praticien et un PC partagé.
- La solution doit respecter les réglementations, qu'elle reste libre ou non. La vérification juridique d'une commercialisation sera faite plus tard par Alan.
- Le produit n'est pas taillé pour une structure précise.

## Objectifs

1. Aucun accès aux noms ni aux actions sans autorisation.
2. Affichage discret par défaut : ni historique, ni pôle, ni praticien. Le format du nom reste au choix de la structure, comme le prévoit l'audit, et la voix annonce le patient comme le ferait un praticien.
3. Installation identique sur Raspberry Pi OS et Debian, poste kiosque sans droits.
4. Tests automatisés, journal d'actions sans nom de patient, documents de conformité prêts à adapter.

## Non-objectifs

- Validation juridique : l'avis du DPO ou de l'ordre et les décisions du cabinet restent hors du code. Le projet fournit les modèles.
- Installation sur Windows ou macOS (macOS reste un poste de développement).
- Image prête à installer et marquage CE : l'audit les conditionne à une diffusion ou à une commercialisation, non prévues pour l'instant. Patiento reste un logiciel libre gratuit (licence MIT), ce qui n'interdit pas une commercialisation future. Vente, boîtier ou support payant : réexaminer d'abord le Cyber Resilience Act, et l'article 28 du RGPD en cas d'accès aux données.
- Intégration au logiciel métier, supervision à distance.

## Anti-objectifs

- Une dépendance Python à l'exécution, ou un service à administrer en plus du serveur.
- Un nom de patient écrit sur disque, dans le journal ou dans un cookie.
- Un mot de passe à saisir chaque matin sur un poste personnel.
- Une mention de la structure d'origine dans le code, le README ou `DEFAULT_CONFIG`.

## Contraintes

Celles de `CLAUDE.md` restent valables : bibliothèque standard, pas de ressource externe, français partout, données fictives, `innerHTML` interdit, couleurs par variables, captures avant tout changement visuel, compatibilité des anciennes configurations.

**Deux règles de `memory.md` changent**, à mettre à jour :

- « Comptes et mots de passe hors périmètre » est remplacé par l'autorisation par poste.
- « Pas d'historique persistant » est précisé : le journal d'actions de l'audit (S7) trace le poste, l'heure et la salle, jamais le patient.

## Autorisation par poste (S1, S2, S3, S7)

L'identité est celle de l'**appareil**.

1. Un administrateur clique sur « Ajouter un poste » dans Contenus, donne un nom (« Accueil »), un rôle et des salles. Il obtient un **code** de 8 caractères, à usage unique, valable 15 minutes.
2. Sur l'appareil, on ouvre `http://IP/autoriser`. Le parcours existant de `/certificat` vérifie la confiance dans le certificat, guide son installation si besoin, puis bascule en HTTPS. Le code n'est saisi qu'une fois en HTTPS, dans un POST : il ne circule jamais en clair et ne figure jamais dans une adresse. Cinq essais au maximum par code, puis il est annulé.
3. Le serveur pose un cookie `HttpOnly`, `Secure` (si HTTPS), `SameSite=Strict`, valable deux ans. Il contient un jeton aléatoire (`secrets`), dont le serveur ne conserve que l'empreinte SHA-256.
4. Les postes sont dans `DATA/postes.json` (droits 600, écriture atomique) : identifiant, nom, rôle, salles, empreinte, date de création, dernier accès au jour près. L'administrateur peut révoquer un poste.

| Rôle | Peut faire | Reçoit dans l'état |
| --- | --- | --- |
| `praticien` | appeler, rappeler, annuler sur ses salles (une, plusieurs ou toutes) | appels de ses salles uniquement |
| `secretariat` | le même périmètre, plus messages et diaporama | appels de ses salles |
| `admin` | tout, dont salles, réglages, postes, journal | appels de toutes les salles |
| `ecran` | lecture | ce que la TV affiche, rien de plus |

- **Poste personnel** : il a un titulaire nommé, et aucune action n'est demandée au quotidien. Le verrouillage de la session du système est exigé dans le manuel.
- **PC partagé** (validé par Alan, pour suivre la CNIL : identifiant par utilisateur, verrouillage automatique) : l'administrateur marque le poste comme partagé et crée des utilisateurs (nom, salles, code personnel de 4 à 6 chiffres, conservé sous forme d'empreinte `hashlib.pbkdf2_hmac`, dans `DATA/postes.json`).
    - L'utilisateur saisit son code pour ouvrir une session. Il voit et appelle uniquement sur les salles communes au poste et à son compte.
    - La session vit en mémoire, avec un cookie de session distinct, et se verrouille après 5 minutes d'inactivité (réglable de 1 à 30). Le serveur cesse alors d'envoyer les appels, y compris sur le flux en cours, et l'écran masque les noms.
    - Cinq codes faux bloquent le poste 5 minutes. Un code oublié est réinitialisé par un administrateur.
    - Le journal indique le poste et l'utilisateur (jamais le patient).
- **Écran** : le rôle `ecran` est accordé aux connexions de la machine elle-même (`127.0.0.1`, `::1`) dont l'en-tête `Host` est local, ce qui bloque le DNS rebinding.
- **Premier administrateur et secours** : la commande `patiento-admin` crée un code administrateur à usage unique. `install.sh` la lance et affiche le code si aucun administrateur n'existe.
- **Sans autorisation** : les pages renvoient vers `/autoriser` ; l'API répond 401, et 403 en cas de droits insuffisants. Restent publics `/autoriser`, `/certificat`, `/certificat.crt` et `/static/`.

**CSRF et `Host`** : `Content-Type: application/json` exigé, `Origin` comparé à `Host`, jeton anti-CSRF dérivé du cookie (HMAC) dans un en-tête, y compris pour le dépôt de fichier. `Host` est accepté s'il vaut l'adresse locale de la connexion, `localhost` pour une connexion locale, ou un nom de `APPEL_HOTES`. Le raccourci `.url` utilise donc un `Host` validé (S11).

**Écart assumé avec l'audit** : pas de proxy Caddy ni d'écoute limitée à `127.0.0.1`. L'audit les propose pour apporter TLS et authentification, désormais assurés par le serveur. Le VLAN dédié reste une recommandation du manuel.

## Confidentialité de l'affichage

Nouveaux réglages, dans Contenus. Les valeurs par défaut suivent l'action 3 de l'audit (article 25) : pas d'historique, ni pôle ni praticien, format au choix. Le format par défaut reste donc l'actuel ; le cabinet tranche, et la page Contenus l'indique clairement à l'administrateur.

| Réglage | Valeurs | Défaut |
| --- | --- | --- |
| `format_appel` | `civilite_nom` (« Mme Martin »), `initiale_nom` (« J. Martin », sans civilité), `numero` (« N° 12 ») | `civilite_nom` |
| `afficher_pole_praticien` (appel plein écran) | oui, non | non |
| `afficher_recents` (encart de la TV) | oui, non | non |
| `annonce_vocale` | `complete`, `salle`, `aucune` | `complete` (décision d'Alan) |

- **Sur la page praticien**, la liste reste disponible pendant `duree_historique` pour rappeler ou annuler.
- **Appel discret (article 21)** : une case sur la page d'appel affiche et annonce pour ce patient un numéro saisi par le praticien, quel que soit le format général. Ce numéro reste en mémoire.
- **Format `numero`** : le praticien saisit le numéro à la place du nom ; civilité et nom ne sont plus demandés.
- **Format `initiale_nom`** : l'initiale du prénom devient obligatoire et la civilité n'est plus demandée. La phrase n'a plus d'accord : « J. Martin, salle 3 ».
- **Voix** : elle cite le patient comme le ferait un praticien (« Madame Martin est attendue en salle 3 ») et n'en dit jamais plus que l'écran. `complete` lit ce qui est affiché (« Madame Martin », « J. Martin », « numéro 12 ») ; `salle` annonce seulement « Patient attendu en salle 3 ». L'audit ne l'interdit pas et demande de pouvoir la couper ; c'est aussi ce qui permet à un patient malvoyant de se savoir appelé.
- **Prononciation** : champ facultatif pour la voix, en mémoire seulement, utilisé par l'annonce `complete` quand le nom est affiché.
- **Compatibilité** : une configuration existante reçoit les nouveaux défauts discrets. La structure les assouplit si elle le décide.
- L'encart des salles et des praticiens en bas de l'écran reste : il n'est pas relié à un patient.

## Corrections du serveur

- **Noms (bug)** : `^[^\W\d_](?:[^\W\d_]|[ '’.\-]){0,39}$`, comme l'audit le propose. L'initiale accepte toute lettre Unicode. Le découpage `normaliser_nom` est conservé et testé sur ces noms.
- **Doublons** : un même appel renvoyé moins de 10 s après son passage dans les récents n'est pas recréé.
- **Durées** : `time.monotonic()` pour les délais internes ; l'heure murale reste envoyée aux pages pour l'affichage.
- **Déni de service (S6)** : délai de 30 s sur les lectures de socket, sans couper le flux SSE, 50 connexions simultanées au maximum, file limitée à 20 appels, limitation de débit par poste sur les écritures.
- **Réglages (S10)** : tout est validé sur une copie, puis appliqué d'un coup ; aucun effet après une erreur 400.
- **En-têtes (S8)** : CSP stricte, `frame-ancestors 'none'`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` sur l'API et le flux, en-tête `Server` neutre. Scripts et styles en ligne passent dans des fichiers de `static/` ; attributs `style=` retirés. La page `/certificat` obtient l'exception `connect-src` nécessaire à son test HTTPS.
- **Droits** : `umask 027`, `config.json` en 640 (test 12 de l'audit).
- **Journal (S7)** : `logging` et rotation dans `DATA/journal.log`, 6 mois environ. Une ligne : date, poste, action, salle. Tests : le nom de patient ne s'y trouve jamais. Consultable par un administrateur dans Contenus.
- **`print` et `except Exception`** remplacés par `logging` et des exceptions précises. `log_message` reste vide.
- **Découpage (recommandation de l'audit)** : `server.py` reste le point d'entrée, avec un paquet `patiento/` (`etat`, `http`, `postes`, `conversion`, `journal`). Aucune étape de build. `install.sh` copie le paquet. `convertir_diaporama` n'appelle plus de méthode privée de `Store`.

## Dépôt de fichiers (S4)

Le dépôt est réservé à `secretariat` et `admin`. **Seuls les PDF, PNG et JPG sont acceptés** (décision d'Alan) : PowerPoint et ODP disparaissent, et LibreOffice et ses polices sont retirés de l'installation et de la documentation. La page Contenus indique d'exporter d'abord la présentation en PDF. Le contenu du fichier est contrôlé (signature PDF, PNG ou JPEG), pas seulement son extension.

`pdftoppm` s'exécute sous `bubblewrap` (sans réseau, seul le dossier de travail est accessible en écriture), avec `resource.setrlimit` pour la mémoire et le CPU, 100 pages au maximum et 1 Go de disque pour le dossier de travail. Sans `bwrap` (poste de développement), la conversion tourne avec un avertissement dans la console ; sur une installation, son absence fait échouer le dépôt avec un message clair.

## Installation et poste kiosque (S5, S9, S12, S13)

**Systèmes** : Raspberry Pi OS et Debian (référence). Ubuntu est accepté si Chromium n'y est pas un snap ; sinon, le script s'arrête en expliquant quoi faire (audit : le snap pose problème).

**Kiosque** : compte `patiento-ecran`, sans `sudo` ni mot de passe, et service `patiento-kiosque` : compositeur `cage` + Chromium, sans bureau ni ouverture de session classique. `Restart=always` relance Chromium en cas de plantage. Clavier : aucun raccourci ne donne accès à un shell. Son : à valider sur le matériel.

**Page écran** : rechargement chaque nuit, et rechargement automatique si le serveur a redémarré sur une nouvelle version (`version_application` dans l'état).

**TV hors horaires** : `patiento-tv` tente d'éteindre réellement l'écran (HDMI-CEC si disponible, sinon extinction de la sortie sous `cage`). Si rien ne fonctionne, la page noire reste en place et le script le signale ; la programmation de la TV ou une prise programmable sont documentées.

**Durcissement** :

- `MemoryMax`, `SystemCallFilter`, `RestrictAddressFamilies`, `LimitCORE=0` sur le service (à régler avec Piper et `bwrap` sur le matériel).
- `unattended-upgrades`.
- Pare-feu `nftables` n'ouvrant que HTTP et HTTPS (et SSH s'il est actif), réglable par sous-réseau.
- Swap désactivé ou `zram`, sauf choix contraire de l'installateur.

**Chaîne d'installation** : version fixée et empreintes pour `piper-tts` (`pip --require-hashes`), SHA-256 vérifié pour le modèle de voix.

**Validation** : le kiosque actuel du Raspberry Pi peut être remplacé et le Pi réinstallé librement (accord d'Alan). Le Pi valide le matériel réel (HDMI, son, kiosque, `patiento-tv`). Une VM Debian valide l'installation, les services, le pare-feu et le durcissement, sans HDMI ni son. Docker sert au mieux aux tests du serveur : sans systemd ni affichage, il ne valide pas l'installeur. Aucun mini PC n'est disponible : le son et l'extinction de l'écran y restent à vérifier lors du premier déploiement réel, ce que le README doit dire.

**Checklist manuelle** dans le manuel : mot de passe BIOS, démarrage USB coupé, boîtier fermé et ports USB protégés, onduleur, VLAN.

## Produit vierge

- `DEFAULT_CONFIG` (validé par Alan) : nom « Maison de santé » conservé (neutre), **trois salles sans pôle**, à la place de la répartition actuelle en 12 salles et 4 pôles, et du commentaire sur les généralistes, propres à la structure d'origine.
- `structures/` reste dans le dépôt privé et ne part jamais en public.
- `data/config.example.json` reste fictif.

## Qualité du projet

- Tests avec `unittest` (bibliothèque standard, à la place du pytest suggéré par l'audit) : validation, états d'un appel, réglages, autorisations, CSRF, journal sans nom, et les 13 tests de l'annexe de l'audit rejoués.
- GitHub Actions : tests, `ruff`, `bandit`, `pip-audit`. Ces outils ne servent pas à l'exécution, donc la règle « pas de dépendance » reste respectée.
- `SECURITY.md` (signalement et traitement des vulnérabilités, avec les délais du Cyber Resilience Act : alerte sous 24 h, notification sous 72 h), `CHANGELOG.md`, versions étiquetées. La signature des étiquettes utilise la clé d'Alan. Ces éléments préparent un passage en commercialisation sans le réaliser : documentation technique et marquage CE restent à faire dans ce cas.
- Licences de Piper et de la voix relues et notées dans le README, ou signalées comme à vérifier.

## Documents

- **README** : corriger « accessible depuis le réseau local » et « jamais écrits sur le disque » (S13). Documenter l'autorisation, les réglages, Linux, la nouvelle API.
- **`docs/manuel-utilisateur.md`** (en cours, non commité) : autorisation des postes, PC partagé, appel discret, checklist du poste. Les modifications d'Alan sont conservées.
- **`docs/conformite/`**, modèles neutres : affichette d'information, fiche de registre, procédure en cas de violation, rappel sur l'analyse d'impact et les rôles, liste des questions à trancher par le cabinet.
- Captures de `docs/` refaites si l'interface change. `memory.md` et `CLAUDE.md` mis à jour.

## Ordre de réalisation

1. Serveur : autorisations, CSRF, robustesse, journal, tests.
2. Pages : réglages, appel discret, gestion des postes, CSP. **Captures à montrer à Alan avant d'appliquer.**
3. Installeur générique et kiosque, validés par SSH sur le Pi.
4. Documents et modèles de conformité.
5. Qualité du projet, puis passage en revue de tout l'audit.

Rien n'est publié sur `patiento-app` ni poussé sans demande d'Alan. Les commits suivent aussi sa demande.

## Traçabilité

| Audit | État actuel | Traitement |
| --- | --- | --- |
| S1 authentification | absente | postes et rôles |
| S2 clair, état complet | HTTPS présent, état non filtré | état filtré par rôle ; VLAN documenté |
| S3 CSRF | absent | JSON, `Origin`, `Host`, jeton, `SameSite` |
| S4 dépôt de fichier | ouvert, sans isolation | rôle, PDF et images seulement, `bubblewrap`, limites |
| S5 kiosque | compte de l'installation | compte dédié, `cage`, checklist |
| S6 déni de service | Content-Length négatif corrigé ; pas de délai ni de limite | délais, limites, file bornée |
| S7 contenu sans trace | absent | postes, utilisateurs sur PC partagé, journal sans nom |
| CNIL : identifiant par utilisateur, verrouillage | absents | titulaire ou code personnel ; verrouillage après inactivité sur PC partagé, verrouillage système sur poste personnel |
| S8 en-têtes | `nosniff` seul | CSP et en-têtes |
| S9 chaîne d'installation | non verrouillée | versions et empreintes |
| S10 réglages | type corrigé, application partielle restante | validation sur copie |
| S11 raccourci | encodage corrigé, `Host` non validé | `Host` validé |
| S12 système | partiel | `unattended-upgrades`, pare-feu, systemd |
| S13 swap | non traité | swap, `LimitCORE`, README nuancé |
| Noms Unicode | refusés | expression corrigée, tests |
| Doublon | corrigé pour l'appel affiché | fenêtre de 10 s sur les récents |
| Horloge murale | présente | `monotonic` |
| TV, Chromium, onduleur | absents | `patiento-tv`, `Restart`, rechargement, manuel |
| Mini PC | ignoré | installeur générique |
| Tests, CI, découpage, `SECURITY.md`, version | absents | section Qualité, paquet `patiento/` |
| RGPD art. 25, 21, 12-14, 30, 33-35 | partiel | réglages, appel discret, `docs/conformite/` |
| Secret, HDS, CNIL | à valider | questions à trancher, hors code |
| CRA, Digital Omnibus, dispositif médical | sans effet tant que gratuit | noté, à revoir si le statut change |
| Licences | non relues | relecture, README |

## Laissé au réalisateur

Noms internes, découpage fin des modules, format exact de la fenêtre de rechargement, mise en page, réglages systemd exacts une fois testés sur le Pi.

## Annexe : les 13 tests de l'audit, à rejouer

| N° | Test | Résultat attendu après correction |
| --- | --- | --- |
| 1 | En-têtes de la page écran | CSP et en-têtes de sécurité présents, `Server` neutre |
| 2 | `POST /api/appel` en `text/plain`, sans autorisation | refusé |
| 3 | `GET /api/etat` sans autorisation | refusé, aucun nom |
| 4 | `OPTIONS /api/appel` | aucune autorisation inter-origines accordée |
| 5 | 40 appels successifs | file limitée à 20, les suivants sont refusés avec un message |
| 6 | Message de 200 caractères sans autorisation | refusé ; accepté avec le rôle `secretariat` |
| 7 | `Content-Length: -1` sur `/api/rappel` | réponse 400 immédiate |
| 8 | Réglages avec horaires invalides | 400, `duree_appel` inchangée |
| 9 | `horaires` envoyé comme texte | 400 |
| 10 | `Host: evil.example` sur `/raccourci/1.url` | refusé |
| 11 | `/static/../server.py`, `/static/..%2fserver.py`, `/diapos/../config.json` | 404 |
| 12 | Droits de `config.json` créé par le serveur | 640 |
| 13 | Noms Łukasz, Şahin, Dvořák, Nguyễn, Đặng, Zażółć, « St. Jean », محمد, Иванов | acceptés |
