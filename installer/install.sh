#!/usr/bin/env bash
# Installation de Patiento sur Debian 12 ou 13, Ubuntu (Chromium hors snap) ou Raspberry Pi OS.
#
#   sudo ./installer/install.sh [options]
#     --avec-voix              voix française de qualité (Piper, hors ligne, versions verrouillées)
#     --certificat X --cle Y   certificat HTTPS fourni par l'établissement
#                              (sinon : autorité locale générée automatiquement)
#     --reseau CIDR            n'accepter les ports 80 et 443 que depuis ce réseau (ex. 192.168.1.0/24)
#     --tous-reseaux           ouvrir les ports 80 et 443 à tous les réseaux (annule --reseau)
#     --hote NOM               nom DNS d'un certificat d'établissement, accepté en plus de l'adresse
#                              (répétable ; sinon les envois de formulaires sont refusés sous ce nom)
#     --garder-swap            ne pas désactiver le swap disque (sinon : zram)
#     --sans-garder-swap       désactiver le swap disque (annule --garder-swap)
#     --sans-pare-feu          ne pas installer le pare-feu (machine partagée avec d'autres services)
#     --avec-pare-feu          installer le pare-feu (annule --sans-pare-feu)
#
# Relancer le script met à jour l'application sans toucher aux données (configuration,
# diaporama, certificats, postes autorisés) ni à la voix Piper déjà installée.
# Les options --reseau, --hote, --garder-swap et --sans-pare-feu sont mémorisées dans
# /etc/patiento/options et reprises au passage suivant ; une option passée remplace la valeur mémorisée.
set -euo pipefail

ETAPE="démarrage"
trap 'echo "Échec de l'"'"'installation à l'"'"'étape « $ETAPE » (ligne $LINENO). Corrigez la cause puis relancez : le script peut être relancé sans risque." >&2' ERR
etape() { ETAPE="$1"; echo "==> $1"; }
arret() { echo "$1" >&2; trap - ERR; exit 1; }

APP_SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP_DIR=/opt/patiento
DATA_DIR=/var/lib/patiento
SVC_USER=appel
ECRAN_USER=patiento-ecran
PORT="${APPEL_PORT:-80}"
AVEC_VOIX=0
GARDER_SWAP=""    # vide = non précisé : on reprend la valeur mémorisée
SANS_PAREFEU=""
CERTIFICAT=""
CLE=""
RESEAU=""
HOTE=""
OPTIONS_FICHIER=/etc/patiento/options
while [[ $# -gt 0 ]]; do
  case "$1" in
    --avec-voix) AVEC_VOIX=1 ;;
    --garder-swap) GARDER_SWAP=1 ;;
    --sans-garder-swap) GARDER_SWAP=0 ;;
    --sans-pare-feu) SANS_PAREFEU=1 ;;
    --avec-pare-feu) SANS_PAREFEU=0 ;;
    --tous-reseaux) RESEAU="tous" ;;
    --hote) [[ -n "${2:-}" ]] || arret "--hote attend un nom."; HOTE="${HOTE:+$HOTE,}$2"; shift ;;
    --certificat) CERTIFICAT="${2:-}"; shift ;;
    --cle) CLE="${2:-}"; shift ;;
    --reseau) RESEAU="${2:-}"; shift ;;
    *) arret "Option inconnue : $1" ;;
  esac
  shift
done
[[ $EUID -eq 0 ]] || arret "À lancer avec sudo."

# Options mémorisées : fichier cle=valeur lu ligne à ligne et validé, jamais exécuté (pas de « source »).
if [[ -f "$OPTIONS_FICHIER" ]]; then
  while IFS='=' read -r cle valeur; do
    case "$cle" in
      reseau) [[ -z "$RESEAU" && "$valeur" =~ ^[0-9a-fA-F.:/]+$ ]] && RESEAU="$valeur" ;;
      hote) [[ -z "$HOTE" && "$valeur" =~ ^[A-Za-z0-9.,-]+$ ]] && HOTE="$valeur" ;;
      garder_swap) [[ -z "$GARDER_SWAP" && "$valeur" =~ ^[01]$ ]] && GARDER_SWAP="$valeur" ;;
      sans_pare_feu) [[ -z "$SANS_PAREFEU" && "$valeur" =~ ^[01]$ ]] && SANS_PAREFEU="$valeur" ;;
    esac
  done < "$OPTIONS_FICHIER" || true
