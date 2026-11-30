# Specificație: Mobila Nord – etapele comenzilor de mobilă la comandă

| | |
|---|---|
| **Client** | SRL „Mobila Nord” (fictiv), Bălți |
| **Versiune Odoo** | 20.0 Community |
| **Sursa** | Call cu clientul 25.11.2026 + răspunsurile și clarificările clientului 29.11.2026 |
| **Etapă** | Etapa 1 (pornire în ianuarie 2027) |
| **Modul propus** | `mobila_nord_comenzi` (specific clientului) |
| **Stare** | Draft v4.11 – criterii de acceptare bifate după pașii 1–4, + tablou și import inițial (pasul 4), + foaia de montaj (pasul 3), + reestimare (foaia de montaj, varianta A redusă), + încasări (R11, R12, „Încasează”), + diferențele Odoo 20 (2.1), configurarea companiei, R13 (oferta refuzată, fără ocolire prin „Anulează” / „Transformă în ofertă”), client nou din comandă, R14 (fără factură PF); de validat final cu clientul |

---

## 1. Context

**Client și domeniu.** Producție și vânzare de mobilă la comandă (bucătării, dulapuri) pentru **persoane fizice și persoane juridice**. 18 angajați. În Odoo lucrează 7 utilizatori: 2 vânzări (unul este și Manager / director de vânzări), 1 contabil, 1 montator, 2 producție și directorul.

**Problema de azi.**
- Comenzile se notează în Excel și pe WhatsApp, fără un loc unic.
- Managerul nu știe în ce stadiu e fiecare comandă.
- Nu există o regulă impusă de sistem pentru avans: o comandă poate intra în producție fără bani încasați.
- Nu se vede rapid câte comenzi sunt în producție și ce sumă au clienții de achitat.
- Numerarul încasat în teren nu are o evidență a predării.

**Rezultat dorit.**
- Fiecare comandă trece prin etapele **Măsurare → Proiect → Producție → Montaj → Finalizat**, vizibile pe un singur ecran.
- Vânzătorul face măsurarea și încarcă pe comandă pozele și dimensiunile din apartament.
- Vânzătorul calculează prețul după măsurare. Pentru început se folosesc prețuri pe unitate de măsură (metru liniar, m², bucată).
- Contractul semnat (olograf pentru persoane fizice, prin mSign pentru persoane juridice) se scanează, inclusiv cu telefonul, și se păstrează pe comandă fără termen de ștergere.
- **Avansul se încasează doar după semnarea contractului.**
- O comandă **nu poate intra în Producție fără avans de cel puțin 50%** achitat, cu excepția cazurilor aprobate de director sau de directorul de vânzări.
- Încasările (numerar sau transfer) se înregistrează pe comandă. Montatorul și Producția pot încasa de la client în teren. Contabilitatea sau vânzările confirmă primirea numerarului din teren.
- Managerul vede în orice moment: numărul de comenzi pe fiecare etapă (în special în Producție) și suma totală neachitată.

**Situația fiscală (răspunsurile clientului).**
- Firma **nu este plătitoare de TVA** deocamdată.
- Persoane fizice:
  - încasare numerar: **bon fiscal** de la casa de marcat (probabil portabilă), cu numărul bonului obligatoriu în Odoo;
  - transfer: **confirmarea de plată** atașată la încasare;
  - nu se emite factură.
- Persoane juridice: **factură prin e-Factura**. Volumul e de aproximativ 5 facturi pe lună.

**Constrângeri.** Buget limitat, pornire în ianuarie, deci etapa 1 se limitează la ce e strict necesar.

---

## 2. Ce acoperă Odoo standard / OCA + ce rămâne custom

| Nevoie | Soluție | Tip |
|---|---|---|
| Clienți persoane fizice (nume, telefon, adresa apartamentului) | Aplicația **Contacte** (`contacts`, dependență a modulului) + adresa de livrare pe comandă (`partner_shipping_id`), etichetată „Adresa apartamentului”. Setarea „Adrese client” (în v20 la **Facturare → Setări**) e activată automat de modul (vezi 2.1) | Standard + redenumire etichetă |
| Clienți persoane juridice (denumire, IDNO, adresă juridică, persoană de contact) | **Contacte** + câmp nou „Tip client” (PF/PJ). IDNO în câmpul standard `vat`, etichetat „IDNO” (vezi 2.1) | Standard + **Custom** (Tip client) |
| Comanda, oferta, prețul | **Vânzări** (`sale.order`), în **MDL** (moneda companiei, setată de modul, vezi 2.1) | Standard |
| Oferta refuzată de client (R13) | Anularea standard (`state = cancel`) + motiv din listă, notă, dată și autor | **Custom** (model `mobila_nord.motiv_refuz` + asistent) |
| Preț pe unitate de măsură | Produse cu **unitate de măsură** (metru liniar, m², bucată) și preț pe unitate. Vânzătorul introduce cantitățile din măsurători | Standard (configurare) |
| Contract tipărit pentru semnare | Raportul standard de ofertă/comandă, în română, cu blocul de condiții | Standard |
| Contract semnat (olograf scanat / mSign) | Câmp nou pentru fișierele de contract semnat. Încărcarea de pe telefon deschide camera sau galeria. **Setarea „Semnătură online” din Vânzări e dezactivată de modul la instalare** (în Odoo e implicit activă), ca să nu existe două circuite de semnare. *Odoo Sign este Enterprise și nu se folosește* | **Custom** (câmp + validare) |
| Încasări numerar / transfer | **Facturare** (Invoicing): plăți client (`account.payment`) în jurnalele Numerar și Bancă, moneda MDL | Standard |
| Legarea încasării de comandă (și fără factură, pentru PF) | Câmp nou „Comandă” pe plată + asistent „Încasează” pe comandă | **Custom** |
| Nr. bon fiscal / confirmare de plată pe încasarea de la PF | Câmpuri noi pe plată | **Custom** |
| Confirmarea primirii numerarului din teren | Câmpuri noi pe plată + buton „Confirmă primirea” + listă „Numerar teren de primit” | **Custom** |
| Facturi PJ | **Facturare**: factură din comandă (inclusiv factură de avans, dacă se cere), fără TVA cât timp firma nu e plătitoare. **Comenzile PF nu se facturează** (R14) | Standard + **Custom** (blocare PF). `l10n_md` **nu există** în Odoo 20: plan de conturi generic; taxele lui se arhivează de modul (vezi 2.1) |
| Client nou creat din comandă | Câmpul „Client” fără creare rapidă; un nume nou deschide fereastra „Client nou” (Nume, Tip client, Telefon, adresa, IDNO la PJ) | **Custom** (vedere + verificare pe server) |
| Etape Măsurare → … → Finalizat | Câmp nou „Etapă” pe comandă + kanban pe etape | **Custom** |
| Poze și dimensiuni la Măsurare | Câmpuri noi pe comandă | **Custom** |
| Blocare Producție fără 50% achitat + excepție aprobată de Manager | Validare la schimbarea etapei (și la drag-and-drop) + buton „Aprobă excepția de avans”, cu motiv | **Custom** |
| Achitat / rest de plată pe comandă | Câmpuri calculate și stocate din încasările legate de comandă | **Custom** |
| Foaia de montaj pentru teren | Vedere restrânsă + raport PDF „Foaie de montaj” | **Custom** |
| Tablou „comenzi pe etape + sumă neachitată” | Vederi standard kanban / listă / pivot / grafic pe câmpurile custom. *Tablourile Spreadsheet sunt Enterprise* | Standard (vederi) + Custom (câmpuri) |
| Activitate automată pentru responsabil la intrarea în etapă | **Reguli de automatizare** (`base_automation`, Community LGPL-3 în Odoo 20, verificat), livrate ca date ale modulului cu `noupdate="1"` | Standard |
| Import comenzi în curs din Excel | Import standard Odoo | Standard |
| e-Factura pentru facturi PJ | Manual: factura se emite în Odoo, iar contabilul o introduce în e-Factura (vezi 7.3) | Fără dezvoltare în etapa 1 |

**OCA.** Un modul OCA de etape pe `sale.order` ar putea acoperi etapele, dar nu am confirmat că există pe 20.0 (**de verificat portarea pe 20.0**). Logica de avans, încasările din teren și foaia de montaj rămân custom oricum. Recomandarea pentru etapa 1 este un singur modul custom, `mobila_nord_comenzi`.

### 2.1 Diferențe Odoo 20 (verificate în containerul `odoo:20`, versiunea 20.0-20261123, 29.11.2026)

