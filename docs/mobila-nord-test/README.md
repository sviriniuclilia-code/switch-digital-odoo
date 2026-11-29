# Date de test – SRL „Mobila Nord” (FICTIV)

Pachet de date **inventate** pentru implementarea și testarea specificației `docs/spec-mobila-nord-etape-comenzi.md` (v4). Nu conține date reale: firma, persoanele, telefoanele, IDNO, IBAN, prețurile și semnăturile sunt fictive.

## Conținut

| Fișier | Ce este | Folosit pentru |
|---|---|---|
| `date-test-mobila-nord.xlsx` | Workbook cu foile Firma, Utilizatori, Produse, Clienți, Comenzi, Linii comenzi, Încasări, Verificare | Configurare, import, date demo, rezultate așteptate la teste |
| `contract-pf-mobila-nord.md` | Model contract persoană fizică (semnătură olografă) | Textul raportului PDF ofertă/contract pentru PF |
| `contract-pj-mobila-nord.md` | Model contract persoană juridică (mSign, e-Factura) + valori implicite de test | Textul raportului PDF pentru PJ |
| `fisiere/logo-mobila-nord.png` | Logo fictiv | Antetul documentelor |
| `fisiere/contract-Cxxx-semnat-SIMULAT.pdf` | „Scanări” simulate ale contractelor PF semnate olograf | Câmpul „Contract semnat” (R4) la import și teste |
| `fisiere/contract-C005/C009-semnat-mSign-SIMULAT.pdf` | Contracte PJ cu chenar de semnătură mSign **simulat** | Test de încărcare a fișierului mSign (formatul real mSign: de verificat) |
| `fisiere/confirmare-plata-C006/C008-SIMULAT.pdf` | Confirmări de plată bancară simulate | Încasări PF prin Bancă (R11) |

## Ce acoperă cele 12 comenzi

| Comandă | Etapă | Caz de test |
|---|---|---|
| C001 | Măsurare | Comandă nouă, fără dimensiuni |
| C002 | Proiect | Ofertă nesemnată → „Încasează” nu trebuie să apară |
| C003 | Producție | Avans 51% numerar cu bon |
| C004 | Producție | 20% achitat + excepție de avans aprobată (R5) |
| C005 | Producție | Client PJ, contract mSign, factură de avans 60% |
| C006 | Montaj | Rest 50% de încasat în teren de montator |
| C007 | Montaj | Achitat integral; rest încasat la atelier de Producție, primire confirmată |
| C008 | Finalizat | Transfer PF cu confirmare + numerar teren confirmat de vânzător |
| C009 | Finalizat | Client PJ, finalizat cu rest de 3 200 MDL (excepție R7) |
| C010 | Proiect | Confirmată, 50% → poate trece în Producție |
| C011 | Proiect | 20 000 MDL, achitat 9 999 MDL → trebuie blocată la Producție (R5) |
| C012 | Finalizat | Finalizată în 2024 → apare în „Finalizate de peste 2 ani” |

Utilizatorii de test: `victor.ceban@…` (Director, Manager), `elena.moraru@…` (Director de vânzări, Manager + Vânzări), `andrei.lupu@…` (Vânzător), `natalia.cojocaru@…` (Contabil), `sergiu.bodiu@…` (Montator), `mihai.rotaru@…` și `dumitru.popa@…` (Producție). Toți pe domeniul fictiv `mobilanord.example`. Parolele nu sunt în fișiere.

## Rezultate așteptate după import (foaia „Verificare”)

| Etapă | Comenzi | Rest de plată |
|---|---|---|
| Măsurare | 1 | 0 MDL |
| Proiect | 3 | 65 845 MDL |
| Producție | 3 | 93 300 MDL |
| Montaj | 2 | 20 480 MDL |
| Finalizat | 3 | 3 200 MDL |
| **Total** | **12** | **182 825 MDL** |

Foaia „Verificare” trebuie să arate 0 erori. Coloanele „Verificare reguli” din Comenzi și Încasări aplică regulile R3–R7, R11 și R12 din specificație. Dacă modificați datele și încălcați o regulă, apare „EROARE …”.

## Note
- Unitățile de măsură (`m`, `m²`, `km`, `Units`) sunt din datele standard Odoo. Numele exacte în Odoo 20: de verificat la import.
- Pozele de măsurare (R3) nu sunt incluse. Pentru test se încarcă manual câte o imagine pe comenzile C002–C012.
- Modelele de contract nu sunt verificate juridic. Sunt doar text de test pentru rapoartele PDF.