fi
[[ "$RESEAU" == "tous" ]] && RESEAU=""
GARDER_SWAP="${GARDER_SWAP:-0}"
SANS_PAREFEU="${SANS_PAREFEU:-0}"
[[ "$HOTE" =~ ^[A-Za-z0-9.,-]*$ ]] || arret "--hote attend un nom DNS (lettres, chiffres, points, tirets)."

if [[ -n "$CERTIFICAT$CLE" ]]; then
  [[ -s "$CERTIFICAT" && -s "$CLE" ]] || arret "--certificat et --cle doivent désigner deux fichiers existants."
  if [[ "$(openssl x509 -in "$CERTIFICAT" -noout -pubkey 2>/dev/null)" != "$(openssl pkey -in "$CLE" -pubout 2>/dev/null)" ]]; then
    arret "Le certificat et la clé ne correspondent pas (ou un des fichiers est illisible)."
  fi
fi
if [[ -n "$RESEAU" ]]; then
  # Python n'est pas encore installé ici ; nft -c valide ensuite l'adresse elle-même.
  [[ "$RESEAU" =~ ^[0-9a-fA-F:.]+/[0-9]{1,3}$ ]] \
    || arret "--reseau attend un réseau au format CIDR (ex. 192.168.1.0/24)."
fi
install -d -m 755 /etc/patiento
printf 'reseau=%s\nhote=%s\ngarder_swap=%s\nsans_pare_feu=%s\n' "$RESEAU" "$HOTE" "$GARDER_SWAP" "$SANS_PAREFEU" > "$OPTIONS_FICHIER"
chmod 644 "$OPTIONS_FICHIER"

# Voix Piper : modèle sur une révision fixe, empreintes contrôlées avant usage.
VOIX_NOM=fr_FR-siwis-medium
VOIX_REV=e7229f7d33a10e145e109b886d661984201ac3c4
VOIX_URL="https://huggingface.co/rhasspy/piper-voices/resolve/$VOIX_REV/fr/fr_FR/siwis/medium"
VOIX_SHA_ONNX=641d1ab097da2b81128c076810edb052b385decc8be3381814802a64a73baf99
VOIX_SHA_JSON=39479916c2db192b5ac9764daddd0c744d83e023ad890c6976c0633ae4df8959

etape "Détection du système"
[[ -r /etc/os-release ]] || arret "Système non reconnu (/etc/os-release absent). Systèmes pris en charge : Raspberry Pi OS, Debian, Ubuntu."
. /etc/os-release
case "${ID:-}" in
  debian|raspbian|ubuntu) ;;
  *) arret "Système non pris en charge : ${PRETTY_NAME:-inconnu}. Systèmes pris en charge : Raspberry Pi OS, Debian, Ubuntu." ;;
esac
echo "Système : ${PRETTY_NAME:-$ID}"
# Chromium en snap : confinement incompatible avec un compte de service sans session (explication ci-dessous).
if snap list chromium >/dev/null 2>&1; then CHROMIUM_SNAP=1; else CHROMIUM_SNAP=0; fi
if [[ "$ID" == ubuntu && $CHROMIUM_SNAP -eq 0 ]] && ! dpkg -s chromium >/dev/null 2>&1; then CHROMIUM_SNAP=1; fi
if [[ $CHROMIUM_SNAP -eq 1 ]]; then
  arret "Chromium n'est fourni qu'en snap sur ce système. Le snap ne fonctionne pas pour le compte de l'écran
(session sans bureau, confinement AppArmor). Installer un Chromium en paquet .deb (dépôt Debian ou PPA)
ou utiliser Debian ou Raspberry Pi OS, puis relancer."
fi
ARCH="$(dpkg --print-architecture)"

etape "Paquets système"
apt-get update
apt-get install -y python3 python3-venv curl openssl poppler-utils bubblewrap cage nftables kbd \
  unattended-upgrades v4l-utils