| Punct | Ce am găsit în Odoo 20 | Decizie |
|---|---|---|
| `company_registry` | Nu mai există. Identificatorii suplimentari sunt în `additional_identifiers` (JSON), fără intrare pentru Moldova | **IDNO în câmpul standard `vat`**, etichetat „IDNO” (și `vat_label` = „IDNO” pentru țara Moldova). Pentru Moldova nu există validare de format TVA (nici modul `stdnum`), iar VIES e doar în modulul opțional `l10n_eu_account_vies`, neinstalat: un IDNO de 13 cifre se salvează neschimbat |
| Persoană / Companie | Comutatorul a dispărut. `is_company` se calculează automat: contact principal cu `vat` completat | Câmp nou **„Tip client”** (PF/PJ) pe `res.partner`, obligatoriu pe contactul principal; persoanele de contact ale unei firme îl moștenesc. `is_company` = „Tip client” == PJ pe contactul principal (suprascriere minimă) |
| Cod TVA al clienților PJ | – | Dacă pe viitor e nevoie de codul TVA al clienților PJ plătitori, devine un **câmp separat** de IDNO |
| `l10n_md` | Nu există (doar `l10n_ro`, `l10n_ua`) | Plan de conturi generic + configurare manuală |
| `base_automation` | Prezent, licență LGPL-3 (Community) | Activitățile automate se livrează ca reguli `noupdate="1"` |
| Stările `account.payment` | `draft`, `paid`, `reconciled`, `canceled`, `rejected` (nu mai există `in_process`) | „Achitat” numără **`paid` și `reconciled`**, la încasări și la restituiri. `draft`, `canceled`, `rejected` nu se numără |
| `phone` / `mobile` | Pe `res.partner` există doar `phone` | R10 verifică `phone` (al contactului sau al firmei lui) |
| Istoric câmpuri (tracking) | Nucleul `mail` scrie modificările câmpurilor urmărite direct în mesajul din istoric (șablonul `mail.mail_tracking_template`). Modulul separat `mail_tracking` (Odoo S.A.) doar le stochează și structurat, în `mail.tracking.value` | R9 se bazează pe `mail`; **`mail_tracking` nu se folosește** |
| Drepturi | `ir.access.csv` unește drepturile și regulile pe înregistrare: rândurile cu grup dau permisiuni, cele fără grup restricționează | Folosit pentru rolurile din secțiunea 3 |
| Adrese client | Opțiunea nu mai e în Vânzări → Setări, ci în **Facturare → Setări → „Adrese client”** (grupul `account.group_delivery_invoice_address`). Fără ea, `partner_shipping_id` nu apare pe comandă | Modulul o activează la instalare/actualizare (echivalentul setării, pentru toți utilizatorii interni) |
| Moneda companiei | `odoo db init --country MD` pune MDL, dar la instalarea Facturării planul generic (`generic_coa`) setează **țara fiscală US și moneda USD**. Fără liste de prețuri, comenzile iau moneda companiei, deci „$” | Modulul setează țara fiscală MD, moneda MDL (doar dacă nu există încă înregistrări contabile) și MDL pe listele de prețuri. Rulează la instalare, la actualizarea la 20.0.1.1.0 și ca script (`hooks.configureaza_compania`) pe baza reală |
| Semnătură online | `portal_confirmation_sign` e implicit **activ** pe companie și se copiază pe fiecare ofertă (`require_signature`) | Modulul o dezactivează pe companie și pe ofertele deschise |
| Utilizatori „light” | Rolurile au două niveluri: „light” și „regular”. Orice grup ne-light dă automat `base.group_user_regular`, deci meniul Contacte, Calendar etc. Orice utilizator intern are, în plus, citire pe toți partenerii | Grupurile Producție și Montator sunt declarate **light**, iar o restricție pe `res.partner` le lasă doar partenerii interni (colegii, compania). Datele clientului le văd doar pe foaia de montaj (pasul 3) |
| Parametri de sistem | `ir.config_parameter` folosește `get_int` / `set_int` (nu mai există `get_param`) | Folosit pentru setarea „Refuzate de peste X luni” |
| Taxe | Planul generic creează taxe **US** (15% și 0% Exports/Imports), cu 15% implicit pe companie și pe produsele noi. Cu țara fiscală MD, taxele US sunt incompatibile cu poziția fiscală: „Creează factura” dă eroare | Modulul scoate taxele implicite ale companiei, arhivează taxele generice și le scoate de pe produse și de pe liniile comenzilor nefacturate (la instalare, la actualizarea la 20.0.1.2.0 și ca script) |
| Creare contacte | Grupul Vânzări nu mai implică „Creare contacte” (`base.group_partner_manager`): un vânzător nu poate crea clienți | Modulul face grupul Vânzări să implice „Creare contacte” (legătura se scoate la dezinstalare). Producția și Montatorul nu îl primesc |
| Încasări în Community | La postare, plata trece direct în `paid` și creează nota contabilă (cont „outstanding”), deci cere drepturi de contabilitate. Cine nu are Facturare nu poate posta | Asistentul „Încasează” creează și postează încasarea cu `sudo`, după ce verifică dreptul pe comandă. `sudo` păstrează utilizatorul: „Încasat de”, `create_uid` și autorul din istoric rămân utilizatorul real. R11 se verifică pe server la postare, pe orice cale |
| Jurnale de numerar | Planul generic creează doar jurnalul **Bancă** (fără jurnal de numerar) | Modulul creează **Numerar – oficiu** (`NUMO`) și **Numerar – teren** (`NUMT`, marcat „Numerar – teren”), la instalare, la actualizarea la 20.0.2.0.0 și ca script |
| Meniul „Aplicații” | Modulul standard `base_install_request` (instalat automat cu `mail`) face meniul „Aplicații” vizibil tuturor utilizatorilor interni „regular” (Vânzări, Contabil), ca să poată *cere* instalarea unui modul. Nu pot instala | Modulul restrânge meniul la **Administrator** (`base.group_system`); la dezinstalare revine la regula standard |
| Acces la fișiere | Accesul la un `ir.attachment` legat de o înregistrare urmează accesul la acea înregistrare (`res_access_read`) | Producția și Montatorul citesc **doar** pozele de măsurare, fișierele de proiect și pozele de montaj ale comenzilor a căror foaie de montaj o văd. Contractul semnat, confirmările de plată și atașamentele din istoricul comenzii rămân inaccesibile |
| Creare rapidă pe Many2one | Un nume nou scris în „Client” crea un contact gol (fără telefon, fără Tip client), deci comanda nu se putea salva (R10) | Creare rapidă dezactivată; fereastra „Client nou” (vezi 6) |

**De ce încasările se leagă direct de comandă și nu doar de factură.** Pentru persoanele fizice nu există factură în Odoo (documentul fiscal e bonul de la casa de marcat). Avansul trebuie totuși să apară pe comandă ca să funcționeze regula de 50%. Așa că fiecare încasare, de la PF sau PJ, se leagă de comandă, iar „Achitat” se calculează din încasări. La PJ, încasarea se poate lega în plus de factură, ca de obicei.

---

## 3. Utilizatori și drepturi

**7 utilizatori:** 2 Vânzări (unul dintre ei este Manager / director de vânzări), 1 Contabil, 1 Montator, 2 Producție, 1 Director. În Community nu se plătește licență per utilizator, deci contul separat al directorului nu adaugă cost de licență.

| Rol | Cine | Ce vede | Ce poate modifica |
|---|---|---|---|
| **Manager** | Directorul de vânzări (unul dintre cei 2 vânzători) și Directorul | Toate comenzile, clienții, sumele, încasările, tabloul de comenzi | Tot ce poate Vânzări, plus: **aprobă excepția de la avansul de 50%** (cu motiv, R5, inclusiv pe comenzile proprii), mută o comandă **înapoi** cu o etapă, închide o comandă cu rest de plată (excepție cu motiv, R7), configurează etapele și procentul de avans |
| **Vânzări** | 2 vânzători (inclusiv Managerul) | Toate comenzile și clienții, sumele, încasările | Creează clienți și comenzi. **Face măsurarea**: dimensiuni și poze. Calculează prețul, tipărește contractul, încarcă contractul semnat, confirmă comanda, înregistrează încasări. **Confirmă primirea numerarului din teren** (R12). Mută comenzile doar înainte |
| **Contabil** | 1 | Comenzile, clienții, toate încasările și facturile | Emite facturi PJ și le introduce în e-Factura. Înregistrează transferuri, inclusiv confirmarea de plată PF. Corectează sau anulează încasări, verifică bonurile fiscale. **Confirmă primirea numerarului din teren** (R12). Nu mută comenzi între etape |
| **Producție** | 2 | Doar **foaia de montaj/producție** a comenzilor în Producție și Montaj: client, telefon, adresă, dimensiuni, poze, fișiere proiect, termene, **suma de încasat** (rest de plată). **Nu vede prețuri sau linii de ofertă** | Termenul de producție, montatorul, notele de producție. **Înregistrează o încasare de la client** prin „Încasează”. Mută comanda din Producție în Montaj |
| **Montator** | 1 | Doar **foaia de montaj** a comenzilor la care e desemnat, în etapa Montaj: client, telefon, adresă, dimensiuni, poze, fișiere proiect, **suma de încasat**. **Nu vede prețuri sau linii de ofertă** | Pozele și nota de montaj. **Înregistrează o încasare de la client** prin „Încasează”. Mută comanda din Montaj în Finalizat |

Note:
- Grupurile noi (Manager comenzi, Producție, Montator) se creează în `mobila_nord_comenzi`, cu reguli de acces pe înregistrare. Vânzări și Contabil folosesc grupurile standard Vânzări / Facturare, completate cu drepturile din tabel. Grupul Vânzări primește prin modul și „Creare contacte” (vezi 2.1).
- Directorul primește grupul Manager. Dacă nu lucrează zilnic cu comenzile, poate folosi doar tabloul și aprobarea excepțiilor.
- Montatorul și Producția **nu primesc acces la aplicația Facturare**. Încasează doar prin asistentul de pe comandă și nu pot modifica sau anula o încasare după ce au înregistrat-o.
- **Date personale (Legea 195/2024):** numele, telefonul și adresa clientului PF sunt văzute de Producție și Montator doar pe comenzile la care lucrează și doar în foaia de montaj.
- Producția și Montatorul sunt utilizatori **„light”** în Odoo 20: nu au meniul Contacte și nu pot citi contactele clienților nici prin alte căi (restricție pe `res.partner`, vezi 2.1), chiar dacă administratorul le dă din greșeală rolul „regular”.
- **Oferta refuzată (R13):** Vânzări și Manager o înregistrează; doar Managerul o redeschide și editează lista de motive.

---

## 4. Date

