"""Import inițial (spec. 7.4): comenzile în curs și încasările istorice dintr-un singur fișier Excel,
în formatul șablonului `static/import/sablon-import-initial-mobila-nord.xlsx`
(foile Produse – opțional, Clienți, Comenzi, Linii comenzi, Încasări, Verificare – opțional).

Doar Administratorul. Totul rulează cu indicatorul de import inițial (excepția de la R1–R7, R11
pentru documente, R12) și într-o singură tranzacție: la orice eroare nu se creează nimic.
„Verifică fișierul” face tot importul și îl anulează (savepoint), ca să arate rezultatul înainte."""

import base64
import copy
import io
import re
from collections import defaultdict
from datetime import date, datetime

from markupsafe import Markup, escape

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.tools import CTX_IMPORT_INITIAL, GROUP_ADMIN, fmt_ro

SABLON = "/mobila_nord_comenzi/static/import/sablon-import-initial-mobila-nord.xlsx"

# Unități care nu există în datele standard Odoo 20 și se pot crea sigur (față de o unitate de referință)
UNITATI_CUNOSCUTE = {"km": ("m", 1000.0)}


class _Anulat(Exception):
    """Folosită pentru a anula importul de probă (savepoint) după ce s-a calculat rezultatul."""


def _text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _data(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    return False


def _da(value):
    return _text(value).lower() in ("da", "yes", "true", "1", "x")


class ImportInitialWizard(models.TransientModel):
    _name = "mobila_nord.import.initial.wizard"
    _description = "Import inițial comenzi și încasări"

    fisier = fields.Binary(string="Fișier Excel (.xlsx)", required=True)
    nume_fisier = fields.Char(string="Nume fișier")
    rezultat = fields.Html(string="Rezultat", readonly=True, sanitize=False)
    importat = fields.Boolean(readonly=True)

    # ------------------------------------------------------------ acțiuni
    def _verifica_drept(self):
        if not self.env.user.has_group(GROUP_ADMIN):
            raise AccessError(_("Importul inițial îl face doar Administratorul."))

    def action_verifica(self):
        self.ensure_one()
        self._verifica_drept()
        # Proba rulează într-un savepoint anulat la final. Odoo golește la anulare coada precommit
        # (istoric, abonați), dar NU și coada postcommit: notificările mesajelor create în probă
        # rămân acolo și dau „Înregistrare lipsă” la commit-ul cererii (reprodus în mobila_nord_dev).
        # De aceea coada postcommit se salvează înainte și se restaurează după probă.
        cr = self.env.cr
        postcommit_funcs = list(cr.postcommit._funcs)
        postcommit_data = {k: copy.copy(v) for k, v in cr.postcommit.data.items()}
        raport = ""
        try:
            with cr.savepoint():
                raport = self._raport(self._importa(), proba=True)  # înainte de anulare
                raise _Anulat()
        except _Anulat:
            pass
        finally:
            cr.postcommit._funcs.clear()
            cr.postcommit._funcs.extend(postcommit_funcs)
            cr.postcommit.data.clear()
            cr.postcommit.data.update(postcommit_data)
        self.env.invalidate_all()
        self.rezultat = raport
        return self._redeschide()

    def action_importa(self):
        self.ensure_one()
        self._verifica_drept()
        rezumat = self._importa()
        self.write({"rezultat": self._raport(rezumat, proba=False), "importat": True})
        return self._redeschide()

    def _redeschide(self):
        return {
            "type": "ir.actions.act_window", "res_model": self._name, "res_id": self.id,
            "view_mode": "form", "target": "new", "name": _("Import inițial"),
        }

    # ------------------------------------------------------------ citire fișier
    def _continut(self):
        # Odoo 20: câmpul Binary întoarce un BinaryValue (conținut brut, nu base64)
        if hasattr(self.fisier, "content"):
            return self.fisier.content
        return base64.b64decode(self.fisier)

    def _foi(self):
        try:
            import openpyxl  # noqa: PLC0415 (dependență externă, doar aici)
        except ImportError as e:
            raise UserError(_("Lipsește biblioteca Python openpyxl pe server.")) from e
        try:
            wb = openpyxl.load_workbook(io.BytesIO(self._continut()), data_only=True, read_only=True)
        except Exception as e:  # noqa: BLE001 (orice fișier invalid)
            raise UserError(_("Fișierul nu e un Excel .xlsx valid: %s", e)) from e
        foi = {}
        for ws in wb.worksheets:
            randuri = list(ws.iter_rows(values_only=True))
            if not randuri:
                continue
            antet = [_text(c) for c in randuri[0]]
            date_foaie = []
            for rand in randuri[1:]:
                if not rand or not _text(rand[0]):
                    break  # primul rând gol încheie tabelul (dedesubt sunt note)
                date_foaie.append({antet[i]: rand[i] for i in range(min(len(antet), len(rand))) if antet[i]})
            foi[ws.title.strip()] = date_foaie
        lipsa = [f for f in ("Clienți", "Comenzi", "Linii comenzi", "Încasări") if f not in foi]
        if lipsa:
            raise UserError(_("În fișier lipsesc foile: %s. Folosiți șablonul de import.", ", ".join(lipsa)))
        return foi

    @staticmethod
    def _col(rand, prefix):
        """Valoarea coloanei al cărei antet începe cu `prefix` (antetele șablonului au explicații)."""
        for antet, valoare in rand.items():
            if antet.startswith(prefix):
                return valoare
        return None

    # ------------------------------------------------------------ import
    def _importa(self):
        foi = self._foi()
        env = self.env(context=dict(self.env.context, **{CTX_IMPORT_INITIAL: True}))
        erori = []
        company = env.company

        utilizatori = {u.login.lower(): u for u in env["res.users"].with_context(active_test=False).search([])}
        lipsa_useri = set()  # raportați o singură dată

        def user(email):
            email = _text(email).lower()
            if email and email not in utilizatori:
                lipsa_useri.add(email)
            return utilizatori.get(email, env["res.users"])

        # --- produse (opțional): doar cele care lipsesc
        produse = self._importa_produse(env, foi.get("Produse", []), erori)

        # --- clienți
        clienti = {}
        for rand in foi["Clienți"]:
            ref = _text(self._col(rand, "Ref client"))
            clienti[ref] = self._client(env, rand, ref)

        # --- comenzi
        etape = self._dupa_nume(env["mobila_nord.etapa"].search([]))
        tip_mobila = {label: key for key, label in env["sale.order"]._fields["tip_mobila"]._description_selection(env)}
        linii = defaultdict(list)
        for rand in foi["Linii comenzi"]:
            linii[_text(self._col(rand, "Ref comandă"))].append(rand)
        comenzi = {}
        cu_erori = set()  # comenzile oprite: încasările lor nu se mai raportează separat
        existente = env["sale.order"].search([("name", "in", [_text(self._col(r, "Ref comandă")) for r in foi["Comenzi"]])])
        if existente:
            raise UserError(_("Comenzile %s există deja: importul inițial s-a făcut deja.", ", ".join(existente.mapped("name"))))
        for rand in foi["Comenzi"]:
            ref = _text(self._col(rand, "Ref comandă"))
            unde = _("Comanda %s", ref)
            erori_inainte, useri_inainte = len(erori), len(lipsa_useri)
            client = clienti.get(_text(self._col(rand, "Ref client")))
            etapa = etape.get(_text(self._col(rand, "Etapă")))
            tip = tip_mobila.get(_text(self._col(rand, "Tip mobilă")))
            if not client:
                erori.append(_("%s: clientul nu e în foaia Clienți.", unde))
            if not etapa:
                erori.append(_("%(unde)s: etapa „%(e)s” nu există.", unde=unde, e=_text(self._col(rand, "Etapă"))))
            if not tip:
                erori.append(_("%(unde)s: tipul de mobilă „%(t)s” nu există.", unde=unde, t=_text(self._col(rand, "Tip mobilă"))))
            vanzator = user(self._col(rand, "Vânzător"))
            masurator = user(self._col(rand, "Măsurător"))
            montator = user(self._col(rand, "Montator"))
            aprobat_de = user(self._col(rand, "Excepție aprobată de"))
            linii_cmd = []
            for linie in linii.get(ref, []):
                cod = _text(self._col(linie, "Cod produs"))
                produs = produse.get(cod)
                if not produs:
                    erori.append(_("%(unde)s: produsul cu codul „%(c)s” nu există.", unde=unde, c=cod))
                    continue
                pret = self._col(linie, "Preț unitar")
                linii_cmd.append((0, 0, {
                    "product_id": produs.id,
                    "product_uom_qty": float(self._col(linie, "Cantitate") or 0),
                    "price_unit": float(pret) if pret not in (None, "") else produs.lst_price,
                    "tax_ids": [(5, 0, 0)],
                }))
            if erori or lipsa_useri:
                # după prima eroare nu se mai creează nimic, doar se adună celelalte erori
                if len(erori) > erori_inainte or len(lipsa_useri) > useri_inainte:
                    cu_erori.add(ref)
                else:
                    comenzi[ref] = env["sale.order"]  # rândul e valid, dar nu se mai creează
                continue
            partner, livrare = client
            confirmata = _data(self._col(rand, "Data confirmării"))
            exceptie = _da(self._col(rand, "Excepție avans aprobată"))
            cu_rest = _da(self._col(rand, "Finalizat cu rest"))
            comanda = env["sale.order"].create({
                "name": ref,
                "partner_id": partner.id,
                "partner_shipping_id": livrare.id,
                "tip_mobila": tip,
                "etapa_id": etapa.id,
                "user_id": vanzator.id or env.uid,
                "masurator_id": masurator.id or vanzator.id,
                "data_masurare": _data(self._col(rand, "Data măsurării")),
                "dimensiuni": _text(self._col(rand, "Dimensiuni")) or False,
                "termen_productie": _data(self._col(rand, "Termen producție")),
                "montator_id": montator.id,
                "data_montaj": _data(self._col(rand, "Data montaj")),
                "exceptie_avans_aprobata": exceptie,
                "exceptie_avans_motiv": exceptie and _text(self._col(rand, "Motiv excepție")) or False,
                "exceptie_avans_aprobat_de": exceptie and aprobat_de.id,
                "exceptie_avans_data": exceptie and confirmata,
                "finalizat_cu_rest": cu_rest,
                "motiv_finalizare_cu_rest": cu_rest and _text(self._col(rand, "Motiv finalizare")) or False,
                "data_finalizare": _data(self._col(rand, "Data finalizării")),
                "order_line": linii_cmd,
                "company_id": company.id,
            })
            if confirmata:
                comanda.write({"state": "sale", "date_order": confirmata})
            comenzi[ref] = comanda

        # --- încasări (istorice: postate; cele din teren cu „primire confirmată” după fișier)
        jurnale = self._dupa_nume(
            env["account.journal"].search([("company_id", "=", company.id), ("type", "in", ("cash", "bank"))])
        )
        numar_incasari = 0
        for rand in foi["Încasări"]:
            ref = _text(self._col(rand, "Ref încasare"))
            unde = _("Încasarea %s", ref)
            ref_comanda = _text(self._col(rand, "Ref comandă"))
            comanda = comenzi.get(ref_comanda)
            jurnal = jurnale.get(_text(self._col(rand, "Jurnal")))
            if ref_comanda in cu_erori:
                continue
            if comanda is None:
                erori.append(_("%(unde)s: comanda %(c)s nu e în foaia Comenzi.", unde=unde, c=ref_comanda))
            if not jurnal:
                erori.append(_("%(unde)s: jurnalul „%(j)s” nu există.", unde=unde, j=_text(self._col(rand, "Jurnal"))))
            incasat_de = user(self._col(rand, "Încasat de"))
            primita = _da(self._col(rand, "Primire confirmată"))
            confirmat_de = user(self._col(rand, "Confirmat de")) if primita else env["res.users"]
            if erori or lipsa_useri:
                continue
            plata = env["account.payment"].create({
                "payment_type": "inbound",
                "partner_type": "customer",
                "partner_id": comanda.partner_id.commercial_partner_id.id,
                "amount": float(self._col(rand, "Suma") or 0),
                "date": _data(self._col(rand, "Data")) or fields.Date.context_today(self),
                "journal_id": jurnal.id,
                "comanda_id": comanda.id,
                "nr_bon_fiscal": _text(self._col(rand, "Nr. bon fiscal")) or False,
                "memo": ref,
                "incasat_de": incasat_de.id or env.uid,
                "primire_confirmata": bool(primita and jurnal.mobila_nord_teren),
                "primire_confirmata_de": primita and jurnal.mobila_nord_teren and confirmat_de.id,
                "primire_confirmata_data": primita and jurnal.mobila_nord_teren
                and (_data(self._col(rand, "Data confirmării primirii")) or fields.Datetime.now()),
            })
            plata.action_post()
            numar_incasari += 1

        if lipsa_useri:
            erori.insert(0, _("Lipsesc utilizatorii (creați-i înainte de import, cu rolurile lor): %s.",
                              ", ".join(sorted(lipsa_useri))))
        if erori:
            raise UserError(_("Importul nu s-a făcut. Corectați fișierul:\n%s", "\n".join(f"• {e}" for e in erori)))

        for comanda in filter(None, comenzi.values()):
            comanda.message_post(body=_("Importată inițial din %s.", self.nume_fisier or _("fișier")))
        return {
            "comenzi": env["sale.order"].browse([c.id for c in comenzi.values() if c]),
            "incasari": numar_incasari,
            "verificare": foi.get("Verificare", []),
        }

    @staticmethod
    def _dupa_nume(records):
        """{nume: înregistrare} în toate limbile active (numele din fișier sunt în română, dar
        utilizatorul sau apelul RPC poate avea altă limbă, ex. „Bancă” / „Bank”)."""
        limbi = {"en_US", *records.env["res.lang"].search([]).mapped("code")}
        rezultat = {}
        for lang in limbi:
            for rec in records.with_context(lang=lang):
                rezultat.setdefault(rec.name, rec.with_context(lang=None))
        return rezultat

    def _importa_produse(self, env, randuri, erori):
        Produs = env["product.product"].with_context(active_test=False)
        coduri = {p.default_code: p for p in Produs.search([("default_code", "!=", False)])}
        uom = self._dupa_nume(env["uom.uom"].search([]))
        for rand in randuri:
            cod = _text(self._col(rand, "Cod intern"))
            if not cod or cod in coduri:
                continue
            nume_um = _text(self._col(rand, "Unitate"))
            um = uom.get(nume_um)
            if not um and nume_um in UNITATI_CUNOSCUTE:
                baza, factor = UNITATI_CUNOSCUTE[nume_um]
                um = env["uom.uom"].create({"name": nume_um, "relative_uom_id": uom[baza].id, "relative_factor": factor})
                uom[nume_um] = um
            if not um:
                erori.append(_("Produsul %(c)s: unitatea „%(u)s” nu există în Odoo.", c=cod, u=nume_um))
                continue
            nume_categ = _text(self._col(rand, "Categorie")) or "Mobilă"
            categ = env["product.category"].search([("name", "=", nume_categ)], limit=1) \
                or env["product.category"].create({"name": nume_categ})
            coduri[cod] = Produs.create({
                "name": _text(self._col(rand, "Denumire")),
                "default_code": cod,
                "type": "service" if _text(self._col(rand, "Tip")).lower().startswith("serv") else "consu",
                "uom_id": um.id,
                "categ_id": categ.id,
                "list_price": float(self._col(rand, "Preț de vânzare") or 0),
                "sale_ok": True,
                "taxes_id": [(5, 0, 0)],
                "invoice_policy": "order",
            })
        return coduri

    def _client(self, env, rand, ref):
        Partner = env["res.partner"]
        existent = Partner.search([("ref", "=", ref), ("parent_id", "=", False)], limit=1) if ref else Partner
        tip = "pj" if _text(self._col(rand, "Tip")).upper() == "PJ" else "pf"
        adresa = _text(self._col(rand, "Adresă"))
        adresa_livrare = _text(self._col(rand, "Adresa apartamentului"))
        partner = existent or Partner.create({
            "name": _text(self._col(rand, "Nume")),
            "ref": ref or False,
            "tip_client": tip,
            "vat": re.sub(r"\D", "", _text(self._col(rand, "IDNO"))) or False,
            "phone": _text(self._col(rand, "Telefon")) or False,
            "email": _text(self._col(rand, "Email")) or False,
            "street": adresa or False,
            "country_id": env.ref("base.md").id,
        })
        contact = _text(self._col(rand, "Persoană de contact"))
        if not existent and contact:
            Partner.create({"name": contact, "parent_id": partner.id, "type": "contact"})
        livrare = partner
        if adresa_livrare and adresa_livrare != adresa:
            livrare = partner.child_ids.filtered(lambda c: c.type == "delivery" and c.street == adresa_livrare)[:1] \
                or Partner.create({"parent_id": partner.id, "type": "delivery", "street": adresa_livrare,
                                   "country_id": env.ref("base.md").id})
        return partner, livrare

    # ------------------------------------------------------------ raport
    def _raport(self, rezumat, proba):
        comenzi = rezumat.get("comenzi") or self.env["sale.order"]
        pe_etapa = defaultdict(lambda: [0, 0.0])
        for comanda in comenzi:
            pe_etapa[comanda.etapa_id.name][0] += 1
            pe_etapa[comanda.etapa_id.name][1] += comanda.rest_de_plata
        asteptat = {}
        for rand in rezumat.get("verificare", []):
            nume = _text(self._col(rand, "Etapă"))
            if nume and nume != "Total" and self._col(rand, "Nr. comenzi") is not None:
                asteptat[nume] = (int(self._col(rand, "Nr. comenzi") or 0), float(self._col(rand, "Rest de plată") or 0))
        randuri = Markup("")
        toate_ok = True
        for etapa in self.env["mobila_nord.etapa"].search([]):
            nr, rest = pe_etapa.get(etapa.name, (0, 0.0))
            fisier = asteptat.get(etapa.name)
            ok = fisier is None or (fisier[0] == nr and abs(fisier[1] - rest) < 0.01)
            toate_ok = toate_ok and ok
            randuri += Markup("<tr><td>%s</td><td class='text-end'>%s</td><td class='text-end'>%s</td><td>%s</td></tr>") % (
                etapa.name, nr, fmt_ro(rest),
                Markup("✓") if fisier and ok else (escape(_("(fără verificare)")) if fisier is None
                                                   else escape(_("✗ în fișier: %(n)s comenzi, %(r)s", n=fisier[0], r=fmt_ro(fisier[1])))),
            )
        titlu = _("Verificare reușită – nimic nu a fost salvat. Apăsați „Importă”.") if proba \
            else _("Import realizat.")
        if asteptat and not toate_ok:
            titlu = _("Atenție: cifrele diferă de foaia Verificare din fișier.")
        return Markup(
            "<p><b>%s</b></p><p>%s</p><table class='table table-sm'><thead><tr><th>%s</th><th class='text-end'>%s</th>"
            "<th class='text-end'>%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table>"
        ) % (
            titlu,
            _("Comenzi: %(c)s, încasări: %(i)s.", c=len(comenzi), i=rezumat.get("incasari", 0)),
            _("Etapă"), _("Comenzi"), _("Rest de plată"), _("Foaia Verificare"), randuri,
        )