command -v chromium >/dev/null || apt-get install -y chromium || apt-get install -y chromium-browser
CHROMIUM="$(command -v chromium || command -v chromium-browser || true)"
[[ -n "$CHROMIUM" ]] || arret "Chromium est introuvable après installation."
if [[ "$(readlink -f "$CHROMIUM")" == /snap/* ]] || grep -q '/snap/' < <(head -c 4096 "$CHROMIUM"); then
  arret "Le Chromium installé est un snap (voir plus haut) : installer un paquet .deb puis relancer."
fi
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || arret "Python 3.9 ou plus récent est requis."

etape "Application"
id -u "$SVC_USER" >/dev/null 2>&1 || \
  useradd --system --home-dir "$DATA_DIR" --shell /usr/sbin/nologin "$SVC_USER"
install -d -o "$SVC_USER" -g "$SVC_USER" -m 750 "$DATA_DIR"
install -d "$APP_DIR"
rm -rf "$APP_DIR/static" "$APP_DIR/patiento"
cp -r "$APP_SRC/server.py" "$APP_SRC/patiento" "$APP_SRC/static" "$APP_DIR/"
find "$APP_DIR" -name __pycache__ -prune -exec rm -rf {} +

PYTHON=/usr/bin/python3
ENV_VOIX=""
ENV_HOTES=""
[[ -n "$HOTE" ]] && ENV_HOTES="Environment=APPEL_HOTES=$HOTE"
if [[ $AVEC_VOIX -eq 1 ]]; then
  etape "Voix française (Piper)"
  case "$ARCH" in amd64|arm64) ;; *) arret "Voix Piper : architecture $ARCH non prise en charge (amd64 et arm64)." ;; esac
  [[ -d "$APP_DIR/venv" ]] || python3 -m venv "$APP_DIR/venv"
  "$APP_DIR/venv/bin/pip" install --require-hashes -r "$APP_SRC/installer/piper-$ARCH.txt"
  install -d "$APP_DIR/voix"
  for f in "$VOIX_NOM.onnx:$VOIX_SHA_ONNX" "$VOIX_NOM.onnx.json:$VOIX_SHA_JSON"; do
    nom="${f%%:*}"; sha="${f##*:}"
    if [[ ! -s "$APP_DIR/voix/$nom" ]]; then
      curl -fL -o "$APP_DIR/voix/$nom.part" "$VOIX_URL/$nom"
      echo "$sha  $APP_DIR/voix/$nom.part" | sha256sum -c - \
        || { rm -f "$APP_DIR/voix/$nom.part"; arret "Empreinte du modèle de voix $nom incorrecte : fichier refusé."; }
      mv "$APP_DIR/voix/$nom.part" "$APP_DIR/voix/$nom"
    fi
  done
fi
# Voix installée (maintenant ou lors d'une installation précédente) : on la garde, même sans --avec-voix.
if [[ -x "$APP_DIR/venv/bin/python" && -s "$APP_DIR/voix/$VOIX_NOM.onnx" ]]; then
  PYTHON="$APP_DIR/venv/bin/python"
  ENV_VOIX="Environment=APPEL_TTS_MODEL=$APP_DIR/voix/$VOIX_NOM.onnx"
  echo "Voix Piper : $VOIX_NOM"
fi

etape "Certificats HTTPS"
install -m 755 "$APP_SRC/installer/certificats.sh" /usr/local/sbin/patiento-certificats
if [[ -n "$CERTIFICAT" ]]; then
  # Certificat de l'établissement : il remplace l'autorité locale, plus rien à installer sur les postes.
  install -d -m 755 "$DATA_DIR/tls"
  rm -f "$DATA_DIR/tls/ca.crt" "$DATA_DIR/tls/ca.key" "$DATA_DIR/tls/serveur.san"
  install -m 644 "$CERTIFICAT" "$DATA_DIR/tls/serveur.crt"
  install -m 600 -o "$SVC_USER" "$CLE" "$DATA_DIR/tls/serveur.key"
  touch "$DATA_DIR/tls/fourni"
  openssl x509 -in "$DATA_DIR/tls/serveur.crt" -noout -subject -enddate
fi
/usr/local/sbin/patiento-certificats "$DATA_DIR/tls" "$SVC_USER"
cat > /etc/systemd/system/patiento-certificats.service <<UNIT
[Unit]
Description=Renouvellement du certificat HTTPS de Patiento

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/patiento-certificats $DATA_DIR/tls $SVC_USER --redemarrer
UNIT
cat > /etc/systemd/system/patiento-certificats.timer <<UNIT
[Unit]
Description=Vérification mensuelle du certificat HTTPS de Patiento

[Timer]
OnCalendar=monthly
Persistent=true

[Install]
WantedBy=timers.target
UNIT

etape "Service"
# Écarts au durcissement de base, nécessaires à bubblewrap (conversion isolée) :
#  - @mount (qui contient pivot_root, unshare et setns ; capset est déjà dans @system-service) : création du bac à sable ;
#  - AF_NETLINK : bwrap --unshare-net configure l'interface locale du nouvel espace réseau.
# Pas de RestrictNamespaces ni de PrivateUsers : ils empêcheraient bwrap de créer ses espaces de noms.
cat > /etc/systemd/system/patiento.service <<UNIT
[Unit]
Description=Patiento (appel des patients en salle d'attente)
After=network-online.target
Wants=network-online.target

[Service]
User=$SVC_USER
Environment=APPEL_PORT=$PORT
Environment=APPEL_DATA=$DATA_DIR
Environment=APPEL_ISOLATION=obligatoire
$ENV_HOTES
Environment=HOME=$DATA_DIR
$ENV_VOIX
ExecStart=$PYTHON $APP_DIR/server.py
Restart=always
RestartSec=3
AmbientCapabilities=CAP_NET_BIND_SERVICE
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=$DATA_DIR
MemoryMax=2G
SystemCallArchitectures=native
SystemCallFilter=@system-service @mount
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX AF_NETLINK
LimitCORE=0
UMask=0027

[Install]
WantedBy=multi-user.target
UNIT
cat > /usr/local/sbin/patiento-admin <<SCRIPT
#!/bin/sh
# Affiche un code administrateur à usage unique (15 min), créé sous l'utilisateur du service.
exec runuser -u $SVC_USER -- env APPEL_DATA=$DATA_DIR $PYTHON $APP_DIR/server.py --code-admin
SCRIPT
chmod 755 /usr/local/sbin/patiento-admin
systemctl daemon-reload
systemctl enable patiento
systemctl enable --now patiento-certificats.timer
systemctl restart patiento

etape "Écran en mode kiosque"
id -u "$ECRAN_USER" >/dev/null 2>&1 || \
  useradd --system --create-home --home-dir "/var/lib/$ECRAN_USER" --shell /usr/sbin/nologin "$ECRAN_USER"
for g in audio video render; do  # groupe absent sur certains systèmes : ignoré
  getent group "$g" >/dev/null && usermod -aG "$g" "$ECRAN_USER" || true
done
# Anciennes installations : démarrage par le bureau remplacé par ce service.
rm -f /usr/local/bin/appel-kiosque /home/*/.config/autostart/appel-kiosque.desktop /root/.config/autostart/appel-kiosque.desktop
[[ -n "${SUDO_USER:-}" ]] && rm -f "$(getent passwd "$SUDO_USER" | cut -d: -f6)/.config/autostart/appel-kiosque.desktop"
cat > /etc/systemd/system/patiento-kiosque.service <<UNIT
[Unit]
Description=Patiento : écran de la salle d'attente (Chromium sous cage)
After=systemd-user-sessions.service patiento.service plymouth-quit-wait.service
Wants=patiento.service
Conflicts=getty@tty7.service
After=getty@tty7.service

[Service]
User=$ECRAN_USER
PAMName=login
TTYPath=/dev/tty7
TTYReset=yes
TTYVHangup=yes
TTYVTDisallocate=yes
StandardInput=tty-fail
StandardOutput=journal
StandardError=journal
Environment=WLR_LIBINPUT_NO_DEVICES=1
LimitCORE=0
# « + » : hors session PAM. La session de cage n'est active que si son terminal est au premier plan.
ExecStartPre=+/bin/sh -c 'until curl -fs -o /dev/null http://localhost:$PORT/ecran; do sleep 2; done'
ExecStartPre=+/usr/bin/chvt 7
ExecStart=/usr/bin/cage -s -- $CHROMIUM --kiosk --ozone-platform=wayland --noerrdialogs --disable-infobars \\
  --no-first-run --disable-session-crashed-bubble --lang=fr --accept-lang=fr --disable-features=Translate --password-store=basic \\
  --autoplay-policy=no-user-gesture-required --check-for-update-interval=31536000 \\
  --user-data-dir=/var/lib/$ECRAN_USER/profil http://localhost:$PORT/ecran
Restart=always
RestartSec=5

[Install]
WantedBy=graphical.target multi-user.target
UNIT
systemctl set-default multi-user.target
systemctl daemon-reload
systemctl enable patiento-kiosque

# Politique Chromium, valable pour toute la machine : la traduction enverrait à Google le contenu de l'écran, noms compris.
install -d -m 755 /etc/chromium/policies/managed
cat > /etc/chromium/policies/managed/patiento.json <<'POLITIQUE'
{"TranslateEnabled": false, "MetricsReportingEnabled": false}
POLITIQUE

etape "Allumage et extinction de la TV"
install -m 755 "$APP_SRC/installer/patiento-tv" /usr/local/sbin/patiento-tv
cat > /etc/systemd/system/patiento-tv@.service <<UNIT
[Unit]
Description=Patiento : TV (%i)

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/patiento-tv %i
UNIT
# Horaires par défaut de l'écran (8 h - 21 h, tous les jours) : à adapter avec « systemctl edit --full patiento-tv-on.timer ».
for p in "on:08:00" "off:21:00"; do
  sens="${p%%:*}"; heure="${p#*:}"
  cat > "/etc/systemd/system/patiento-tv-$sens.timer" <<UNIT
[Unit]
Description=Patiento : TV, $sens à $heure

[Timer]
OnCalendar=*-*-* $heure:00
Unit=patiento-tv@$sens.service

[Install]
WantedBy=timers.target
UNIT
done
systemctl daemon-reload
systemctl enable --now patiento-tv-on.timer patiento-tv-off.timer

etape "Mises à jour de sécurité automatiques"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
CONF

etape "Swap"
if [[ $GARDER_SWAP -eq 0 ]]; then
  # Le swap disque pourrait écrire de la mémoire (donc des noms de patients) sur la carte ou le disque.
  apt-get install -y zram-tools
  swapoff -a || true
  sed -i -E 's/^([^#].*[[:space:]]swap[[:space:]].*)$/#\1/' /etc/fstab
  if [[ -f /etc/dphys-swapfile ]]; then
    systemctl disable --now dphys-swapfile 2>/dev/null || true
    sed -i 's/^CONF_SWAPSIZE=.*/CONF_SWAPSIZE=0/' /etc/dphys-swapfile
  fi
  systemctl enable --now zramswap 2>/dev/null || systemctl enable --now zramswap.service || true
else
  echo "Swap disque conservé (--garder-swap)."
fi

etape "Pare-feu"
if [[ $SANS_PAREFEU -eq 1 ]]; then
  # Une installation précédente a pu poser le pare-feu : l'option doit aussi l'enlever.
  systemctl disable --now patiento-parefeu 2>/dev/null || true
  rm -f /etc/systemd/system/patiento-parefeu.service /etc/patiento/pare-feu.nft
  systemctl daemon-reload
  echo "Pare-feu non installé (--sans-pare-feu) : à gérer par ailleurs sur cette machine."
else
# Table « inet patiento » seule : /etc/nftables.conf et les autres règles ne sont pas touchés.
SSH_PORT=""
# Sur Ubuntu, SSH peut être activé par socket : ssh.service reste alors inactif tant que personne ne se connecte.
if systemctl is-active --quiet ssh ssh.socket sshd sshd.socket 2>/dev/null; then
  install -d -m 755 /run/sshd  # sshd -T échoue sans ce dossier quand le service n'a jamais démarré
  SSH_PORT="$(sshd -T 2>/dev/null | awk '$1 == "port" {print $2}' | sort -u | tr '\n' ',' | sed 's/,$//' || true)"
  [[ -n "$SSH_PORT" ]] || arret "SSH est actif mais son port est introuvable (sshd -T) : le pare-feu n'est pas installé, pour ne pas couper l'accès."
fi
FILTRE_RESEAU=""
if [[ -n "$RESEAU" ]]; then
  if [[ "$RESEAU" == *:* ]]; then FILTRE_RESEAU="ip6 saddr $RESEAU"; else FILTRE_RESEAU="ip saddr $RESEAU"; fi
fi
install -d -m 755 /etc/patiento
{
  echo "# Généré par install.sh : table propre à Patiento."
  echo "add table inet patiento"
  echo "delete table inet patiento"
  echo "table inet patiento {"
  echo "  chain entree {"
  echo "    type filter hook input priority 0; policy drop;"
  echo "    iif lo accept"
  echo "    ct state established,related accept"
  echo "    ct state invalid drop"
  echo "    ip protocol icmp accept"
  echo "    meta l4proto ipv6-icmp accept"
  echo "    udp dport 68 accept"
  echo "    udp dport 546 accept"
  [[ -n "$SSH_PORT" ]] && echo "    tcp dport { $SSH_PORT } accept"
  echo "    $FILTRE_RESEAU tcp dport { $PORT, 443 } accept"
  echo "  }"
  echo "}"
} > /etc/patiento/pare-feu.nft
nft -c -f /etc/patiento/pare-feu.nft
cat > /etc/systemd/system/patiento-parefeu.service <<'UNIT'
[Unit]
Description=Patiento : pare-feu (table nftables propre)
# Comme nftables.service : sans dépendances par défaut (After=sysinit.target), sinon cycle
# avec cloud-init-network (Before=sysinit.target, After= le réseau) sur une VM cloud-init.
DefaultDependencies=no
After=local-fs.target
Before=shutdown.target
Conflicts=shutdown.target
Wants=network-pre.target
Before=network-pre.target
# nftables.service commence par « flush ruleset » : la table Patiento doit être chargée après lui.
After=nftables.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f /etc/patiento/pare-feu.nft
ExecStop=-/usr/sbin/nft delete table inet patiento

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable patiento-parefeu
systemctl restart patiento-parefeu
fi

etape "Contrôle de l'isolation des conversions"
# /lib et /lib64 sont des liens vers /usr : sans eux le chargeur dynamique est introuvable.
LIENS=()
for l in /bin /lib /lib64 /sbin; do [[ -L $l ]] && LIENS+=(--symlink "$(readlink "$l")" "$l"); done
if ! runuser -u "$SVC_USER" -- bwrap --unshare-net --unshare-pid --ro-bind /usr /usr "${LIENS[@]}" --proc /proc --dev /dev true 2>/dev/null; then
  echo "ATTENTION : bubblewrap ne démarre pas pour l'utilisateur du service (espaces de noms utilisateur interdits ?)." >&2
  echo "  La conversion des diaporamas sera refusée tant que ce n'est pas corrigé." >&2
fi

etape "Premier administrateur"
# Adresse IPv4 de la route par défaut (aucun paquet envoyé), sinon la première adresse connue.
IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)}' || true)"
[[ -n "$IP" ]] || IP="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
SUFFIXE=""; [[ "$PORT" != 80 ]] && SUFFIXE=":$PORT"
CODE=""
if ! grep -qs '"role": *"admin"' "$DATA_DIR/postes.json"; then
  CODE="$(/usr/local/sbin/patiento-admin)"