### 4.1 Model nou: `mobila_nord.etapa` (Etapă comandă)

| Model | Câmp | Tip | Obligatoriu | Observații |
|---|---|---|---|---|
| `mobila_nord.etapa` | `name` | Char (traductibil) | Da | Măsurare, Proiect, Producție, Montaj, Finalizat |
| | `sequence` | Integer | Da | Ordinea etapelor |
| | `cod` | Selection | Da | `masurare`, `proiect`, `productie`, `montaj`, `finalizat`. Logica se leagă de cod |
| | `procent_minim_achitat` | Float (0–100) | Nu | Procentul minim achitat pentru a **intra** în etapă. Implicit: **50** la Producție, **100** la Finalizat, 0 la celelalte |
| | `fold` | Boolean | Nu | Coloana Finalizat pliată în kanban |

Cele 5 etape se creează din datele modulului. Doar Managerul le poate modifica.

### 4.2 Câmpuri noi pe `sale.order` (Comandă)

| Model | Câmp | Tip | Obligatoriu | Observații |
|---|---|---|---|---|
| `sale.order` | `etapa_id` | Many2one → `mobila_nord.etapa` | Da | Implicit: Măsurare. Urmărit în istoric. Toate etapele apar în kanban, chiar goale |
| | `tip_mobila` | Selection | Da | Bucătărie / Dulap / Altele |
| | `tip_client` | Selection, din client | – | Persoană fizică / Persoană juridică, din câmpul „Tip client” al contactului principal (vezi 2.1) |
| | `masurator_id` | Many2one → `res.users` (grup Vânzări) | Da la ieșirea din Măsurare | Implicit: vânzătorul comenzii |
| | `data_masurare` | Datetime | Nu | |
| | `dimensiuni` | Text | Da la ieșirea din Măsurare | Text liber |
| | `poze_masurare_ids` | Many2many → `ir.attachment` | Minimum 1 la ieșirea din Măsurare | Încărcare de pe telefon (camera sau galeria) |
| | `fisiere_proiect_ids` | Many2many → `ir.attachment` | Nu | Schițe, randări, PDF |
| | `contract_semnat_ids` | Many2many → `ir.attachment` | Minimum 1 la confirmarea comenzii | Scanare contract olograf (PF) sau fișierul semnat din mSign (PJ). Imagini sau PDF, mai multe fișiere. **Se păstrează fără termen de ștergere** |
| | `termen_productie` | Date | Nu | |
| | `montator_id` | Many2one → `res.users` (grup Montator) | Da la intrarea în Montaj | |
| | `data_montaj` | Date | Nu | |
| | `poze_montaj_ids` | Many2many → `ir.attachment` | Nu | |
| | `nota_montaj` | Text | Nu | |
| | `exceptie_avans_aprobata` | Boolean | – | Setat doar prin butonul „Aprobă excepția de avans” (R5). Urmărit în istoric |
| | `exceptie_avans_motiv` | Text | Da dacă excepția e aprobată | |
| | `exceptie_avans_aprobat_de` | Many2one → `res.users` | – | Completat automat cu utilizatorul care aprobă |
| | `exceptie_avans_data` | Datetime | – | Completat automat |
| | `data_finalizare` | Date | Completat automat la intrarea în Finalizat | Data închiderii comenzii. Folosită și pentru filtrul de păstrare a pozelor (2 ani) |
| | `finalizat_cu_rest` | Boolean | – | Bifat automat când Managerul închide comanda cu rest (R7) |
| | `motiv_finalizare_cu_rest` | Text | Da dacă `finalizat_cu_rest` | |
| | `motiv_refuz_id` | Many2one → `mobila_nord.motiv_refuz` | Da la refuz (R13) | Setat doar prin asistentul „Ofertă refuzată”. Urmărit în istoric |
| | `nota_refuz` | Text | Da dacă motivul cere notă („Altul”) | |
| | `data_refuz` | Date | – | Completat automat la refuz. Folosit de filtrul „Refuzate de peste X luni” |
| | `refuzat_de` | Many2one → `res.users` | – | Completat automat cu utilizatorul care înregistrează refuzul |
| | `incasare_ids` | One2many → `account.payment` (`comanda_id`) | – | Încasările legate de comandă |
| | `suma_achitata` | Monetary (MDL), calculat, stocat | – | Suma încasărilor **postate** (stările `paid`, `reconciled`) legate de comandă (încasări de la client minus restituiri) |
| | `rest_de_plata` | Monetary (MDL), calculat, stocat | – | `amount_total` − `suma_achitata` |
| | `procent_achitat` | Float, calculat, stocat | – | `suma_achitata` / `amount_total` × 100; 0 dacă totalul e 0 |

### 4.3 Câmpuri noi pe `account.payment` (Încasare)

| Model | Câmp | Tip | Obligatoriu | Observații |
|---|---|---|---|---|
| `account.payment` | `comanda_id` | Many2one → `sale.order` | Da pentru încasările de la clienții cu comenzi de mobilă | Completat automat când încasarea se face din „Încasează” sau se înregistrează pe o factură legată de o singură comandă |
| | `nr_bon_fiscal` | Char | **Da** când clientul e PF și jurnalul e Numerar | Numărul bonului de la casa de marcat |
| | `confirmare_plata_ids` | Many2many → `ir.attachment` | **Da** când clientul e PF și jurnalul e Bancă | Confirmarea de plată a transferului (PDF sau captură) |
| | `incasat_de` | Many2one → `res.users` | – | Completat automat la creare cu utilizatorul real (și când asistentul lucrează cu `sudo`). Nu se poate modifica (doar la importul inițial) |
| | `primire_confirmata` | Boolean | – | Doar pentru jurnalul Numerar – teren. Fals la creare. Se schimbă doar cu butoanele R12 (sau la importul inițial de Administrator) |
| | `primire_confirmata_de` | Many2one → `res.users` | – | Completat automat la confirmare |
| | `primire_confirmata_data` | Datetime | – | Completat automat la confirmare |

### 4.4 Jurnale de încasare (configurare)

| Jurnal | Tip | Cine îl folosește |
|---|---|---|
| Numerar – oficiu | Numerar | Vânzări, Contabil |
| Numerar – teren | Numerar | Montator, Producție (și Vânzări la măsurare, dacă încasează pe loc după semnarea contractului). Necesită confirmarea primirii (R12) |

Jurnalele de numerar se creează automat de modul (vezi 2.1). Jurnalul de teren e marcat cu câmpul „Numerar – teren” (`account.journal.mobila_nord_teren`).
| Bancă | Bancă | Contabil (transferuri PF și PJ) |

### 4.6 Model nou: `mobila_nord.foaie_montaj` (Foaie de montaj, varianta A)

| Câmp | Tip | Observații |
|---|---|---|
| `comanda_id` | Many2one → `sale.order` | Obligatoriu, unic (1:1). Foaia se creează automat odată cu comanda (și prin migrare pentru comenzile existente) |
| `name`, `etapa_id`, `etapa_cod` | stocate, din comandă | Pentru regulile de acces și filtre |
| `termen_productie`, `montator_id`, `data_montaj`, `nota_montaj` | stocate, sincronizate cu comanda | Modificate pe foaie, se scriu pe comandă (istoricul comenzii arată utilizatorul real) |
| `client_nume`, `client_telefon`, `adresa_montaj`, `tip_mobila`, `dimensiuni`, `data_masurare`, `de_incasat`, `poze_masurare_ids`, `fisiere_proiect_ids` | calculate din comandă, doar afișare | **Fără prețuri și fără liniile ofertei** |
| `poze_montaj_ids` | din comandă, editabile | Pozele încărcate pe foaie se leagă și de comandă |

Acces: Producția – citire/modificare pe foile comenzilor în Producție și Montaj; Montatorul – pe foile comenzilor lui, în Montaj; Vânzări, Manager, Contabil – citire. Pe câmp: Producția modifică termenul, montatorul, data montajului, nota și pozele de montaj; Montatorul doar nota și pozele de montaj.

### 4.5 Model nou: `mobila_nord.motiv_refuz` (Motiv refuz ofertă)

| Model | Câmp | Tip | Obligatoriu | Observații |
|---|---|---|---|---|
| `mobila_nord.motiv_refuz` | `name` | Char (traductibil) | Da | |
| | `sequence` | Integer | Nu | Ordinea în listă |
| | `nota_obligatorie` | Boolean | Nu | Bifat la „Altul”: nota refuzului devine obligatorie |
| | `active` | Boolean | Nu | Motivele scoase din uz se arhivează |

Motive inițiale (date ale modulului, `noupdate`): Preț prea mare; Termen prea lung; A ales alt furnizor; S-a răzgândit / amână; Nu mai răspunde; Altul (notă obligatorie). Doar Managerul le poate modifica.

**Setare nouă:** „Oferte refuzate vechi după (luni)”, în Vânzări → Setări → Comenzi mobilă (parametrul `mobila_nord_comenzi.luni_refuz`), implicit **6** (de confirmat cu clientul).

