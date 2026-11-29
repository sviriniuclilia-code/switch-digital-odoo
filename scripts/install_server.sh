#!/usr/bin/env bash
# Instalează Odoo de producție pe un server Ubuntu 24.04 nou (Oracle Cloud, ARM).
# Rulare, din folderul repo-ului clonat pe server, ca utilizatorul `ubuntu`:
#   bash scripts/install_server.sh odoo.switchdigital.md
# Se poate rula din nou fără riscuri: nu recreează baza, parolele sau cheia API existente.
# Ghidul complet: docs/server-oracle.md
set -euo pipefail

DOMAIN="${1:?Dă domeniul, ex.: bash scripts/install_server.sh odoo.switchdigital.md}"
DB="${2:-switch_prod}"
cd "$(dirname "$0")/.."
OUT="$HOME/odoo-valori-vercel.txt"
step() { echo; echo "==> $*"; }
DC="sudo docker compose"   # cu sudo: grupul docker se aplică abia la următoarea logare

step "1/8 Docker"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
fi
sudo usermod -aG docker "$USER"
$DC version

step "2/8 Firewall-ul serverului (porturile 80 și 443)"
# Ubuntu de la Oracle vine cu o regulă iptables care respinge tot în afară de SSH.
for port in 80 443; do
  if ! sudo iptables -C INPUT -p tcp --dport "$port" -m state --state NEW -j ACCEPT 2>/dev/null; then
    pos=$(sudo iptables -L INPUT --line-numbers -n | awk '$2 == "REJECT" { print $1; exit }')
    if [ -n "$pos" ]; then
      sudo iptables -I INPUT "$pos" -p tcp --dport "$port" -m state --state NEW -j ACCEPT
    fi
  fi
done
sudo apt-get update -q >/dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q iptables-persistent >/dev/null
sudo netfilter-persistent save >/dev/null
echo "Porturile 80 și 443 sunt deschise pe server."

step "3/8 Configurarea (.env și config/odoo.prod.conf)"
if [ ! -f .env ]; then
  umask 077
  cat > .env <<EOF
# Producție. Generat de scripts/install_server.sh. NU se urcă în git.
COMPOSE_FILE=docker-compose.prod.yml
ODOO_VERSION=20
POSTGRES_VERSION=17
ODOO_DOMAIN=$DOMAIN
ODOO_DB=$DB
DB_USER=odoo
DB_PASSWORD=$(openssl rand -hex 24)
EOF
  umask 022
  echo "Creat .env cu o parolă nouă pentru PostgreSQL."
else
  echo ".env există deja, îl păstrez."
fi
if [ ! -f config/odoo.prod.conf ]; then
  sed -e "s/__DB_NAME__/$DB/g" -e "s/__ADMIN_PASSWD__/$(openssl rand -hex 24)/" \
    config/odoo.prod.conf.example > config/odoo.prod.conf
  echo "Creat config/odoo.prod.conf cu parolă master nouă."
else
  echo "config/odoo.prod.conf există deja, îl păstrez."
fi

step "4/8 Descarc imaginile și pornesc PostgreSQL"
$DC pull -q
$DC up -d db
for _ in $(seq 1 30); do
  $DC exec -T db pg_isready -U odoo -q && break
  sleep 2
done

step "5/8 Baza $DB cu modulul CRM"
NEW_DB=""
if [ "$($DC exec -T db psql -U odoo -d postgres -tAc "select 1 from pg_database where datname = '$DB'")" != "1" ]; then
  $DC run --rm -T odoo odoo -d "$DB" -i crm --stop-after-init --no-http --log-level=warn
  NEW_DB=1
  echo "Baza $DB creată, CRM instalat."
else
  echo "Baza $DB există deja, nu o ating."
fi