fi

echo
echo "Installation terminée."
echo "  Accueil   : https://$IP/"
echo "  Contenus  : https://$IP/contenus"
echo "  Appel     : https://$IP/appel?salle=N"
echo
if [[ -f "$DATA_DIR/tls/ca.crt" ]]; then
  echo "Autorité locale : chaque poste est guidé pour l'installer à sa première connexion."
  echo "  Guide     : http://$IP$SUFFIXE/certificat"
  echo "  Empreinte SHA-256 : $(openssl x509 -in "$DATA_DIR/tls/ca.crt" -noout -fingerprint -sha256 | cut -d= -f2)"
  echo "  Empreinte SHA-1 (affichée par Windows) : $(openssl x509 -in "$DATA_DIR/tls/ca.crt" -noout -fingerprint -sha1 | cut -d= -f2)"
else
  echo "Certificat fourni par l'établissement : rien à installer sur les postes qui font confiance à son autorité."
fi
if [[ -n "$CODE" ]]; then
  echo
  echo "Premier administrateur : ouvrir https://$IP/autoriser et saisir ce code (valable 15 minutes) :"
  echo "  $CODE"
else
  echo "Nouveau code administrateur à tout moment : sudo patiento-admin"
fi
echo "TV : horaires par défaut 8 h - 21 h (minuteurs patiento-tv-on et patiento-tv-off) ; commande : sudo patiento-tv on|off"
echo "Redémarrez la machine (sudo reboot) pour lancer l'écran en plein écran."