Note pentru implementare:
- Câmpurile de plată de pe comandă trebuie să fie **stocate**, ca să poată fi însumate în kanban, liste și pivot. Se recalculează când o încasare legată de comandă e postată, anulată, readusă la ciornă sau i se schimbă comanda. Mecanismul îl alege implementarea.
- O încasare din teren intră în „Achitat” de la postare, nu de la confirmarea primirii. Confirmarea ține evidența banilor predați, nu a banilor plătiți de client.
- **Fără TVA** cât timp firma nu e plătitoare: produsele nu au taxă. La înregistrarea ca plătitor de TVA se configurează TVA-ul (configurare, nu dezvoltare).
- Interfața e în **română**, moneda **MDL**.
- **Date personale:** pozele din apartament pot surprinde persoane sau documente. Instrucțiunea pentru vânzători: se fotografiază doar pereții și spațiul de montaj. Politica clientului: pozele se păstrează **2 ani** de la `data_finalizare`. În etapa 1 ștergerea se face manual, pornind de la filtrul „Finalizate de peste 2 ani” (secțiunea 6). Ștergerea automată nu e obligatorie (secțiunea 8). Contractele semnate se păstrează **fără termen de ștergere**.
- Exemplele din teste și din date demo sunt fictive (ex.: „Client Exemplu”, „Firma Exemplu SRL”, telefon `+373 60 000 000`).

---

## 5. Flux de lucru

### 5.1 Pași

1. **Vânzări** creează clientul (PF: nume, telefon, adresa apartamentului; PJ: denumire, IDNO, persoană de contact, telefon) și comanda. Clientul nou se poate crea direct din comandă: se scrie numele în „Client” → „Creează și editează” → fereastra „Client nou”, fără a pierde comanda. Comanda pornește în **Măsurare**, cu vânzătorul ca măsurător.
2. **Vânzătorul măsoară:** completează dimensiunile, încarcă pozele și mută comanda în **Proiect**.
3. **Vânzătorul** pregătește proiectul și oferta, cu prețuri pe unitate de măsură.
4. **Contractul:** vânzătorul tipărește contractul din Odoo.
   - **PF:** clientul semnează pe hârtie. Vânzătorul scanează sau fotografiază contractul cu telefonul și îl încarcă la „Contract semnat”.
   - **PJ:** contractul se semnează pe **mSign** (în afara Odoo), iar fișierul semnat se încarcă la „Contract semnat”.
   - Vânzătorul confirmă comanda (butonul standard „Confirmă”).
5. **Avansul** (doar după confirmare, deci cu contract semnat):
   - **PF, numerar:** bon fiscal de la casa de marcat. Se înregistrează cu „Încasează”, cu numărul bonului.
   - **PF, transfer:** contabilul înregistrează încasarea în Bancă, cu confirmarea de plată atașată.
   - **PJ:** factură (de avans sau integrală), introdusă de contabil în e-Factura. Plata se înregistrează pe factură și se leagă automat de comandă.
6. Cu comanda confirmată și **cel puțin 50% achitat**, comanda se mută în **Producție**. Dacă avansul e sub 50%, comanda trece în Producție doar după ce **Managerul (directorul de vânzări) sau directorul aprobă excepția**, cu motiv. Se creează o activitate pentru Producție.
7. **Producția** stabilește termenul, desemnează montatorul și mută comanda în **Montaj**. Dacă clientul plătește la atelier, Producția poate încasa. Se creează o activitate pentru montator.
8. **Montatorul** deschide foaia de montaj pe telefon și face montajul. Dacă e cazul, încasează restul (PF: numerar cu bon fiscal de la casa de marcat portabilă). Încarcă pozele de montaj și mută comanda în **Finalizat**.
9. **Predarea numerarului:** cine a încasat în teren predă banii la contabilitate sau la vânzări. Acolo se confirmă primirea în Odoo („Confirmă primirea”).
10. La PJ, contabilul emite factura finală, dacă nu a fost emisă, și o introduce în e-Factura.

### 5.2 Stări

Etapa (`etapa_id`) e separată de starea standard a comenzii (`state`).

| Etapă | Stare standard așteptată |
|---|---|
| Măsurare, Proiect | Ofertă / Ofertă trimisă |
| Producție, Montaj, Finalizat | Comandă de vânzare (confirmată) |

Comenzile anulate nu apar în tabloul implicit (filtru implicit: fără anulate).

### 5.3 Reguli și validări

Toate regulile se aplică **pe server**, deci și la drag-and-drop în kanban, la import și la modificare în masă, nu doar la butoane.

- **R1 – Ordinea etapelor.** O comandă avansează doar la etapa imediat următoare.
- **R2 – Înapoi doar Managerul.** Mutarea la o etapă anterioară e permisă doar Managerului.
- **R3 – Ieșire din Măsurare.** Pentru Proiect: `masurator_id`, `dimensiuni` completate și cel puțin o poză.
- **R4 – Confirmare doar cu contract semnat.** Butonul „Confirmă” refuză comanda dacă `contract_semnat_ids` e gol.
- **R5 – Intrare în Producție.** Comanda trebuie să fie confirmată, cu total > 0 și `procent_achitat` ≥ `procent_minim_achitat` al etapei Producție (implicit 50%). Altfel, mutarea e refuzată cu mesajul: „Comanda nu poate intra în Producție: achitat X% din minim 50%. Mai trebuie încasat Y MDL sau aprobată o excepție.”
  - **Excepție aprobată:** pe o comandă confirmată sub 50% achitat, un utilizator cu rol de Manager (directorul de vânzări sau directorul) apasă „Aprobă excepția de avans” și completează motivul. Fără motiv, aprobarea e refuzată. După aprobare, comanda poate intra în Producție indiferent de procentul achitat, iar aprobarea apare în istoric (cine, când, motiv, procentul achitat la momentul aprobării). Managerul poate aproba și pe comenzile la care el e vânzător; aprobarea rămâne vizibilă în istoric și în filtru.
  - Doar rolul Manager vede și poate folosi butonul. Vânzătorul care nu e Manager nu poate aproba și nici nu poate bifa câmpul direct (nici prin import sau editare în masă).
  - Excepția nu modifică suma de încasat: restul de plată rămâne vizibil, iar comanda apare în filtrul „Producție cu excepție de avans”.
- **R6 – Intrare în Montaj.** `montator_id` completat. Montatorul (pe comandă și pe foaie, pe orice cale: formular, foaie, import, editare în masă) poate fi **doar un utilizator cu rolul Montator**; altfel eroare clară. Verificarea se face doar când câmpul se scrie, ca valorile vechi să nu blocheze salvarea altor câmpuri.
- **R7 – Intrare în Finalizat.** În mod normal cere `procent_achitat` ≥ 100% (rest 0). **Excepție:** Managerul poate finaliza cu rest de plată doar completând un motiv. Comanda se marchează „Finalizat cu rest”, iar motivul apare în istoric. Ceilalți utilizatori nu pot finaliza o comandă cu rest.
- **R8 – Restricții pe rol.** Fiecare rol face doar tranzițiile și modificările din secțiunea 3: Manager și Vânzări mută înainte orice etapă; **Producția** doar Producție → Montaj; **Montatorul** doar Montaj → Finalizat, pe comenzile lui; **Contabilul** nu mută comenzi. Producția și Montatorul mută comanda din foaia de montaj („Următoarea etapă”), cu R1, R6, R7 verificate pentru utilizatorul real.
- **Activități automate** (reguli `base_automation`, date `noupdate`): la intrarea în Producție, câte o activitate pe foaia de montaj pentru fiecare utilizator Producție; la intrarea în Montaj, o activitate pentru montatorul desemnat (cu data montajului ca termen). Fără dubluri. Activitățile au tipuri proprii („Producție: planificare”, „Montaj”). **La ieșirea din etapă** se marchează efectuate, cu mesaj în istoricul foii („Închisă automat: …”). Dacă montatorul se schimbă în Montaj, activitatea trece la noul montator.
- **După „Următoarea etapă” pe foaie**, dacă utilizatorul nu mai vede foaia (ex. Montatorul după Finalizat), revine la lista „Foi de montaj”, cu o notificare scurtă („Comanda S… a trecut în Finalizat.”), fără eroare de acces.
- **R9 – Istoric.** Fiecare schimbare de etapă, fiecare încasare și fiecare confirmare de primire apar în istoricul comenzii (cine, când, ce).
- **R10 – Date client obligatorii.** O comandă nu se poate salva dacă clientul nu are telefon (`phone`) sau „Tip client”. Mesajul spune ce lipsește și la ce client (ex. „La clientul „X” lipsesc: telefonul, „Tip client”…”) și cum se completează din câmpul „Client”. Un client creat din comandă (fereastra „Client nou”) nu se poate salva fără Tip client și Telefon (verificat și pe server). O factură către PJ nu se poate posta dacă clientul nu are IDNO (câmpul `vat`).
- **R14 – Fără factură pentru PF.** Comenzile persoanelor fizice nu se facturează în Odoo (documentul fiscal e bonul de la casa de marcat). Butoanele „Creează factura” nu apar pe comenzile PF, iar facturarea lor (normală sau de avans) e refuzată pe server. Comenzile PJ se facturează normal, fără TVA.
- **R11 – Încasare.** Asistentul „Încasează” de pe comandă și orice încasare legată de comandă respectă:
  - **doar pe comenzi confirmate** (cu contract semnat). Pe comenzile în Măsurare sau Proiect butonul nu apare, iar o încasare legată de o comandă neconfirmată e refuzată;
  - suma trebuie să fie > 0 și ≤ restul de plată;
  - client PF + jurnal Numerar: **numărul bonului fiscal e obligatoriu**;
  - client PF + jurnal Bancă: **confirmarea de plată atașată e obligatorie**;
  - Montatorul și Producția pot folosi doar jurnalul Numerar – teren. Vânzări poate alege Numerar – oficiu sau Numerar – teren;
  - după postare, doar Contabilul poate modifica sau anula încasarea. O corectură a Contabilului (sumă, comandă, jurnal) trece din nou prin aceste reguli;
  - o încasare de la un client cu comenzi confirmate cu rest de plată trebuie legată de comandă („Comandă” obligatoriu), iar clientul încasării trebuie să fie clientul comenzii. La plata pe factură, comanda se completează automat dacă facturile țin de o singură comandă (altfel se alege în fereastra de plată);
  - o restituire legată de comandă (doar Contabilul) nu poate depăși suma achitată;
  - fiecare încasare, restituire, anulare sau readucere la ciornă apare în istoricul comenzii și al încasării (R9), cu utilizatorul real.
