# Specificație: <nume soluție> – <client>

> Se completează în aplicația Claude (partea de business), apoi se salvează aici ca
> `docs/spec-<client>-<subiect>.md` și se predă către Claude Code pentru implementare.

## 1. Context
- **Client:** <nume, domeniu, nr. utilizatori Odoo>
- **Problema de azi:** <cum se face acum procesul, cu ce instrumente, unde se pierde timp sau apar erori>
- **Rezultat dorit:** <ce se schimbă concret pentru client, cu cifre dacă există>

## 2. Ce acoperă Odoo standard / OCA
- <aplicații standard folosite: Vânzări, Stoc, Contabilitate...>
- <module OCA folosite, dacă e cazul>
- **Ce rămâne de dezvoltat custom:** <lista scurtă>

## 3. Utilizatori și drepturi
| Rol | Ce vede | Ce poate modifica |
|---|---|---|
| <ex. Manager vânzări> | | |

## 4. Date (câmpuri noi / modele noi)
| Model | Câmp | Tip | Obligatoriu | Observații |
|---|---|---|---|---|
| | | | | |

## 5. Flux de lucru
1. <pasul 1: cine face ce>
2. <pasul 2>
- **Stări:** <ex. Ciornă → Aprobat → Finalizat>
- **Reguli și validări:** <ex. nu se poate aproba fără ...>

## 6. Ecrane și rapoarte
- <listă, formular, buton, raport PDF, export Excel...>

## 7. Integrări
- <bancă, e-Factura, site, alt sistem, fișiere de import>

## 8. În afara scopului
- <ce NU intră în această etapă>

## 9. Criterii de acceptare
- [ ] <verificare concretă, testabilă>
- [ ] <...>

## 10. Business (nu pentru implementare)
- Estimare: <ore> · Preț: <MDL> · Mentenanță/migrare la versiunea următoare: <condiții>
