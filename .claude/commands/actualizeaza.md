---
description: Actualizează un modul în baza dev după modificări de cod
argument-hint: <nume_modul>
---
Actualizează modulul `$ARGUMENTS` în baza `dev`:

1. `docker compose run --rm odoo odoo -d dev -u $ARGUMENTS --stop-after-init`
2. `docker compose restart odoo`
3. Verifică outputul pentru `ERROR`, `WARNING` nou sau `Traceback`. Dacă e curat, spune-mi ce să verific manual în interfață (http://localhost:8069, baza dev).