- **R12 – Confirmarea primirii numerarului din teren.** Încasările din Numerar – teren apar ca „de primit” până când un utilizator Contabil sau Vânzări apasă „Confirmă primirea”.
  - Nimeni nu poate confirma o încasare înregistrată chiar de el.
  - Confirmarea nu se poate anula decât de Contabil, iar anularea apare în istoric.
  - Montatorul și Producția nu pot confirma primirea.
  - Câmpurile de confirmare nu se pot scrie direct (nici de Contabil, nici prin import), ci doar cu butoanele. Excepție: importul inițial de Administrator (încasări istorice „primite”).
- **R13 – Oferta refuzată de client.**
  - Butonul „Ofertă refuzată” apare doar dacă comanda e Ofertă / Ofertă trimisă și e în etapa Măsurare sau Proiect. Deschide un asistent cu **motiv obligatoriu** (din `mobila_nord.motiv_refuz`) și notă. La motivul „Altul”, nota e obligatorie.
  - Efect: anularea standard (`state = cancel`). **Etapa rămâne cea curentă.** Se completează `motiv_refuz_id`, `nota_refuz`, `data_refuz`, `refuzat_de`, iar refuzul (motiv, notă, etapă, autor) apare în istoric.
  - Cine: Vânzări și Manager. Producția și Montatorul nu pot refuza. Câmpurile de refuz nu se pot scrie direct (nici prin import).
  - Pe comenzile confirmate butonul nu apare, iar refuzul e **blocat pe server**. Rezilierea după semnarea contractului nu face parte din etapa 1.
  - **Redeschidere:** doar Managerul, cu „Redeschide oferta”. Comanda revine la Ofertă, în aceeași etapă. Motivul vechi rămâne în istoric, iar câmpurile de refuz se golesc.
  - Comenzile refuzate nu apar în kanbanul implicit (filtrul implicit „Fără anulate”) și nu se șterg automat.
  - **Butoanele standard nu ocolesc regula** (blocat pe server, la orice cale: buton, anulare în masă, scriere directă a stării):
    - „Anulează” standard nu apare. O ofertă (Ofertă / Ofertă trimisă) se anulează **doar** prin „Ofertă refuzată”; anularea directă e refuzată, cu trimitere la „Ofertă refuzată”.
    - O comandă **confirmată** nu poate fi anulată de Vânzări (mesaj: rezilierea după semnarea contractului nu face parte din etapa 1). **Doar Managerul** o poate anula, prin butonul „Anulează comanda”, cu **motiv obligatoriu** (ex. o greșeală); motivul, etapa și autorul apar în istoric. Etapa și încasările rămân neschimbate. Rezilierea propriu-zisă (restituiri, penalități) rămâne în afara etapei 1.
    - O comandă confirmată anulată de Manager și readusă la Ofertă („Transformă în ofertă”) **revine în etapa Proiect**, dacă era mai departe (Producție, Montaj, Finalizat). O ofertă stă doar în Măsurare sau Proiect (5.2), deci are din nou o cale de anulare („Ofertă refuzată”) sau poate fi reconfirmată. Mutarea apare în istoric. Fișierele (contract, poze) și încasările rămân.
    - „Transformă în ofertă” nu apare pe ofertele refuzate și e refuzat pe server pentru oricine (inclusiv Managerul): oferta refuzată revine doar prin „Redeschide oferta”. Pe o comandă confirmată anulată de Manager, „Transformă în ofertă” e doar pentru Manager.

---

## 6. Ecrane și rapoarte

1. **Meniu „Comenzi mobilă”** cu vederea implicită **kanban pe etape**:
   - card: număr comandă, client, tip client (PF/PJ), tip mobilă, responsabilul etapei, data relevantă (măsurare/montaj), rest de plată (Manager, Vânzări, Contabil) sau „De încasat” (Producție, Montator);
   - antetul fiecărei coloane: numărul de comenzi și **suma „Rest de plată”** (pentru Manager, Vânzări, Contabil);
   - marcaj pe card dacă `procent_achitat` < 50%, dacă lipsește contractul semnat sau dacă există excepție de avans.
2. **Vedere listă** cu: comandă, client, tip client, etapă, total, achitat, rest de plată, % achitat, termen producție, montator, cu totaluri la subsol și grupare pe etapă.
3. **Filtre salvate:** „În producție”, „Cu rest de plată”, „Confirmate fără avans 50%”, „Fără contract semnat”, „Producție cu excepție de avans”, „Finalizate cu rest”, „Finalizate de peste 2 ani” (pentru ștergerea manuală a pozelor), „Comenzile mele”, „Montaje săptămâna aceasta”.
4. **Pivot și grafic:** comenzi și rest de plată pe etapă, tip mobilă și tip client.
   - Implementare: acțiunea „Comenzi mobilă” are kanban, listă, pivot, grafic și formular. Titlul fiecărei coloane din kanban arată direct suma „Rest de plată”, iar Odoo adaugă după el numărul de comenzi, ex. „Producție · 93 300 MDL (3)” (numărul apare o singură dată, pe toate coloanele, inclusiv cele pliate). În listă, „% achitat” nu are total la subsol (media procentelor ar înșela); „Comenzile mele” e filtrul standard Odoo. Cardul arată responsabilul etapei (Măsurare/Proiect: măsurătorul; Producție și Finalizat: vânzătorul; Montaj: montatorul) și data relevantă (măsurare, termen, montaj, finalizare). Marcaje: „Sub 50% achitat” (doar comenzi confirmate), „Fără contract” (după Măsurare), „Excepție avans”, „Finalizat cu rest”.
   - Kanbanul și tabloul sunt pentru Manager, Vânzări și Contabil. Producția și Montatorul folosesc doar lista „Foi de montaj” (varianta A redusă).
5. **Formular comandă** (Manager, Vânzări, Contabil) cu file noi:
   - „Măsurare”, „Proiect”, „Contract” (fișiere semnate), „Producție și montaj”;
   - „Încasări”: lista încasărilor cu starea primirii pentru numerar teren, achitat, rest, %, butonul „Încasează”;
   - „Excepții”: aprobarea avansului și finalizarea cu rest, cu motive;
   - bara de etape în antet și butonul „Aprobă excepția de avans” (doar Manager).
6. **Foaia de montaj** (Producție, Montator) – vedere restrânsă, gândită pentru telefon, în aplicația separată „Foi de montaj” (doar listă și formular, fără kanban propriu). Biroul o deschide din comandă (butonul „Foaie de montaj”) sau din „Comenzi mobilă → Foi de montaj”:
   - conținut: client, telefon, adresa apartamentului, dimensiuni, poze măsurare, fișiere proiect, termen, notă, **De încasat: X MDL**;
   - butoane: „Încasează” și „Următoarea etapă”;
   - fără prețuri și fără linii de ofertă.
7. **Raport PDF „Foaie de montaj”** cu aceleași informații, pentru tipărire (tipărirea simplă a formularului). Fără prețuri. Suma de încasat apare doar dacă e > 0.
8. **Raport PDF ofertă/contract** în română, sume în MDL, fără TVA, cu condițiile comerciale (avans 50% la semnarea contractului, termene). Blocul „Condiții comerciale” se alege după tipul clientului (PF: numerar cu bon fiscal sau transfer; PJ: facturi e-Factura) și e păstrat în șablonul raportului, nu pe comandă. Procentul de avans vine din etapa Producție. Textul actual e modelul fictiv din `docs/mobila-nord-test/`; textul final îl dă clientul (revizuit de jurist).
9. **Lista „Numerar teren de primit”** pentru Contabil și Vânzări:
   - încasările din Numerar – teren neconfirmate, grupate pe utilizatorul care a încasat și pe zi, cu numărul bonului fiscal și comanda;
   - butonul „Confirmă primirea”, inclusiv pentru mai multe încasări selectate odată;
   - un filtru separat pentru încasările deja confirmate.
10. **Mobil:** foaia de montaj, încărcarea pozelor, a contractului scanat și a confirmării de plată, plus asistentul „Încasează” trebuie să funcționeze din browserul telefonului.
11. **Oferte refuzate (R13):**
    - pe formularul comenzii: butoanele „Ofertă refuzată” (Vânzări, Manager) și „Redeschide oferta” (Manager); motivul, nota, data și autorul refuzului în fila „Excepții”;
    - meniul „Comenzi mobilă → Oferte refuzate”: **pivot motiv × etapă** (și listă);
    - filtrele „Oferte refuzate” și „Refuzate de peste X luni” (X din setări, implicit 6), plus gruparea pe motiv;
    - „Comenzi mobilă → Configurare → Motive refuz” (Manager).
12. **Fereastra „Client nou”** (din câmpul „Client” al comenzii, fără creare rapidă): Nume, Tip client (obligatoriu), Telefon (obligatoriu), IDNO (doar la PJ), email, adresa. Salvarea creează clientul și îl pune pe comandă. Pe comenzile PF nu apar butoanele „Creează factura” (R14). Titlul ferestrei rămâne cel standard Odoo („Creează Client”); „Client nou” în titlu cere o mică extensie JavaScript a câmpului Many2one (opțional, ~1 oră).

---

## 7. Integrări