step "6/8 Parola admin, configurarea pentru site și cheia API"
ADMIN_PASS=""
if [ -n "$NEW_DB" ]; then
  ADMIN_PASS=$(openssl rand -base64 18 | tr -d '/+=')
  printf '%s\n' \
    'u = env.ref("base.user_admin")' \
    "u.write({'password': '$ADMIN_PASS', 'tz': 'Europe/Chisinau'})" \
    'env.cr.commit()' |
    $DC run --rm -T odoo odoo shell -d "$DB" --no-http --log-level=warn >/dev/null
fi
SETUP=$($DC run --rm -T odoo odoo shell -d "$DB" --no-http --log-level=warn < scripts/setup_site_crm.py)
echo "$SETUP"
API_KEY=$(printf '%s\n' \
  'u = env["res.users"].search([("login", "=", "site-web-api")])' \
  'Key = env["res.users.apikeys"].sudo()' \
  'if Key.search_count([("user_id", "=", u.id), ("name", "=", "Site web productie")]):' \
  '    print("EXISTA")' \
  'else:' \
  '    print(Key.with_user(u).sudo()._generate("rpc", "Site web productie", None))' \
  '    env.cr.commit()' |
  $DC run --rm -T odoo odoo shell -d "$DB" --no-http --log-level=warn | tail -1)

step "7/8 Pornesc Odoo și HTTPS"
$DC up -d
code=""
for _ in $(seq 1 36); do
  # --resolve: testează Caddy + certificatul direct pe acest server (fără să depindă de rutare)
  code=$(curl -s -o /dev/null -w '%{http_code}' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/web/login" || true)
  [ "$code" = "200" ] && break
  sleep 5
done
if [ "$code" = "200" ]; then
  echo "OK: https://$DOMAIN răspunde."
else
  echo "ATENȚIE: https://$DOMAIN nu răspunde încă (cod: ${code:-niciun răspuns})."
  echo "  De obicei înseamnă că DNS-ul nu indică încă spre acest server sau porturile 80/443"
  echo "  nu sunt deschise în Oracle (Security List). Caddy reîncearcă singur; verifică din nou peste câteva minute:"
  echo "  curl -sI https://$DOMAIN/web/login | head -1"
fi

step "8/8 rclone și backup-ul zilnic (02:30)"
command -v rclone >/dev/null 2>&1 || curl -fsSL https://rclone.org/install.sh | sudo bash
( crontab -l 2>/dev/null | grep -v 'backup_odoo.sh' || true
  echo "30 2 * * * cd $PWD && scripts/backup_odoo.sh $DB >> \$HOME/backup-odoo.log 2>&1" ) | crontab -
echo "Backup programat. Mai trebuie conectat Google Drive: docs/backup-google-drive.md, pașii 2-4."

# Valorile pentru Vercel: fișier citibil doar de tine, de șters după ce le copiezi
umask 077
{
  echo "# Valori pentru Vercel (Settings -> Environment Variables). Șterge fișierul după copiere: rm $OUT"
  echo "ODOO_URL=https://$DOMAIN"
  echo "$SETUP" | grep -E '^ODOO_(DB|TEAM_ID|SOURCE_ID|MEDIUM_ID|TAG_IDS)='
  if [ "$API_KEY" = "EXISTA" ]; then
    echo "ODOO_API_KEY=<cheia creată la prima instalare; dacă ai pierdut-o, șterge-o din Odoo și rulează din nou scriptul>"
  else
    echo "ODOO_API_KEY=$API_KEY"
  fi
  echo "CRON_SECRET=$(openssl rand -hex 24)"
} > "$OUT"
umask 022

echo
echo "================ GATA ================"
echo "Odoo: https://$DOMAIN  (baza $DB)"
if [ -n "$ADMIN_PASS" ]; then
  echo "Logare: admin / $ADMIN_PASS"
  echo "  -> salveaz-o ACUM în managerul de parole; nu se mai afișează."
fi
echo "Valorile pentru Vercel sunt în: $OUT   (citește-le cu: cat $OUT)"
echo "Ieși și intră din nou pe server (exit, apoi ssh) ca să poți folosi docker fără sudo."
