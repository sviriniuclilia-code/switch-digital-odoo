# Specificație: Lead-uri din site în Odoo CRM – Switch Digital (intern)

> Stare: **implementat și testat local** (ramura `feature/odoo-crm` în `switch-digital-web`). Decizii luate pe 2026-11-26 (vezi „Decizii”). Rămâne deschisă doar găzduirea în producție.
> Repo-uri implicate: `switch-digital-web` (site, Next.js) și acesta (Odoo, doar configurare).

## 1. Context
- **Client:** Switch Digital SRL (intern), site-ul de prezentare `switchdigital.md`.
- **Problema de azi:** formularul de contact salvează lead-urile doar în baza site-ului (tabela `leads`, panoul `/admin`).
  Ca să lucrezi cu ele în vânzări trebuie copiate manual în Odoo, deci se pot pierde sau întârzia.
- **Rezultat dorit:** fiecare lead valid din formular apare automat în Odoo CRM, în câteva secunde, cu sursa „Site web”.
  Niciun lead nu se pierde când Odoo e indisponibil.

## 2. Ce acoperă Odoo standard / OCA
- **CRM** (`crm`, standard): modelul `crm.lead`, echipe de vânzări, pipeline, etichete (`crm.tag`), activități, detectarea lead-urilor similare.
- **UTM** (`utm`, standard, dependență a CRM): sursa „Site web” și mediul „Website” pe lead.
- **API extern JSON-2** (standard): `POST /json/2/crm.lead/create`, autentificare cu cheie API a unui utilizator.
- **Ce rămâne de dezvoltat custom:**
  - **în Odoo: nimic (fără modul nou).** Doar configurare: instalare `crm`, utilizator tehnic, cheie API, sursă UTM,
    echipa de vânzări și etichetele pentru servicii.
  - **în site:** bifa de consimțământ și câmpul „serviciu dorit” în formular, trimiterea lead-ului către Odoo din
    `app/api/lead/route.ts`, câmpuri noi în tabela `leads`, retrimitere manuală (`/admin`) și automată (Vercel Cron).
- Variante respinse:
  - **Alias de email CRM:** câmpurile nu ajung structurat, totul intră în textul mesajului.
  - **Modul propriu cu endpoint public:** nu e necesar, pentru că site-ul are server și cheia API poate sta în siguranță acolo.
  - **`website_crm`:** funcționează doar pentru formulare făcute cu Website-ul Odoo.

## 3. Utilizatori și drepturi
| Rol | Ce vede | Ce poate modifica |
|---|---|---|
| Utilizator tehnic „Site web” (Odoo, fără acces la interfață) | Doar ce îi trebuie pentru creare | Creează `crm.lead`. Grup: Vânzări / Utilizator: doar documentele proprii |
| Echipa de vânzări (Odoo) | Lead-urile din CRM, ca orice lead | Tot ce permite CRM standard |
| Admin site (`/admin`) | Lead-urile din site + starea sincronizării cu Odoo | Status lead, buton „Retrimite în Odoo” |

- **Expirarea cheii (Odoo 20):** un utilizator obișnuit poate crea chei de cel mult 90 de zile (setarea `api_key_duration` pe grupul „Is regular user”).
  Doar un administrator sau un script rulat cu drepturi de sistem poate crea o cheie fără expirare. Decizie necesară pentru producție:
  cheie fără expirare (o creează administratorul) sau cheie de 90 de zile, reînnoită periodic, cu un memento în calendar.
- Cheia API a utilizatorului tehnic stă **doar** în variabilele de mediu ale serverului site-ului (Vercel), niciodată în cod sau în browser.
- Lead-urile create prin API au ca autor utilizatorul tehnic. Intră **nerepartizate**: `team_id` = echipa de vânzări, `user_id` gol
  (se trimite explicit `false`, ca să nu devină responsabil utilizatorul tehnic). Cineva din echipă le preia manual.

## 4. Date (câmpuri noi / modele noi)
**Odoo:** niciun model sau câmp nou.