### 7.1 Contract semnat (fără integrare)
- **PF:** semnătură olografă pe contractul tipărit din Odoo, scanat sau fotografiat cu telefonul și încărcat pe comandă. Pentru contracte de mai multe pagini e recomandat un PDF dintr-o aplicație de scanare de pe telefon (ex. funcția de scanare din aplicația de fișiere a telefonului), dar se acceptă și mai multe poze.
- **PJ:** semnare pe **mSign**, în afara Odoo. Fișierul semnat se descarcă și se încarcă pe comandă. Formatul exact al fișierului descărcat din mSign: de verificat. O integrare automată Odoo ↔ mSign nu face parte din etapa 1.
- Semnătura online din Odoo rămâne dezactivată.

### 7.2 Casa de marcat (fără integrare)
- Bonurile fiscale pentru PF se emit de **casa de marcat** (probabil portabilă, pentru teren). Odoo **nu** comunică cu casa de marcat în etapa 1. Numărul bonului se înregistrează **obligatoriu** pe încasarea în numerar.
- Alegerea și înregistrarea casei de marcat sunt responsabilitatea clientului și a contabilului, nu fac parte din proiect. Dacă o singură casă portabilă e folosită și de montator, și de Producție, clientul stabilește cine o are la el în fiecare zi.

### 7.3 e-Factura (facturi PJ)
- Contabilul a confirmat că facturile către PJ se fac prin **e-Factura**.
- Volumul e de **aproximativ 5 facturi pe lună**, deci varianta recomandată e cea **manuală**: factura se emite în Odoo (pentru evidența comenzii și a plăților), iar contabilul o introduce în e-Factura. Câmp opțional pe factură pentru numărul/seria din e-Factura, ca să se poată face legătura (configurare sau câmp simplu în `mobila_nord_comenzi`).
- Integrarea prin API (`switch_digital_efactura`, refolosibil) **nu e justificată la volumul actual**. Se reevaluează dacă volumul de facturi PJ crește semnificativ. Dacă se face, varianta semi-automatizată (trimitere prin API, semnare manuală în e-Factura) e cea mai simplă. Utilizatorul API se creează de administratorul firmei în Cabinetul personal al contribuabilului, după procedura SFS actuală.

### 7.4 Import inițial din Excel
- Comenzile în curs se importă o singură dată la pornire, cu etapa curentă. Avansurile deja încasate se introduc ca încasări legate de comandă (cu data reală și, unde există, numărul bonului), ca să intre în calculul „Achitat”. Încasările istorice se importă ca „primire confirmată”. Fișierul-șablon de import îl pregătim noi, clientul îl completează.
- **Implementare:** asistentul „Comenzi mobilă → Configurare → Import inițial”, **doar pentru Administrator**. Primește un singur fișier Excel în formatul șablonului `static/import/sablon-import-initial-mobila-nord.xlsx` (foile Produse – opțional, doar produsele care lipsesc; Clienți; Comenzi; Linii comenzi; Încasări; Verificare – opțional). Comenzile păstrează numărul din fișier (ex. C003).
  - „Verifică fișierul” face tot importul și îl anulează, apoi arată comenzile și restul de plată pe etapă, comparate cu foaia „Verificare”. „Importă” salvează. Proba nu lasă nimic în tranzacție (nici notificările mesajelor create în probă).
  - Numele din fișier (jurnale, unități, etape) se găsesc în oricare limbă activă, indiferent de limba utilizatorului.
  - Totul sau nimic: la orice eroare (utilizator, produs, unitate, jurnal sau etapă inexistente, comandă deja importată) nu se creează nimic, iar mesajul listează erorile. Utilizatorii lipsă apar o singură dată.
  - Excepția de la reguli (R1–R7, documentele R11, R12) e doar pentru acest import. Sumele încasărilor se verifică în continuare (nu pot depăși restul).
  - Utilizatorii, jurnalele și etapele trebuie create înainte. Pozele de măsurare și contractele semnate se încarcă manual pe comenzi după import (filtrul „Fără contract semnat” le arată).
  - Unitatea „km” nu există în datele standard Odoo 20: importul o creează (1 km = 1 000 m). Altă unitate necunoscută oprește importul.

### 7.5 Găzduire și date personale
- Odoo Community pe un **server în UE** (VPS), cu backup zilnic al bazei de date și al atașamentelor.
- Transferul datelor clienților din Moldova pe un server din UE: de verificat condițiile din Legea 195/2024 și de menționat în informarea clienților (de ex. o clauză în contract).
- Pozele: 2 ani de la finalizare (politica clientului, ștergere manuală în etapa 1). Contractele semnate: fără termen de ștergere. Confirmările de plată se păstrează împreună cu încasarea, ca document justificativ.

---

## 8. În afara scopului (etapa 1)

- Integrarea automată cu e-Factura prin API (nejustificată la ~5 facturi PJ pe lună).
- Integrarea cu **mSign** și cu **casa de marcat**.
- **Calculator de preț** cu formule (preț calculat automat din dimensiuni, materiale, opțiuni). Etapa 1 folosește prețuri pe unitate de măsură, conform clientului.
- **Magazin online** (Website/eCommerce din Community, etapă ulterioară).
- Producție în Odoo (MRP): liste de materiale, consum, stocuri, achiziții.
- Contabilitate completă, salarizare, rapoarte fiscale, integrare cu banca.
- Registrul de casă și transferurile contabile dintre jurnalele de numerar. Etapa 1 ține doar confirmarea primirii pe încasare (R12).
- Integrare WhatsApp sau SMS automat.
- Planificare avansată a montajelor (calendar, rute).
- Configurarea TVA (se face la înregistrarea ca plătitor, ca serviciu separat).
- Interfață în rusă.
- Ștergerea automată a pozelor după 2 ani (nu e obligatorie; se poate adăuga ulterior ca acțiune programată).
- **Rezilierea** unei comenzi după semnarea contractului (refuzul R13 e doar pentru oferte).
- Ștergerea sau anonimizarea automată a ofertelor refuzate (filtrul „Refuzate de peste X luni” ajută la curățarea manuală).

---

## 9. Criterii de acceptare

> **Stare la 30.11.2026, după pașii 1–4** (branch `feat/mobila-nord-comenzi`): bifate criteriile acoperite de testele automate ale modulului (155 de teste, toate trec) și verificate manual de Lilia în `mobila_nord_dev`. Rămâne deschis criteriul marcat `[ ]` (vezi nota de la el). Testarea cu clientul (UAT) urmează.

### Etape și reguli
- [x] Când Vânzări creează o comandă nouă, atunci comanda are etapa „Măsurare”, iar măsurătorul implicit e vânzătorul.
- [x] Când se deschide meniul „Comenzi mobilă”, atunci apare kanbanul cu toate cele 5 coloane, inclusiv cele fără comenzi.
- [x] Când un utilizator încearcă să mute o comandă din Măsurare direct în Producție (buton sau drag-and-drop), atunci mutarea e refuzată (R1).
- [x] Când un vânzător fără rol de Manager încearcă să mute o comandă din Proiect înapoi în Măsurare, atunci mutarea e refuzată. Când o face Managerul, atunci reușește și apare în istoric (R2, R9).
- [x] Când o comandă în Măsurare nu are dimensiuni sau nicio poză, atunci nu poate trece în Proiect, iar mesajul spune ce lipsește (R3).
- [x] Când Vânzări apasă „Confirmă” pe o comandă fără contract semnat încărcat, atunci confirmarea e refuzată. După încărcarea unei poze a contractului de pe telefon, confirmarea reușește (R4).
- [x] Când o comandă confirmată de 20 000 MDL are încasat 9 999 MDL, atunci nu poate trece în Producție, iar mesajul arată „achitat 49,99% din minim 50%” și „mai trebuie încasat 1 MDL” (R5).
- [x] Când aceeași comandă are încasat 10 000 MDL, atunci poate trece în Producție (R5).
- [x] Când o comandă PJ are o factură de avans emisă dar neachitată, atunci nu poate trece în Producție (R5).
- [x] Când Managerul încearcă să mute în Producție o comandă sub 50% achitat **fără** excepție aprobată, atunci e refuzat și el (R5).
- [x] Când Managerul apasă „Aprobă excepția de avans” pe o comandă confirmată achitată 20%, fără motiv, atunci aprobarea e refuzată. Cu motiv, aprobarea reușește, iar istoricul arată cine, când, motivul și „achitat 20%” (R5, R9).
- [x] Când Directorul (cont separat, rol Manager) aprobă excepția de avans, atunci aprobarea reușește și istoricul îl arată pe Director ca aprobator (R5).
- [x] Când Managerul aprobă excepția pe o comandă la care el e vânzător, atunci aprobarea reușește și apare în filtrul „Producție cu excepție de avans” după mutare (R5).
- [x] Când o comandă are excepția de avans aprobată, atunci poate trece în Producție cu 20% achitat, apare în filtrul „Producție cu excepție de avans”, iar restul de plată rămâne neschimbat (R5).
- [x] Când un vânzător fără rol de Manager deschide o comandă sub 50%, atunci nu vede butonul „Aprobă excepția de avans”. Încercarea de a seta excepția prin import sau editare în masă e refuzată (R5).
- [x] Când regula R5 e încercată prin import sau modificare în masă, atunci se aplică la fel (R5).
- [x] Când o comandă fără montator e mutată din Producție în Montaj, atunci mutarea e refuzată (R6).
- [x] Când Montatorul încearcă să mute în Finalizat o comandă cu rest > 0, atunci e refuzat cu mesajul restului de încasat (R7).
- [x] Când Managerul mută în Finalizat o comandă cu rest > 0, atunci i se cere motivul. Fără motiv, mutarea e refuzată. Cu motiv, comanda apare ca „Finalizat cu rest”, iar motivul apare în istoric (R7).
- [x] Când o comandă cu rest 0 e mutată în Finalizat, atunci `data_finalizare` = data de azi (R7).
- [x] Când se salvează o comandă pentru un client fără telefon, atunci salvarea e refuzată. Când se postează o factură către o companie fără IDNO, atunci postarea e refuzată (R10).

