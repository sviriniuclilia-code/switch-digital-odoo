# Model contract – persoană juridică (FICTIV, pentru test)

> **Model fictiv pentru test și demo Odoo.** Nu e un contract verificat juridic. Înainte de folosire reală, textul trebuie revizuit de juristul clientului.
>
> Câmpurile `{{ ... }}` se completează automat din comanda Odoo. Contractul se semnează electronic prin **mSign**, iar fișierul semnat se încarcă pe comandă, la „Contract semnat”.

---

## CONTRACT DE FURNIZARE ȘI MONTARE A MOBILIERULUI LA COMANDĂ
**nr. {{ comanda.numar }} din {{ comanda.data }}**

mun. Bălți

**Furnizorul:** SRL „Mobila Nord”, IDNO {{ firma.idno }}, sediul: {{ firma.adresa }}, IBAN {{ firma.iban }}, deschis la {{ firma.banca }}, reprezentată de {{ firma.director }}, director,

și

**Beneficiarul:** {{ client.denumire }}, IDNO {{ client.idno }}, sediul: {{ client.adresa }}, reprezentată de {{ client.reprezentant }}, persoană de contact: {{ client.persoana_contact }}, telefon {{ client.telefon }},

au încheiat prezentul contract:

### 1. Obiectul contractului
1.1. Furnizorul produce, livrează și montează mobilierul descris în **Anexa nr. 1** (oferta / specificația comenzii), la adresa: {{ comanda.adresa_apartament }}.

### 2. Prețul și modul de plată
2.1. Valoarea contractului este de **{{ comanda.total }} MDL**. Furnizorul nu este plătitor de TVA.
2.2. **Avans: 50% ({{ comanda.avans_50 }} MDL)**, prin transfer bancar, în baza facturii de avans emise prin sistemul **e-Factura**, în termen de {{ contract.zile_plata_avans }} zile lucrătoare de la semnare. Producția începe numai după încasarea avansului.
2.3. Restul de **{{ comanda.rest_dupa_avans }} MDL** se achită în baza facturii finale emise prin e-Factura, în termen de {{ contract.zile_plata_rest }} zile lucrătoare de la semnarea actului de predare-primire.

### 3. Termene
3.1. Termenul de producție este de **{{ comanda.zile_productie }} zile lucrătoare** de la încasarea avansului.
3.2. Data montajului se stabilește de comun acord cu persoana de contact a Beneficiarului.

### 4. Obligațiile părților
4.1. Furnizorul: produce mobilierul conform proiectului aprobat, îl livrează, îl montează și emite facturile prin e-Factura.
4.2. Beneficiarul: aprobă proiectul, asigură accesul în spațiu la data convenită, achită facturile la termen și desemnează o persoană pentru recepție.

### 5. Recepția și garanția
5.1. Recepția se face prin act de predare-primire semnat de reprezentanții părților.
5.2. Garanția este de **{{ firma.garantie_luni }} luni** de la data recepției, pentru utilizare normală.

### 6. Răspunderea părților
6.1. Penalitățile pentru întârzierea plății sau a livrării: **de completat de juristul clientului**.

### 7. Date cu caracter personal
7.1. Datele persoanelor de contact ale Beneficiarului se prelucrează doar pentru executarea contractului, conform Legii nr. 195/2024, într-un sistem găzduit pe un server din Uniunea Europeană.

### 8. Dispoziții finale
8.1. Contractul se semnează cu semnătură electronică prin serviciul mSign și intră în vigoare la data ultimei semnături.
8.2. Litigiile se soluționează pe cale amiabilă, iar în lipsa unui acord, de instanța competentă din Republica Moldova.

**Anexa nr. 1** – Oferta / specificația comenzii {{ comanda.numar }}.

| Furnizorul | Beneficiarul |
|---|---|
| SRL „Mobila Nord”, {{ firma.director }} | {{ client.denumire }}, {{ client.reprezentant }} |
| Semnat electronic (mSign) | Semnat electronic (mSign) |

---

### Valori implicite propuse pentru test

| Câmp | Valoare de test |
|---|---|
| `firma.garantie_luni` | 24 |
| `comanda.zile_productie` | 25 (bucătării), 20 (dulapuri) |
| `contract.zile_plata_avans` | 3 |
| `contract.zile_plata_rest` | 5 |