Maparea site → `crm.lead`:
| Câmp site | Câmp Odoo | Observații |
|---|---|---|
| `name` | `contact_name` | |
| `name` | `name` (titlul lead-ului) | Format: `Site: <nume>` |
| `email` | `email_from` | |
| `phone` | `phone` | Opțional |
| `message` | `description` | Opțional, text simplu |
| `source = website` | `source_id` | Sursa UTM „Site web” (creată la configurare) |
| (fix) | `medium_id` | Mediul UTM „Website” (standard) |
| (fix) | `type` | `opportunity`: intră direct în pipeline, prima etapă („Nou”) |
| (fix) | `team_id` | Echipa de vânzări (ID din configurare, `ODOO_TEAM_ID`) |
| (fix) | `user_id` | `false` (nerepartizat) |
| `service` | `tag_ids` | O etichetă CRM per serviciu (tabelul de mai jos); gol = fără etichetă |
| limba paginii (ro/en/ru) | `lang_id` | Opțional, dacă limba e activă în Odoo |
| `consent_at` | `description` (rând separat, la final) | Ex. „Consimțământ prelucrare date: da, 2026-11-26 14:03 (Europe/Chisinau)” |

Opțiunile pentru „serviciu dorit” (câmp opțional pentru vizitator):
| Cod (`service`) | Text RO / EN / RU în formular | Etichetă CRM |
|---|---|---|
| `odoo` | Implementare Odoo / Odoo implementation / Внедрение Odoo | Odoo |
| `website` | Site web / Website / Веб-сайт | Site web |
| `automation` | Automatizare / AI · Automation / AI · Автоматизация / ИИ | Automatizare / AI |
| `consulting` | Consultanță / Consulting / Консалтинг | Consultanță |
| `other` | Altceva / Other / Другое | Altceva |

- Etichetele se caută după nume în Odoo; ID-urile se pot fixa în configurare (`ODOO_TAG_IDS`) ca să evităm o cerere în plus.
- Codurile sunt validate în site (zod, `enum`). Orice altă valoare se respinge.

**Site, tabela `leads`** (coloane noi):
| Câmp | Tip | Obligatoriu | Observații |
|---|---|---|---|
| `odoo_id` | integer | nu | ID-ul `crm.lead` creat; gol = netrimis |
| `odoo_synced_at` | timestamp | nu | Momentul trimiterii reușite |
| `odoo_error` | text | nu | Ultima eroare (scurtă, fără date sensibile) |
| `odoo_attempts` | integer | da, implicit 0 | Numărul de încercări |
| `service` | text | nu | Unul dintre codurile de mai sus |
| `consent_at` | timestamp | da (pentru lead-uri noi) | Momentul bifării; lead-urile vechi rămân cu gol |
| `consent_text_version` | text | da (pentru lead-uri noi) | Versiunea textului de consimțământ (ex. `2026-11`), ca să știm la ce a fost de acord |

**Site, pagină nouă:** „Politica de confidențialitate” (RO / EN / RU), legată din textul bifei și din footer.
Textul juridic îl furnizează Switch Digital; în implementare se pune un text provizoriu marcat clar „DE ÎNLOCUIT”.

## 5. Flux de lucru
1. Vizitatorul completează formularul (opțional alege serviciul), **bifează consimțământul** și îl trimite la `POST /api/lead`.
2. Validarea, limita de cereri și honeypot-ul rămân ca acum. În plus, serverul respinge cererea fără consimțământ
   (400, mesaj „Trebuie să fii de acord cu prelucrarea datelor.”). Bifa e verificată și în browser, dar decizia e pe server.
3. Lead-ul se salvează în baza site-ului, ca acum. Salvarea locală are loc **înainte** de apelul către Odoo.
4. Serverul site-ului apelează Odoo:
   `POST {ODOO_URL}/json/2/crm.lead/create`, antete `Authorization: bearer {ODOO_API_KEY}` și
   `X-Odoo-Database: {ODOO_DB}`, corp `{"vals_list": [{...valorile din mapare...}]}`. Timeout: 5 secunde.
   Răspunsul e lista de ID-uri create, ex. `[42]`. Fără cheie validă: `401`.
   *(Verificat în codul Odoo 20, `addons/rpc/controllers/json2.py`: argumentele din corp se transmit metodei cu numele lor,
   iar `create` primește `vals_list`. `X-Odoo-Database` e necesar când serverul are mai multe baze, ca local.)*
5. Dacă reușește, se salvează `odoo_id` și `odoo_synced_at`. Dacă eșuează, se salvează `odoo_error` și se mărește `odoo_attempts`.
6. **Vizitatorul primește „mulțumim” în ambele cazuri.** Eșecul Odoo nu i se arată.
7. Lead-urile netrimise se retrimit:
   - manual, din `/admin` (buton „Retrimite în Odoo”, pe lead sau pentru toate);
   - automat, printr-un job Vercel Cron la fiecare 15 minute (`vercel.json` → ruta `/api/cron/odoo-sync`, protejată cu
     `CRON_SECRET`), cel mult 10 încercări per lead și cel mult 20 de lead-uri per rulare. După 10 încercări rămâne doar retrimiterea manuală.
   - *Notă:* pe planul gratuit Vercel, Cron poate rula mai rar decât la 15 minute. De verificat la publicare; dacă e cazul, se acceptă o rulare pe zi plus butonul manual.
