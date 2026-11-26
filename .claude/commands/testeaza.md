---
description: Rulează testele unui modul într-o bază curată și raportează rezultatul
argument-hint: <nume_modul>
---
Rulează testele modulului `$ARGUMENTS`:

1. Șterge baza de test veche: `docker compose exec db dropdb -U odoo --if-exists --force test_$ARGUMENTS`
2. Rulează: `docker compose run --rm odoo odoo -d test_$ARGUMENTS -i $ARGUMENTS --test-tags /$ARGUMENTS --stop-after-init`
3. Caută în output linia `failed, ... error(s)` și orice `ERROR`, `FAIL` sau `Traceback`.
4. Raportează pe scurt, în română: câte teste au trecut, ce a picat și cauza probabilă. Nu corecta codul fără să întrebi.
