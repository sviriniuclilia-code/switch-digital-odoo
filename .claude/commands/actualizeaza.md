---
description: Actualizează un modul în baza lui locală după modificări de cod
argument-hint: <nume_modul>
---
Actualizează modulul `$ARGUMENTS` în baza lui locală (vezi regula 9 din `CLAUDE.md`):
`switch_digital_*` → baza `dev`; `<client>_*` → baza `<client>_dev` (ex. `mobila_nord_*` → `mobila_nord_dev`).

1. `docker compose run --rm odoo odoo -d <baza> -u $ARGUMENTS --stop-after-init`
2. `docker compose restart odoo`
3. Verifică outputul pentru `ERROR`, `WARNING` nou sau `Traceback`. Dacă e curat, spune-mi ce să verific manual în interfață (http://localhost:8069, baza modulului).