### Încasări și calcul
- [x] Când o comandă e în Măsurare sau Proiect (neconfirmată), atunci butonul „Încasează” nu apare, iar o încasare legată de ea creată din Facturare e refuzată (R11).
- [x] Când Vânzări înregistrează cu „Încasează” 5 000 MDL numerar în Numerar – oficiu de la un client PF, cu numărul bonului, pe o comandă confirmată de 20 000 MDL, atunci comanda arată achitat 5 000, rest 15 000, 25%, iar încasarea apare în fila „Încasări” și în istoric (R9, R11).
- [x] Când se încearcă o încasare numerar de la un client PF fără număr de bon fiscal, atunci încasarea e refuzată (R11).
- [x] Când Contabilul înregistrează în Bancă un transfer de la un client PF fără confirmare de plată atașată, atunci încasarea e refuzată. Cu confirmarea atașată, reușește (R11).
- [x] Când se încearcă o încasare mai mare decât restul de plată sau egală cu 0, atunci e refuzată (R11).
- [x] Când Contabilul înregistrează plata pe o factură PJ legată de o singură comandă, atunci încasarea se leagă automat de comandă și „Achitat” crește.
- [x] Când Contabilul anulează sau readuce la ciornă o încasare, atunci „Achitat” și „Rest de plată” revin la valorile anterioare.
- [x] Când se înregistrează o restituire către client legată de comandă, atunci „Achitat” scade cu suma restituită.

### Predarea numerarului din teren
- [x] Când Montatorul înregistrează o încasare în Numerar – teren, atunci ea apare imediat în „Achitat” pe comandă și în lista „Numerar teren de primit”, cu starea „de primit” (R12).
- [x] Când Contabilul apasă „Confirmă primirea” pe această încasare, atunci starea devine „primit”, cu Contabilul și data în câmpurile de confirmare, iar istoricul comenzii arată confirmarea (R9, R12).
- [x] Când un vânzător confirmă primirea pentru trei încasări selectate odată, atunci toate trei devin „primit” (R12).
- [x] Când un vânzător a încasat el însuși în Numerar – teren și încearcă să-și confirme propria încasare, atunci confirmarea e refuzată (R12).
- [x] Când Montatorul sau Producția încearcă să confirme primirea, atunci nu au butonul, iar încercarea prin alte căi e refuzată (R12).
- [x] Când un vânzător încearcă să anuleze o confirmare de primire, atunci e refuzat. Când o face Contabilul, atunci reușește și apare în istoric (R12).

### Tablou
- [x] Când Managerul deschide kanbanul, atunci antetul coloanei „Producție” arată numărul de comenzi și suma restului de plată din coloană.
- [x] Când Managerul aplică filtrul „În producție” în listă, atunci vede numărul de comenzi și totalul „Rest de plată” la subsol.
- [x] Când se deschide pivotul, atunci se vede restul de plată pe etapă, tip mobilă și tip client.

### Roluri
- [x] **Manager:** când Managerul schimbă procentul minim al etapei Producție la 60%, atunci R5 folosește 60%. Niciun alt rol nu poate deschide configurarea etapelor.
- [x] **Director:** când Directorul se autentifică, atunci vede toate comenzile, tabloul și sumele și poate aproba excepții de avans și finalizări cu rest.
- [x] **Vânzări:** când un utilizator Vânzări creează un client PF și unul PJ, o comandă, face măsurarea (dimensiuni + poze), încarcă contractul, confirmă și încasează, atunci toate acțiunile reușesc. Un vânzător fără rol de Manager nu poate muta o comandă înapoi, nu poate finaliza cu rest și nu poate aproba excepția de avans.
- [x] **Contabil:** când Contabilul emite o factură PJ, înregistrează plata, confirmă primirea numerarului din teren și anulează o încasare greșită, atunci acțiunile reușesc. Nu poate muta comenzi între etape.
- [x] **Producție:** când un utilizator Producție se autentifică, atunci vede doar foaia de montaj a comenzilor în Producție și Montaj, cu „De încasat”, fără prețuri sau linii de ofertă. Poate seta termenul și montatorul, muta comanda în Montaj și încasa în Numerar – teren. Nu poate alege alt jurnal și nu are acces la meniul Facturare.
- [x] **Montator:** când Montatorul se autentifică, atunci vede doar foaia de montaj a comenzilor la care e desemnat, în etapa Montaj, cu „De încasat: X MDL”, fără prețuri sau linii de ofertă. Nu vede comenzile nedesemnate lui.
- [x] **Montator:** când Montatorul încasează de pe telefon 15 000 MDL numerar cu număr de bon, atunci încasarea se creează în Numerar – teren, restul devine 0 și poate muta comanda în Finalizat. Nu poate alege alt jurnal și nu poate modifica sau anula încasarea după înregistrare. Nu are acces la meniul Facturare.

### Contract, interfață
- [ ] Când Vânzări încarcă de pe telefon (cameră) 3 poze ale unui contract și un PDF din mSign, atunci toate fișierele apar la „Contract semnat” și pot fi deschise de Manager și Contabil.
  - *Deschis:* încărcarea mai multor fișiere e testată automat, dar nu și de pe un telefon real (cameră) și nici cu un fișier real descărcat din mSign (formatul mSign e încă de verificat, spec. 7.1). De verificat la UAT, pe telefonul vânzătorului.
- [x] Când se aplică filtrul „Finalizate de peste 2 ani”, atunci apar doar comenzile cu `data_finalizare` mai veche de 2 ani.
- [x] Când se generează PDF-ul ofertei/contractului, atunci e în română, sumele sunt în MDL, fără TVA, iar condiția de avans 50% la semnare apare.
- [x] Când se tipărește „Foaia de montaj”, atunci nu conține prețuri sau linii de ofertă.
- [x] Când utilizatorii lucrează în Odoo, atunci toate etichetele noi (etape, câmpuri, meniuri, mesaje de eroare) sunt în română.

### Oferta refuzată (R13)
- [x] Când Vânzări apasă „Ofertă refuzată” pe o ofertă în Proiect și alege „Preț prea mare”, atunci comanda devine Anulată, rămâne în etapa Proiect, iar motivul, nota, data, autorul și etapa apar în istoric.
- [x] Când se încearcă refuzul fără motiv, atunci e refuzat. Când motivul e „Altul” și nota lipsește, atunci e refuzat.
- [x] Când comanda e confirmată, atunci butonul „Ofertă refuzată” nu apare, iar refuzul încercat pe altă cale e blocat.
- [x] Când Producția sau Montatorul încearcă să refuze o ofertă, atunci sunt refuzați.
- [x] Când un vânzător încearcă să redeschidă o ofertă refuzată, atunci e refuzat. Când o face Managerul, atunci comanda revine la Ofertă în aceeași etapă, câmpurile de refuz se golesc, iar motivul vechi rămâne în istoric.
- [x] Când se deschide kanbanul implicit, atunci ofertele refuzate nu apar. În „Oferte refuzate”, pivotul arată numărul de refuzuri pe motiv și etapă.
- [x] Când se aplică „Refuzate de peste X luni”, atunci apar doar ofertele refuzate de mai mult de X luni (X din setări, implicit 6).
- [x] Când Vânzări (sau Managerul) apasă „Transformă în ofertă” pe o ofertă refuzată sau o apelează pe altă cale, atunci e refuzat, iar câmpurile de refuz rămân. Butonul nu apare pe ofertele refuzate. Doar „Redeschide oferta” (Manager) o readuce la Ofertă.
- [x] Când Vânzări încearcă să anuleze o comandă confirmată (Producție, cu încasări), atunci e refuzat cu mesaj clar. Când Managerul o anulează prin „Anulează comanda” fără motiv, atunci e refuzat; cu motiv, comanda devine Anulată, iar motivul și autorul apar în istoric.
- [x] Când pe o ofertă în Măsurare sau Proiect se încearcă anularea fără „Ofertă refuzată” (buton standard, anulare în masă, apel direct), atunci e refuzat, cu trimitere la „Ofertă refuzată”. Butonul standard „Anulează” nu apare.

### Configurare (Odoo 20)
- [x] Când Vânzări scrie un nume nou în „Client” pe o comandă, atunci nu se creează un contact gol, ci se deschide fereastra „Client nou”. Fără telefon sau fără Tip client, fereastra nu se salvează. Cu ele, clientul se pune pe comandă și comanda se salvează.
- [x] Când comanda e salvată pentru un client fără telefon sau fără Tip client, atunci mesajul spune ce lipsește și la ce client.
- [x] Când se creează o factură de avans și apoi factura finală pentru o comandă PJ cu IDNO, atunci ambele se postează în jurnalul de vânzări, în MDL, fără taxe.
- [x] Când comanda e a unui client PF, atunci butoanele „Creează factura” nu apar, iar facturarea încercată pe altă cale e refuzată (R14).
- [x] Când se deschide lista de taxe, atunci taxele generice (US) sunt arhivate, compania nu are taxe implicite, iar produsele noi nu primesc taxe.
- [x] Când se creează o comandă nouă în baza clientului, atunci moneda e MDL, iar „Adresa apartamentului” e vizibilă pentru Manager și Vânzări fără nicio setare manuală.
- [x] Când se deschide Vânzări → Setări, atunci „Semnătură online” e dezactivată, iar ofertele noi nu cer semnătură online.
- [x] Când Producția sau Montatorul se autentifică, atunci nu au meniul Contacte și nu pot citi contactele clienților.