- **Stări sincronizare (site):** Netrimis → Trimis. Eroare = Netrimis cu `odoo_error` completat.
- **Reguli și validări:**
  - un lead cu `odoo_id` completat nu se mai trimite niciodată (fără dubluri din retrimitere);
  - lead-urile prinse de honeypot nu se salvează și nu se trimit (ca acum);
  - variabilele `ODOO_URL`, `ODOO_DB`, `ODOO_API_KEY`, `ODOO_TEAM_ID` lipsă înseamnă că integrarea e oprită: lead-ul se salvează local,
    iar în log apare un avertisment (fără să crape formularul).

## 6. Ecrane și rapoarte
- **Odoo CRM:** oportunitățile apar în pipeline-ul echipei, în prima etapă, fără responsabil, cu sursa „Site web” și eticheta serviciului.
  Se pot filtra după sursă și etichetă (filtre standard).
- **Site, formular:** câmp de alegere „Ce serviciu te interesează?” (opțional) și bifa „Sunt de acord cu prelucrarea datelor
  conform [Politicii de confidențialitate]” (obligatorie), în RO / EN / RU.
- **Site `/admin`:** coloane noi „Serviciu” și „Odoo” (✔ trimis cu link către oportunitate / ⚠ eroare / — netrimis) și butonul „Retrimite în Odoo”.

## 7. Integrări
- Site (Next.js pe Vercel) → Odoo (API JSON-2), într-o singură direcție.
- **Mediu local de test:** Odoo pe `http://localhost:8069` (baza `dev`) și site pe `http://localhost:3000` (`npm run dev`).
  Serverul site-ului ajunge la Odoo local direct.
- **Producție:** necesită Odoo accesibil public prin HTTPS. Găzduirea Odoo nu intră în această specificație.

## 8. În afara scopului
- Sincronizarea inversă (stări din Odoo înapoi în site).
- Deduplicarea automată a lead-urilor. CRM standard arată oricum lead-urile similare.
- Găzduirea Odoo în producție.
- Notificări personalizate. Se folosesc notificările standard CRM.
- Atribuirea automată (reguli de repartizare CRM). Se poate activa ulterior din setările CRM, fără cod.
- Textul juridic final al politicii de confidențialitate (îl furnizează Switch Digital).

