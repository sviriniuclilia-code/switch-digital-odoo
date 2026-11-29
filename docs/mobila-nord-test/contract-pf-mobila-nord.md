# Model contract – persoană fizică (FICTIV, pentru test)

> **Model fictiv pentru test și demo Odoo.** Nu e un contract verificat juridic. Înainte de folosire reală, textul trebuie revizuit de juristul clientului (inclusiv drepturile consumatorului și Legea 195/2024 privind datele personale).
>
> Câmpurile `{{ ... }}` se completează automat din comanda Odoo în raportul PDF.

---

## CONTRACT DE VÂNZARE-CUMPĂRARE ȘI MONTARE A MOBILIERULUI LA COMANDĂ
**nr. {{ comanda.numar }} din {{ comanda.data }}**

mun. Bălți

**Vânzătorul:** SRL „Mobila Nord”, IDNO {{ firma.idno }}, sediul: {{ firma.adresa }}, IBAN {{ firma.iban }}, deschis la {{ firma.banca }}, reprezentată de {{ firma.director }}, director,

și

**Cumpărătorul:** {{ client.nume }}, telefon {{ client.telefon }}, adresa de montaj: {{ comanda.adresa_apartament }},

au încheiat prezentul contract:

### 1. Obiectul contractului
1.1. Vânzătorul se obligă să producă, să livreze și să monteze mobilierul descris în **Anexa nr. 1** (oferta / specificația comenzii), conform dimensiunilor măsurate la {{ comanda.data_masurare }} și proiectului aprobat de Cumpărător.
1.2. Cumpărătorul se obligă să achite prețul și să recepționeze mobilierul în condițiile prezentului contract.

### 2. Prețul și modul de plată
2.1. Prețul total este de **{{ comanda.total }} MDL**. Vânzătorul nu este plătitor de TVA.
2.2. **Avans: 50% din prețul total ({{ comanda.avans_50 }} MDL)**, achitat la semnarea contractului. Producția începe numai după încasarea avansului.
2.3. Restul de **{{ comanda.rest_dupa_avans }} MDL** se achită la finalizarea montajului, înainte de semnarea actului de predare-primire.
2.4. Plata se face în numerar, cu eliberarea bonului fiscal, sau prin transfer bancar în contul Vânzătorului. La transfer, Cumpărătorul păstrează confirmarea de plată.

### 3. Termene
3.1. Termenul de producție este de **{{ comanda.zile_productie }} zile lucrătoare** de la data încasării avansului.
3.2. Data montajului se stabilește de comun acord, telefonic, cu cel puțin 2 zile lucrătoare înainte.
3.3. Termenele se prelungesc corespunzător dacă avansul nu e achitat la timp, dacă proiectul se modifică la cererea Cumpărătorului sau dacă spațiul nu e pregătit pentru montaj.

### 4. Obligațiile părților
4.1. Vânzătorul: produce mobilierul conform proiectului, îl livrează și îl montează, curăță locul de montaj de deșeurile rezultate.
4.2. Cumpărătorul: asigură acces la spațiu la data convenită, spațiu liber de alte obiecte și pereți finisați. Comunică din timp țevile, cablurile și prizele ascunse în pereți.

### 5. Modificări
5.1. Orice modificare a dimensiunilor, materialelor sau culorilor după semnare se face doar printr-un act adițional semnat de ambele părți și poate schimba prețul și termenul.

### 6. Recepția și garanția
6.1. La finalizarea montajului, părțile semnează actul de predare-primire. Obiecțiile vizibile se notează în act.
6.2. Garanția pentru mobilier și montaj este de **{{ firma.garantie_luni }} luni** de la data recepției, pentru utilizare normală. Garanția nu acoperă deteriorările din umezeală excesivă, lovituri sau intervenții ale terților.

### 7. Rezilierea
7.1. Condițiile de reziliere și de restituire a avansului: **de completat de juristul clientului**, ținând cont de faptul că mobilierul se produce la comandă, după dimensiunile Cumpărătorului.

### 8. Date cu caracter personal
8.1. Vânzătorul prelucrează numele, telefonul, adresa și fotografiile spațiului de montaj ale Cumpărătorului doar pentru executarea contractului, conform Legii nr. 195/2024.
8.2. Datele sunt stocate într-un sistem informatic găzduit pe un server din Uniunea Europeană.
8.3. Fotografiile spațiului se păstrează **2 ani** de la finalizarea comenzii. Contractul și documentele contabile se păstrează conform legislației.
8.4. Cumpărătorul are dreptul de acces, rectificare și ștergere a datelor, în limitele legii, prin solicitare la {{ firma.email }}.

### 9. Dispoziții finale
9.1. Litigiile se soluționează pe cale amiabilă, iar în lipsa unui acord, de instanța competentă din Republica Moldova.
9.2. Contractul se încheie în 2 exemplare, câte unul pentru fiecare parte. Cumpărătorul semnează olograf. Vânzătorul păstrează o copie scanată a exemplarului semnat.

**Anexa nr. 1** – Oferta / specificația comenzii {{ comanda.numar }} (liniile ofertei din Odoo, cu cantități, unități și prețuri).

| Vânzătorul | Cumpărătorul |
|---|---|
| SRL „Mobila Nord”, {{ firma.director }} | {{ client.nume }} |
| Semnătura: ____________ | Semnătura: ____________ |
