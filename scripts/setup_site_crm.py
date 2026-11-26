"""Configurarea Odoo CRM pentru lead-urile din site-ul Switch Digital.

Specificație: docs/spec-switch-digital-site-crm.md
Pași de publicare: docs/publicare-site-crm.md

Ce face (se poate rula de mai multe ori, nu creează dubluri):
  1. sursa UTM „Site web”;
  2. etichetele CRM pentru serviciile din formular;
  3. utilizatorul tehnic `site-web-api` (fără parolă, doar drepturi de vânzări
     pe documentele proprii), care se autentifică exclusiv cu cheie API.
La final afișează valorile pentru variabilele de mediu ale site-ului (ODOO_*).
NU creează cheia API: aceea se generează separat (vezi docs/publicare-site-crm.md).

Rulare (local; pe alt server înlocuiești `dev` cu baza de acolo):
  docker compose run --rm -T odoo odoo shell -d dev --no-http --log-level=warn < scripts/setup_site_crm.py

Necesită modulul `crm` instalat în baza respectivă.
"""

# `env` e injectat de `odoo shell`.
env = env  # noqa: F821

if "crm.lead" not in env:
    raise SystemExit("Modulul CRM nu e instalat în această bază. Rulează întâi: odoo -d <baza> -i crm --stop-after-init")

# Codurile sunt cele din site (lib/content.ts → SERVICE_CODES). Numele sunt etichetele din Odoo.
SERVICES = [
    ("odoo", "Odoo"),
    ("website", "Site web"),
    ("automation", "Automatizare / AI"),
    ("consulting", "Consultanță"),
    ("other", "Altceva"),
]
TECH_LOGIN = "site-web-api"

# 1. Sursa UTM
Source = env["utm.source"]
source = Source.search([("name", "=", "Site web")], limit=1) or Source.create({"name": "Site web"})
medium = env.ref("utm.utm_medium_website")

# 2. Etichetele pentru servicii
Tag = env["crm.tag"]
tags = {code: (Tag.search([("name", "=", name)], limit=1) or Tag.create({"name": name})) for code, name in SERVICES}

# 3. Echipa de vânzări (cea implicită) și prima ei etapă
team = env.ref("sales_team.team_sales_department")
first_stage = env["crm.stage"].search(
    ["|", ("team_ids", "=", False), ("team_ids", "in", team.id)], order="sequence", limit=1
)

# 4. Utilizatorul tehnic
groups = [env.ref("base.group_user").id, env.ref("sales_team.group_sale_salesman").id]
Users = env["res.users"].with_context(active_test=False, no_reset_password=True)
user = Users.search([("login", "=", TECH_LOGIN)], limit=1)
if user:
    user.write({"active": True, "group_ids": [(6, 0, groups)]})
else:
    user = Users.create({
        "name": "Site web (API)",
        "login": TECH_LOGIN,
        "email": "site-web-api@example.invalid",
        "group_ids": [(6, 0, groups)],
    })

env.cr.commit()

tag_ids = ",".join(f"{code}:{tags[code].id}" for code, _ in SERVICES)
print("\n=== Configurare gata. Variabile pentru site (Vercel / .env.local) ===")
print(f"ODOO_DB={env.cr.dbname}")
print(f"ODOO_TEAM_ID={team.id}")
print(f"ODOO_SOURCE_ID={source.id}")
print(f"ODOO_MEDIUM_ID={medium.id}")
print(f"ODOO_TAG_IDS={tag_ids}")
print("ODOO_URL=<adresa publică a Odoo, cu https>")
print("ODOO_API_KEY=<cheia utilizatorului site-web-api, vezi docs/publicare-site-crm.md>")
print(f"\nEchipa: {team.name} · prima etapă: {first_stage.name} · utilizator tehnic: {user.login} (ID {user.id})")
