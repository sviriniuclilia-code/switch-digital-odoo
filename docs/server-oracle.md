# Server Odoo de producție pe Oracle Cloud (gratuit)

Odoo 20 Community pe un server **Always Free** Oracle (ARM), cu HTTPS automat (Caddy + Let's Encrypt)
și backup zilnic pe Google Drive. Cost: 0 lei, cât timp serverul rămâne în limita gratuită.

Fișierele folosite: `docker-compose.prod.yml`, `config/Caddyfile`, `config/odoo.prod.conf.example`,
`scripts/install_server.sh`, `scripts/backup_odoo.sh`.

Ordinea: **1 → 2 → 3** se fac în consola Oracle și la domeniu; **4 → 6** în Terminal pe Mac.

## Reguli ca să rămână gratuit
- Forma serverului: **VM.Standard.A1.Flex**, cu eticheta *Always Free-eligible*. Total pe cont: maxim
  2 OCPU și 12 GB RAM; peste limită, Oracle dezactivează serverele și le șterge după 30 de zile.
  Aici folosim **1 OCPU și 6 GB**, adică jumătate din limită.
- Intră în consola Oracle măcar o dată pe lună: conturile neutilizate 30 de zile pot fi suspendate.
- Nu trece contul pe „Pay As You Go” fără să discutăm (nu se mai poate reveni).

## 1. Creează serverul
Consola: https://cloud.oracle.com → meniul ☰ → **Compute → Instances → Create instance**.
- **Name:** `odoo-prod`
- **Image:** Change image → **Canonical Ubuntu 24.04** (cea simplă, nu „Minimal”).
- **Shape:** Change shape → **Ampere** → **VM.Standard.A1.Flex** → OCPU **1**, Memory **6 GB**.
- **Networking:** lasă „Create new virtual cloud network” și „public subnet”;
  bifat **Automatically assign public IPv4 address**.
- **Add SSH keys:** **Generate a key pair for me** → **Download private key** (se descarcă un fișier `.key`).
- **Boot volume:** lasă implicit.
- **Create.** După 1–2 minute, starea devine **Running**. Notează **Public IP address**.

Dacă apare *Out of host capacity*: încearcă alt **Availability domain** (AD-2, AD-3) din aceeași pagină
sau reîncearcă peste câteva ore.

## 2. Deschide porturile 80 și 443 în Oracle
Pagina serverului → la **Primary VNIC**, click pe **Subnet** → **Security** (sau *Security Lists*) →
lista implicită → **Add Ingress Rules**:
- Source CIDR: `0.0.0.0/0` · IP Protocol: **TCP** · Destination Port Range: `80,443` → **Add Ingress Rules**.

## 3. Adresa odoo.switchdigital.md
Unde e administrat DNS-ul domeniului `switchdigital.md` (Vercel, registrarul .md etc.), adaugă:
- Tip **A** · Nume **`odoo`** · Valoare: **IP-ul public** de la pasul 1 · TTL: 300 (sau implicit).

Verificare pe Mac (după câteva minute):
```bash
dig +short odoo.switchdigital.md      # trebuie să afișeze IP-ul serverului
```

## 4. Intră pe server
```bash
mkdir -p ~/.ssh && mv ~/Downloads/ssh-key-*.key ~/.ssh/oracle-odoo.key && chmod 600 ~/.ssh/oracle-odoo.key
ssh -i ~/.ssh/oracle-odoo.key ubuntu@<IP-ul-serverului>
```
La prima conectare răspunde `yes`. Promptul devine `ubuntu@odoo-prod:~$`.

## 5. Adu codul pe server (cheie de citire doar pentru acest repo)
Pe server:
```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/github_deploy -C odoo-prod && cat ~/.ssh/github_deploy.pub
```
Copiază rândul afișat (`ssh-ed25519 ...`) în GitHub:
https://github.com/sviriniuclilia-code/switch-digital-odoo/settings/keys/new
→ Title `odoo-prod` · Key: rândul copiat · **nu** bifa „Allow write access” → **Add key**.

Apoi, pe server:
```bash
GIT_SSH_COMMAND="ssh -i ~/.ssh/github_deploy -o StrictHostKeyChecking=accept-new" \
  git clone --branch docs/spec-site-crm git@github.com:sviriniuclilia-code/switch-digital-odoo.git
cd switch-digital-odoo && git config core.sshCommand "ssh -i ~/.ssh/github_deploy"
ls docker-compose.prod.yml scripts/install_server.sh      # verificare: ambele există
```

## 6. Instalează
```bash
bash scripts/install_server.sh odoo.switchdigital.md
```
Durează 5–10 minute. La final afișează:
- parola utilizatorului **admin** → salveaz-o imediat în managerul de parole (nu se mai afișează);
- unde sunt valorile pentru Vercel: `cat ~/odoo-valori-vercel.txt`.

Ieși (`exit`) și intră din nou cu comanda `ssh` de la pasul 4, apoi verifică:
```bash
cd switch-digital-odoo && docker compose ps     # db, odoo, caddy: toate „running” / „Up”
```
Pe Mac:
```bash
curl -sI https://odoo.switchdigital.md/web/login | head -1     # HTTP/2 200
```
Deschide https://odoo.switchdigital.md și intră cu `admin` și parola afișată.

## După instalare
1. **Backup pe Google Drive:** `docs/backup-google-drive.md`, pașii 2–4 (rclone e deja instalat,
   backup-ul zilnic e deja programat).
2. **Site-ul:** `docs/publicare-site-crm.md`, secțiunea 2 (Vercel), cu valorile din
   `~/odoo-valori-vercel.txt`. După copiere, pe server: `rm ~/odoo-valori-vercel.txt`.

## Actualizări
```bash
cd switch-digital-odoo
git pull                                  # cod nou din GitHub
docker compose pull && docker compose up -d   # imagini noi Odoo / PostgreSQL / Caddy
sudo apt-get update && sudo apt-get upgrade -y   # sistemul (o dată pe lună)
```
