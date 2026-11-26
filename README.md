# Odoo – Switch Digital

Mediu local de dezvoltare pentru soluțiile Odoo ale Switch Digital SRL (Odoo 20 Community + PostgreSQL în Docker).

## Structură
```
docker-compose.yml   Odoo + PostgreSQL
.env.example         versiuni și porturi (copiezi în .env)
config/odoo.conf     configurarea Odoo locală
addons/              modulele noastre (aici se lucrează)
  switch_digital_base/   modul de test: meniul „Switch Digital → Note”
addons-oca/          module OCA descărcate (nu se urcă în git)
docs/                specificații pe client (vezi spec-template.md) și ghiduri de publicare
scripts/             scripturi de configurare rulate cu `odoo shell` (ex. setup_site_crm.py)
CLAUDE.md            regulile pentru Claude Code
```

## Prima pornire
Ai nevoie de **Docker Desktop** pornit (https://www.docker.com/products/docker-desktop/).

```bash
cd ~/Documents/"Odoo SwitchDigital"

# 0. Verifică Docker
docker --version
docker compose version

# 1. Configurația locală
cp .env.example .env

# 2. Descarcă imaginile și pornește (prima dată durează câteva minute)
docker compose pull
docker compose up -d
docker compose ps            # ambele servicii trebuie să fie "running"

# 3. Creează baza "dev" și instalează modulul de test
docker compose run --rm odoo odoo -d dev -i switch_digital_base --stop-after-init

# 4. Rulează testele modulului (într-o bază separată)
docker compose run --rm odoo odoo -d test_sd -i switch_digital_base --test-tags /switch_digital_base --stop-after-init
```
La pasul 4, în output trebuie să vezi că testele au rulat fără `FAIL` sau `ERROR`
(caută o linie de tipul `0 failed, 0 error(s)`).

Apoi deschide **http://localhost:8069**, alege baza `dev` și intră cu `admin` / `admin`.
Ar trebui să vezi meniul **Switch Digital → Note**. Creează o notă și apasă „Marchează finalizat”.

## Lucru zilnic
```bash
docker compose up -d                       # pornești
docker compose logs -f odoo                # urmărești logurile (Ctrl+C ca să ieși)
docker compose run --rm odoo odoo -d dev -u switch_digital_base --stop-after-init   # după modificări în cod
docker compose restart odoo                # repornire rapidă
docker compose down                        # oprești (datele rămân)
```

## Git (o singură dată)
```bash
git init
git add .
git commit -m "Schelet proiect Odoo Switch Digital"
# apoi creezi repo-ul privat pe GitHub și:
# git remote add origin https://github.com/<cont>/switch-digital-odoo.git
# git push -u origin main
```

## Probleme frecvente
- **Portul 8069 e ocupat:** schimbă `ODOO_PORT=8070` în `.env`, apoi `docker compose up -d`.
- **Imaginea `odoo:20` nu se descarcă:** pune `ODOO_VERSION=19` în `.env` și schimbă versiunea din
  `__manifest__.py` în `19.0.1.0.0`.
- **Vrei să o iei de la zero (șterge TOATE datele locale):** `docker compose down -v`.

## Flux de lucru
1. **Aplicația Claude:** discuția cu clientul, procesul, oferta, specificația (`docs/spec-template.md`).
2. Salvezi specificația în `docs/` din acest folder.
3. **Claude Code** (deschis în acest folder): „implementează după `docs/spec-<client>-<subiect>.md`”.
4. Testezi local, apoi feedback-ul devine issue pe GitHub.