## 9. Criterii de acceptare
- [x] În Odoo `dev`: modulul `crm` e instalat, utilizatorul tehnic „Site web (API)” (`site-web-api`) are doar drepturile din secțiunea 3, iar sursa UTM „Site web” și cele 5 etichete de servicii există. *(2026-11-26: verificat prin crearea unei oportunități ca utilizator tehnic, apoi anulată; ștergerea lead-urilor și modificarea firmei sunt refuzate.)*
- [x] Utilizatorul tehnic are cheie API (scope `rpc`). *(2026-11-26: cheia „Switch Odoo MCP”, valabilă până la 26.12.2026. Testul `POST /json/2/crm.lead/create` a întors `[2]`: oportunitate în etapa „New”, fără responsabil, echipa Sales, sursa „Site web”, eticheta Odoo, creată de `site-web-api`.)*
- [x] Un formular trimis din site-ul local creează în mai puțin de 5 secunde o **oportunitate** în prima etapă a pipeline-ului, fără responsabil, cu nume, email, telefon, mesaj, sursa „Site web” și eticheta serviciului ales. *(Oportunitatea #3: etapa New, fără responsabil, Sales, Site web / Website, eticheta Odoo.)*
- [x] Fără serviciu ales, oportunitatea se creează fără etichetă. *(Acoperit de testul unitar „fără serviciu sau telefon”.)*
- [x] Formularul nu se poate trimite fără bifa de consimțământ, nici din browser, nici printr-un `POST` direct pe `/api/lead` (răspuns 400). *(Bifa e `required` în browser; `POST` fără `consent` sau cu `false` întoarce 400.)*
- [x] Momentul consimțământului e salvat în site (`consent_at`, `consent_text_version`) și apare în descrierea oportunității din Odoo.
- [x] Pagina „Politica de confidențialitate” există în RO / EN / RU și e legată din bifă și din footer. *(Text provizoriu: trebuie înlocuit cu textul juridic final înainte de publicare.)*
- [x] Job-ul `/api/cron/odoo-sync` răspunde 401 fără `CRON_SECRET` și, cu secretul corect, trimite lead-urile netrimise (max. 10 încercări per lead). *(Programul real pe Vercel rămâne de verificat la publicare.)*
- [x] Cu Odoo oprit (`docker compose stop odoo`), formularul răspunde tot „mulțumim”, lead-ul apare în `/admin` ca netrimis cu eroare, iar după pornirea Odoo și „Retrimite” apare în CRM. *(Eroarea salvată: „Odoo indisponibil (ECONNREFUSED)”; după repornire a devenit oportunitatea #5.)*
- [x] Retrimiterea unui lead deja trimis nu creează dublură în Odoo. *(Verificat și pentru „răspuns pierdut”: lead marcat netrimis în site deși exista în Odoo → regăsit după „Ref. site” ca #3, fără dublură.)*
- [x] Un formular cu honeypot completat nu creează nimic, nici în site, nici în Odoo.
- [x] Cheia API nu apare în codul din repo, în răspunsurile HTTP, în bundle-ul din browser sau în loguri. *(Verificat în fișierele git, răspunsul `/api/admin/leads`, `.next/static`, logul site-ului și logul Odoo.)*
- [x] Fără variabilele `ODOO_*`, site-ul funcționează ca acum. *(Lead salvat local, avertisment o singură dată în log.)*
- [x] Pentru logica de sincronizare există teste: mapare câmpuri, tratarea erorii, fără retrimitere când există `odoo_id`. *(`npm test` în site: 12 teste, toate trec.)*
- [x] `.gitignore` din `switch-digital-web` exclude `.env*`, `.next/`, `out/` și `.DS_Store`, iar fișierele de build urcate sunt scoase din git. *(81 de fișiere scoase din git, păstrate pe disc.)*

## Decizii (2026-11-26)
- **Q1. Consimțământ (Legea 195/2024):** da, bifă obligatorie + pagină de confidențialitate.
- **Q2. Serviciul dorit:** da, câmp opțional cu cele 5 opțiuni de mai sus, transformat în etichetă CRM.
- **Q3. Atribuire:** în echipa de vânzări, nerepartizat (fără responsabil).
- **Q4. Tip:** oportunitate direct în pipeline.
- **Q5. Retrimitere:** manual din `/admin` + automat la 15 minute (Vercel Cron).
- **Q6. Producție:** **decisă (2026-11-29):** Odoo 20 Community pe un server Oracle Cloud Always Free (ARM, 1 OCPU / 6 GB), cu Caddy pentru HTTPS și backup zilnic criptat pe Google Drive. Criteriu: cost minim (0 lei). Ghid: `docs/server-oracle.md`.
  Notă: Odoo Online nu e o variantă pe planurile gratuit și Standard, pentru că API-ul extern e inclus doar în planul Custom.

## Configurare Odoo `dev` (2026-11-26)
Valori pentru variabilele de mediu ale site-ului în dezvoltare locală (ID-urile diferă pe alte baze, deci se recitesc în producție):
- `ODOO_URL=http://localhost:8069`, `ODOO_DB=dev`, `ODOO_TEAM_ID=1` (echipa „Sales”, prima etapă „New”)
- sursa UTM „Site web” = 15; mediul „Website” = `utm.utm_medium_website`
- `ODOO_TAG_IDS` = `odoo:1, website:2, automation:3, consulting:4, other:5`
- utilizator tehnic: `site-web-api` (ID 6), grupuri: Utilizator intern + Vânzări / Utilizator: doar documentele proprii, fără parolă

## Rămas pentru publicare
- Textul juridic final al politicii de confidențialitate (inclusiv durata de păstrare).
- Găzduirea Odoo în producție (Q6) și configurarea acolo: utilizator tehnic, sursă, etichete, cheie API (decizie: fără expirare sau reînnoire la 90 de zile).
- Variabilele `ODOO_*` și `CRON_SECRET` în Vercel, plus verificarea frecvenței cron-ului pe planul Vercel folosit.
- Cheia de dezvoltare „Switch Odoo MCP” a fost afișată în clar în timpul testelor: de revocat și înlocuit; nu se folosește în producție.

## 10. Business (nu pentru implementare)
- Proiect intern. Estimare: <ore> · Mentenanță: verificarea API-ului JSON-2 la fiecare migrare de versiune Odoo.