### Import
- [x] Când se importă fișierul-șablon cu comenzile în curs și avansurile încasate, atunci fiecare comandă apare în etapa din fișier, cu „Achitat” și „Rest de plată” corecte, iar încasările istorice apar ca „primite”.

---

## 10. Business (nu pentru implementare)

### Estimare etapa 1 (ore)

| Componentă | Ore | Preț, MDL (300 MDL/oră) |
|---|---|---|
| Configurare: instalare pe server UE, română, MDL, fără TVA, clienți PF/PJ, produse cu unități de măsură și prețuri, jurnale de încasare, 7 utilizatori și drepturi, reguli de automatizare, PDF ofertă/contract, backup | 10–14 | 3 000–4 200 |
| Dezvoltare `mobila_nord_comenzi`: etape și reguli R1–R12, câmpuri comandă și încasare, asistent „Încasează”, bon fiscal / confirmare de plată, confirmarea primirii numerarului din teren, calcul achitat/rest, foaia de montaj (vedere + PDF), excepția de avans aprobată de Manager, excepția de finalizare cu rest, kanban/listă/pivot, grupuri și reguli de acces | 40–58 | 12 000–17 400 |
| Import comenzi în curs și avansuri din Excel | 4–8 | 1 200–2 400 |
| Teste: automate + testare cu clientul (UAT) | 10–14 | 3 000–4 200 |
| Instruire: sesiune vânzări + contabil + director, sesiune producție + montator pe telefon, ghid scurt în română | 6–8 | 1 800–2 400 |
| Buffer (~15%) | 11–15 | 3 300–4 500 |
| **Total etapa 1** | **81–117** | **24 300–35 100** |

**Modificări de scop după v4 (29.11.2026), acoperite din buffer:**

| Modificare | Ore | MDL (300 MDL/oră) |
|---|---|---|
| R13 – oferta refuzată (model motive, asistent, redeschidere, filtre, pivot, setare, teste) | 4–6 | 1 200–1 800 |
| Diferențe Odoo 20: „Tip client” + IDNO în `vat`, configurarea companiei (MDL, semnătură online, adrese client), Producție/Montator „light” | 2–4 | 600–1 200 |
| Client nou din comandă (fereastră, R10 clar), fără TVA (taxe generice), R14 (fără factură PF), „Creare contacte” pentru Vânzări | 2–3 | 600–900 |
| R13 – blocarea „Anulează” / „Transformă în ofertă”, „Anulează comanda” (Manager, cu motiv), teste | 1 | 300 |
| R13 – readucerea la Ofertă revine în Proiect; mesajul R13 înaintea erorii de facturi | 0,5 | 150 |
| **Total consumat din buffer** | **9,5–14,5** | **2 850–4 350** |

Bufferul disponibil scade de la 11–15 ore la **0–5,5 ore** (în combinația cea mai nefavorabilă, buffer 11 ore și consum 14,5 ore, bufferul se depășește cu până la 3,5 ore).

**Reestimare după pasul 2 (30.11.2026): foaia de montaj în varianta A cu scop redus** (decizia Liliei). Foaia e un model separat `mobila_nord.foaie_montaj`, 1:1 cu comanda. PDF-ul foii e o tipărire simplă a formularului, fără prețuri. Producția și Montatorul au doar listă, fără kanban propriu. Pozele de montaj se încarcă pe foaie, fără galerie. Accesul la atașamente (pozele de măsurare și fișierele de proiect, legate de comandă) rămâne complet, cu teste.

| Pasul 3 – dezvoltare (varianta A redusă) | Ore |
|---|---|
| Model foaie 1:1 (creare automată, migrare pentru comenzile existente), câmpuri fără prețuri citite cu sudo, termen/montator/notă/poze montaj editabile cu verificări | 4–6 |
| Acces: reguli pe foaie (Producția: Producție și Montaj; Montatorul: comenzile lui în Montaj), acces la atașamentele comenzii prin foaie, teste | 5–7 |
| „Următoarea etapă” și „Încasează” pe foaie (R1, R6, R7, R8, Numerar – teren, utilizatorul real), teste | 3–5 |
| Ecrane pentru telefon: formular și listă (fără kanban propriu), „De încasat” | 2–3 |
| PDF „Foaie de montaj” (tipărirea formularului) | 1 |
| Roluri: Director, Contabil, meniul „Aplicații” doar pentru Administrator | 1–2 |
| **Total pasul 3 (dezvoltare)** | **16–24** |

Reguli de automatizare (activități) și PDF ofertă/contract PF/PJ: rămân în „Configurare” (10–14 ore).

| Dezvoltare reestimată (echivalent estimat, fără pontaj) | Ore |
|---|---|
| Pasul 1 – etape, R1–R10, excepții, roluri de bază (fără modificările de scop de mai sus) | 16–20 |
| Pasul 2 – încasări, R11, R12, „Încasează” | 10–14 |
| Pasul 3 – foaia de montaj, varianta A redusă | 16–24 |
| Pasul 4 – tablou, filtre, import | 6–9 |
| **Total dezvoltare** | **48–67** (estimat inițial 40–58) |

| Total etapa 1 reestimat | Ore | MDL (300 MDL/oră) |
|---|---|---|
| Fără buffer, cu dezvoltarea reestimată (10–14 + 48–67 + 4–8 + 10–14 + 6–8) | 78–111 | 23 400–33 300 |
| Modificări de scop (tabelul de mai sus) | 9,5–14,5 | 2 850–4 350 |
| **Total etapa 1 reestimat** | **87,5–125,5** | **26 250–37 650** |
| Ofertat (cu buffer) | 81–117 | 24 300–35 100 |

- **Scenariul optimist:** 87,5 ore (26 250 MDL), sub maximul ofertat; restul de buffer acoperă diferența.
- **Scenariul pesimist:** **125,5 ore (37 650 MDL)**, adică **8,5 ore (2 550 MDL) peste maximul ofertat** de 117 ore (35 100 MDL). Bufferul e consumat integral.
- **Decizia de preț (din buffer, ofertă suplimentară sau plafon) aparține Liliei.**

**Opțional / etape următoare:**
- e-Factura API semi-automatizat: preliminar 24–40 ore (7 200–12 000 MDL), doar dacă volumul de facturi PJ crește.
- Calculator de preț din formule: de estimat dacă clientul îl cere ulterior.
- Ștergerea automată a pozelor după 2 ani: câteva ore.
- Configurarea TVA la înregistrarea ca plătitor: câteva ore de configurare, ofertă separată.

### Preț
- Tarif orar Switch Digital: **300 MDL/oră** (stabilit de Lilia, 29.11.2026).
- **Etapa 1: 24 300–35 100 MDL** (81–117 ore, buffer inclus). Fără buffer: 21 000–30 600 MDL.
- Variante de ofertă:
  - preț fix pe etapa 1, în jurul mijlocului intervalului (~29 700 MDL);
  - facturare pe ore reale, cu plafon de 35 100 MDL.
- Modul de plată către Switch Digital (de exemplu avans la start și restul la lansare) și TVA-ul Switch Digital, dacă e cazul: de stabilit de Lilia în oferta comercială.
- Costuri separate pentru client: server în UE și backup, casa de marcat (cumpărare, înregistrare, deservire), eventual mSign.

### Mentenanță și migrare
- Modulul `mobila_nord_comenzi` trebuie migrat la fiecare versiune nouă de Odoo la care trece clientul.
- **De decis de Lilia și de scris în contract:** cine plătește migrarea (abonament de mentenanță care o include sau facturare separată) și cât timp e acoperită versiunea 20.0.
- Garanție pentru defecte după lansare: perioadă de stabilit în contract.

### Planificare
- Pornire în ianuarie: specificația v4 trebuie validată în prima jumătate a lui decembrie. Casa de marcat trebuie să fie disponibilă înainte de instruirea montatorului și a producției.

---

## De primit de la client înainte de implementare

Toate întrebările de business au primit răspuns (29.11.2026).

**Date de test:** pentru implementare și teste se folosește pachetul fictiv din `docs/mobila-nord-test/` (vezi `README.md` acolo). Conține:
- workbook-ul `date-test-mobila-nord.xlsx` cu firmă, 7 utilizatori, produse cu prețuri pe unitate, clienți PF/PJ, 12 comenzi în toate etapele, încasări și rezultatele așteptate;
- modelele de contract PF și PJ;
- logoul;
- PDF-uri simulate de contract semnat (inclusiv mSign) și de confirmare de plată.

Testele automate și datele demo se construiesc din acest pachet. La pornirea reală, datele de mai jos le înlocuiesc pe cele fictive.

Pentru configurarea reală și pornire mai avem nevoie de:

1. **Lista de produse și prețuri pe unitate** (ex. corp bucătărie jos – lei/metru liniar, blat – lei/m², dulap – lei/m² de față), cu unitatea de măsură pentru fiecare.
2. **Textul contractului și al condițiilor comerciale** pentru PF și PJ (avans 50% la semnare, termene, garanție), ca să-l punem în PDF.
3. **Datele de cont pentru cei 7 utilizatori** (nume și email de autentificare) și cine dintre vânzători e Managerul.
4. **Fișierul Excel cu comenzile în curs** și avansurile deja încasate, completat pe șablonul nostru.
5. **Datele firmei pentru documente** (denumire, IDNO, adresă, cont bancar, logo). Le introducem direct în Odoo, nu în specificație.
6. **Formatul fișierului semnat din mSign**, un exemplu de test, ca să verificăm că se încarcă și se deschide corect.
