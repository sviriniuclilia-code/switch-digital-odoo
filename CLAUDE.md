# Odoo – Switch Digital: reguli pentru Claude Code

Acest repo conține modulele Odoo dezvoltate de Switch Digital SRL pentru clienți.
Discuțiile de business, ofertele și specificațiile se fac în aplicația Claude. Aici se implementează.

## Context
- Versiune Odoo: **20.0** (Community), rulată local în Docker (`docker-compose.yml`).
- Clienți: IMM-uri și micro-firme din Moldova. Interfața și textele vizibile sunt în **română**.
  Codul, numele tehnice și comentariile din cod pot fi în engleză sau română, dar consecvent în cadrul unui modul.
- Fiecare funcționalitate pornește de la o specificație din `docs/` (vezi `docs/spec-template.md`).
  Dacă specificația lipsește sau e neclară, întreabă înainte să scrii cod.

## Reguli obligatorii
1. **Nu modifica niciodată codul de bază Odoo** sau modulele OCA din `addons-oca/`.
   Totul se face prin module proprii în `addons/`, prin moștenire (`_inherit`, view-uri cu `inherit_id` și xpath).
2. Un modul = o responsabilitate clară. Prefixe de nume:
   - `switch_digital_*`: module refolosibile la mai mulți clienți;
   - `<client>_*`: module specifice unui client.
3. Versiunea din manifest: `20.0.X.Y.Z`. Licență implicită: `LGPL-3` (decizie de business; schimbă doar la cerere).
4. Fiecare model nou are drepturi în `security/ir.access.csv` (format Odoo 20: `id,name,model_id,group_id/id,operation,domain`,
   unde `model_id` e numele modelului, ex. `sd.note`, iar `operation` e o combinație din `crud`).
   Fișierul vechi `ir.model.access.csv` NU mai există în Odoo 20. Nu lăsa modele fără acces definit.
5. Fiecare logică de business (calcul, validare, schimbare de stare) are cel puțin un test în `tests/`.
6. Înainte să scrii cod nou, verifică dacă Odoo standard sau un modul OCA acoperă deja nevoia și spune.
7. Fără date reale de client în repo (nume de persoane, IDNP, conturi bancare). Folosește date fictive.
8. Nu schimba versiunea Odoo, imaginile Docker sau structura repo-ului fără să întrebi.

## Comenzi (rulează din rădăcina repo-ului)
```bash
docker compose up -d                                   # pornește Odoo + PostgreSQL
docker compose logs -f odoo                            # urmărește logurile
# instalează / actualizează un modul în baza "dev"
docker compose run --rm odoo odoo -d dev -i <modul> --stop-after-init
docker compose run --rm odoo odoo -d dev -u <modul> --stop-after-init
# rulează testele unui modul într-o bază separată
docker compose run --rm odoo odoo -d test_<modul> -i <modul> --test-tags /<modul> --stop-after-init
# modul nou (schelet generat de Odoo)
docker compose run --rm odoo odoo scaffold <modul> /mnt/extra-addons
docker compose down                                    # oprește (datele rămân în volume)
```
Interfața: http://localhost:8069 (sau portul din `.env`).

## Definiția „gata”
- Modulul se instalează și se actualizează fără erori sau warning-uri noi în log.
- Testele trec.
- Ce a fost cerut în specificație e bifat în secțiunea „Criterii de acceptare” a specificației.
- Ai descris pe scurt ce s-a schimbat și cum se verifică manual în interfață.
