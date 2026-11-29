# Publicare: lead-uri din site în Odoo CRM

Pașii pentru a trece integrarea din dezvoltare în producție.
Specificația: [`spec-switch-digital-site-crm.md`](spec-switch-digital-site-crm.md).
Codul site-ului: ramura `feature/odoo-crm` din `switch-digital-web`.

Bifează pe măsură ce avansezi. Ordinea contează: site-ul se publică ultimul.

## 0. Înainte de orice
- [ ] **Textul juridic final** al politicii de confidențialitate e pus în `components/PrivacyView.tsx`
      (în RO / EN / RU, inclusiv durata de păstrare marcată `[DE COMPLETAT]`), iar mențiunea
      „Text provizoriu” e scoasă. Dacă textul bifei sau al politicii se schimbă, crește `CONSENT_VERSION`
      în `lib/content.ts` (ex. `2026-12`).
- [ ] **Cheia de dezvoltare** „Switch Odoo MCP” din baza locală `dev` e revocată (s-a văzut în clar la teste):
      în Odoo local → logat ca `site-web-api` → Preferințe → Securitatea contului → șterge cheia.

## 1. Odoo de producție
Odoo trebuie să fie accesibil public prin **HTTPS**. Decizia Q6: server gratuit **Oracle Cloud Always Free**,
instalat după [`server-oracle.md`](server-oracle.md). Scriptul `scripts/install_server.sh` face automat
pașii 1.1–1.3 de mai jos; dacă l-ai folosit, treci direct la pasul 1.4.
Odoo Online **nu** e o alternativă pe planurile gratuit și Standard: API-ul extern, prin care site-ul trimite
lead-urile, există doar pe planul Custom.

1. [ ] Modulul **CRM** instalat în baza de producție.
2. [ ] Rulează scriptul de configurare pe server, în folderul proiectului (înlocuiește `<baza>`):
   ```bash
   docker compose run --rm -T odoo odoo shell -d <baza> --no-http --log-level=warn < scripts/setup_site_crm.py
   ```
   Notează valorile afișate (`ODOO_DB`, `ODOO_TEAM_ID`, `ODOO_SOURCE_ID`, `ODOO_MEDIUM_ID`, `ODOO_TAG_IDS`).
   ID-urile diferă de cele din `dev`, deci nu le copia din `.env.local`.
3. [ ] **Cheia API** pentru `site-web-api`. Alege una dintre variante:
   - **A. Fără expirare (recomandat pentru producție).** Doar un administrator o poate crea. Rulează pe server
     și copiază cheia afișată direct în Vercel (pasul 2), fără s-o salvezi în altă parte:
     ```bash
     printf '%s\n' 'u = env["res.users"].search([("login", "=", "site-web-api")])' 'k = env["res.users.apikeys"].with_user(u).sudo()._generate("rpc", "Site web productie", None)' 'env.cr.commit()' 'print(k)' | docker compose run --rm -T odoo odoo shell -d <baza> --no-http --log-level=warn
     ```
   - **B. Cu expirare (maxim 90 de zile).** Setezi o parolă pentru `site-web-api`, te loghezi cu el →
     Preferințe → Securitatea contului → Cheie API nouă. Pune-ți un memento în calendar cu o săptămână
     înainte de expirare: când cheia expiră, lead-urile nu mai ajung în Odoo (rămân doar „netrimise” în site).
4. [ ] Test rapid de pe calculatorul tău (îți cere cheia fără s-o afișeze):
   ```bash
   read -s "K?Cheia: " && curl -s -X POST https://<odoo-producție>/json/2/res.users/context_get -H "Content-Type: application/json" -H "X-Odoo-Database: <baza>" -H "Authorization: bearer $K" -d '{}'; unset K
   ```
   Trebuie să vezi un răspuns cu `"uid"`. „Invalid apikey” = cheie greșită.

## 2. Vercel (site-ul)
1. [ ] În proiectul Vercel → Settings → Environment Variables (mediul **Production**, și **Preview** dacă vrei
      să testezi ramura înainte), adaugă:

   | Variabilă | Valoare |
   |---|---|
   | `ODOO_URL` | `https://<odoo-producție>` (fără `/` la final) |
   | `ODOO_DB` | din pasul 1.2 |
   | `ODOO_API_KEY` | din pasul 1.3 (marchează-o *Sensitive*) |
   | `ODOO_TEAM_ID`, `ODOO_SOURCE_ID`, `ODOO_MEDIUM_ID`, `ODOO_TAG_IDS` | din pasul 1.2 |
   | `CRON_SECRET` | un șir lung aleator, ex. rezultatul comenzii `openssl rand -hex 24` |

2. [ ] **Frecvența cron-ului.** `vercel.json` cere rulare la 15 minute. Pe planul gratuit (Hobby), din câte știu,
      Vercel acceptă doar job-uri zilnice și poate refuza publicarea cu un program mai des. Verifică planul:
      dacă e Hobby, schimbă în `vercel.json` programul în `"0 6 * * *"` (zilnic, 06:00 UTC). Butonul
      „Retrimite în Odoo” din `/admin` rămâne oricum disponibil.
3. [ ] Deschide un Pull Request din `feature/odoo-crm` în `main`. Vercel face un **preview**: trimite un formular
      de test acolo (dacă ai pus variabilele și pe Preview) și verifică să apară în CRM.
4. [ ] Unește PR-ul în `main` → se publică site-ul. La prima cerere, tabela `leads` primește automat coloanele noi
      (nu se pierd date).

## 3. Verificare după publicare
- [ ] Trimite un formular real de pe switchdigital.md → apare în CRM ca oportunitate în prima etapă,
      cu sursa „Site web” și eticheta serviciului.
- [ ] În `/admin` → „Mesaje”, coloana Odoo arată ✔ și link către oportunitate.
- [ ] Lead-urile vechi (de dinainte de integrare) apar ca „netrimise”. Decide dacă le trimiți în Odoo
      (butonul „Retrimite în Odoo toate netrimise”) sau le lași doar în site. Atenție: cron-ul le va trimite
      oricum automat, până la 10 încercări. *Ele nu au consimțământ salvat, pentru că au fost trimise
      înainte de bifă.*
- [ ] Șterge oportunitatea de test din CRM.
