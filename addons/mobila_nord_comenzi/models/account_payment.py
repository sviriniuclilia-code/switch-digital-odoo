from collections import defaultdict

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_compare

from .tools import GROUP_CONTABIL, GROUP_VANZARI, fmt_ro, is_import_initial, is_teren

# Stările de plată care intră în „Achitat” (Odoo 20). draft/canceled/rejected nu se numără.
STARI_PLATA_ACHITAT = ("paid", "reconciled")

# Confirmarea primirii (R12): doar prin butoane (sudo) sau la importul inițial
CAMPURI_PRIMIRE = {"primire_confirmata", "primire_confirmata_de", "primire_confirmata_data"}

# Câmpuri care schimbă o încasare postată: la modificare se verifică din nou R11
CAMPURI_R11 = {
    "amount", "comanda_id", "journal_id", "partner_id", "payment_type",
    "nr_bon_fiscal", "confirmare_plata_ids", "currency_id",
}


class AccountPayment(models.Model):
    _inherit = "account.payment"

    comanda_id = fields.Many2one(
        "sale.order",
        string="Comandă",
        index="btree_not_null",
        tracking=True,
        copy=False,
        domain="[('state', '=', 'sale'), ('partner_id', 'child_of', partner_id)]",
    )
    nr_bon_fiscal = fields.Char(
        string="Nr. bon fiscal", tracking=True, copy=False,
        help="Obligatoriu la încasările numerar de la persoane fizice (R11).",
    )
    confirmare_plata_ids = fields.Many2many(
        "ir.attachment", "mobila_nord_payment_confirmare_rel", "payment_id", "attachment_id",
        string="Confirmare de plată", copy=False,
        help="Obligatorie la transferurile bancare de la persoane fizice (R11).",
    )
    incasat_de = fields.Many2one(
        "res.users", string="Încasat de", readonly=True, copy=False, index=True,
        help="Completat automat la creare cu utilizatorul real (vezi create).",
    )
    mobila_nord_teren = fields.Boolean(related="journal_id.mobila_nord_teren", string="Numerar – teren")
    primire_confirmata = fields.Boolean(string="Primire confirmată", readonly=True, copy=False, tracking=True)
    primire_confirmata_de = fields.Many2one("res.users", string="Primire confirmată de", readonly=True, copy=False)
    primire_confirmata_data = fields.Datetime(string="Data confirmării primirii", readonly=True, copy=False)
    stare_primire = fields.Selection(
        [("de_primit", "De primit"), ("primit", "Primit")],
        string="Stare primire", compute="_compute_stare_primire",
    )

    @api.depends("mobila_nord_teren", "primire_confirmata", "state")
    def _compute_stare_primire(self):
        for pay in self:
            if not pay.mobila_nord_teren or pay.state not in STARI_PLATA_ACHITAT:
                pay.stare_primire = False
            else:
                pay.stare_primire = "primit" if pay.primire_confirmata else "de_primit"

    # ------------------------------------------------------------ ORM
    @api.model_create_multi
    def create(self, vals_list):
        if not is_import_initial(self.env):
            for vals in vals_list:
                if CAMPURI_PRIMIRE & {k for k, v in vals.items() if v}:
                    raise AccessError(_("Primirea numerarului se confirmă doar cu butonul „Confirmă primirea”."))
                # „Încasat de” e întotdeauna utilizatorul real (și când asistentul lucrează cu sudo)
                vals["incasat_de"] = self.env.user.id
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and not is_import_initial(self.env) and CAMPURI_PRIMIRE & set(vals):
            raise AccessError(_(
                "Primirea numerarului se confirmă sau se anulează doar cu butoanele dedicate."
            ))
        if "incasat_de" in vals and not self.env.su and not is_import_initial(self.env):
            raise AccessError(_("Câmpul „Încasat de” se completează automat."))
        stari = {pay.id: pay.state for pay in self}
        res = super().write(vals)
        postate = self.filtered(lambda p: stari[p.id] in STARI_PLATA_ACHITAT and p.state in STARI_PLATA_ACHITAT)
        if postate and CAMPURI_R11 & set(vals):
            postate._verifica_r11()
        return res

    # ------------------------------------------------------------ R11
    def action_post(self):
        de_postat = self.filtered(lambda p: p.state in (False, "draft"))
        de_postat._verifica_r11()
        res = super().action_post()
        for pay in de_postat.filtered("comanda_id"):
            pay._mesaj_comanda(_("Restituire înregistrată") if pay.payment_type == "outbound"
                               else _("Încasare înregistrată"))
        return res

    def action_cancel(self):
        anulate = self.filtered(lambda p: p.comanda_id and p.state in STARI_PLATA_ACHITAT)
        res = super().action_cancel()
        for pay in anulate:
            pay._mesaj_comanda(_("Încasare anulată"))
        return res

    def action_draft(self):
        readuse = self.filtered(lambda p: p.comanda_id and p.state in STARI_PLATA_ACHITAT)
        res = super().action_draft()
        for pay in readuse:
            pay._mesaj_comanda(_("Încasare readusă la ciornă"))
        return res

    def _suma_in_moneda_comenzii(self, comanda=None):
        self.ensure_one()
        comanda = comanda or self.comanda_id
        return self.currency_id._convert(
            self.amount, comanda.currency_id or self.currency_id,
            comanda.company_id or self.env.company,
            self.date or fields.Date.context_today(self),
        )

    def _verifica_r11(self):
        """R11 – reguli pentru orice încasare de la clienți legată de comandă, pe orice cale
        (asistentul „Încasează”, Facturare, plata pe factură, import)."""
        import_initial = is_import_initial(self.env)
        user = self.env.user
        contabil = user.has_group(GROUP_CONTABIL)
        in_lot = defaultdict(float)  # sume deja verificate în același apel, pe comandă
        for pay in self.filtered(lambda p: p.partner_type == "customer"):
            comanda = pay.comanda_id.sudo()
            client = pay.partner_id.commercial_partner_id
            if pay.payment_type == "inbound" and not comanda and not import_initial:
                if self.env["sale.order"].sudo().search_count([
                    ("partner_id", "child_of", client.id), ("state", "=", "sale"), ("rest_de_plata", ">", 0),
                ], limit=1):
                    raise UserError(_(
                        "Clientul %s are comenzi confirmate cu rest de plată: completați „Comandă” pe "
                        "încasare, ca suma să intre în „Achitat”.", client.name,
                    ))
            if comanda:
                pay._verifica_r11_comanda(comanda, in_lot)
            if pay.payment_type != "inbound" or import_initial:
                continue
            # documentul de plată la persoane fizice
            if client.tip_client == "pf":
                if pay.journal_id.type == "cash" and not (pay.nr_bon_fiscal or "").strip():
                    raise UserError(_(
                        "Încasarea numerar de la persoana fizică %s are nevoie de numărul bonului fiscal.",
                        client.name,
                    ))
                if pay.journal_id.type == "bank" and not pay.confirmare_plata_ids:
                    raise UserError(_(
                        "Transferul de la persoana fizică %s are nevoie de confirmarea de plată atașată.",
                        client.name,
                    ))
            # jurnalul permis rolului
            if comanda and not contabil:
                if pay.journal_id not in self.env["account.journal"]._mobila_nord_jurnale_permise(pay.company_id):
                    if is_teren(user):
                        mesaj = _("Producția și Montatorul încasează doar în jurnalul Numerar – teren.")
                    else:
                        mesaj = _("Vânzările încasează doar numerar (Numerar – oficiu sau Numerar – teren). "
                                  "Transferurile bancare le înregistrează Contabilul.")
                    raise UserError(mesaj)

    def _verifica_r11_comanda(self, comanda, in_lot):
        self.ensure_one()
        if self.partner_id.commercial_partner_id != comanda.partner_id.commercial_partner_id:
            raise UserError(_(
                "Încasarea e de la %(plata)s, dar comanda %(comanda)s e a clientului %(client)s.",
                plata=self.partner_id.display_name, comanda=comanda.name,
                client=comanda.partner_id.commercial_partner_id.display_name,
            ))
        suma = self._suma_in_moneda_comenzii(comanda)
        moneda = comanda.currency_id
        if moneda.compare_amounts(suma, 0) <= 0:
            raise UserError(_("Suma încasării trebuie să fie mai mare decât 0."))
        # „Achitat” pe comandă fără încasările verificate acum
        alte = comanda.incasare_ids.filtered(lambda p: p.state in STARI_PLATA_ACHITAT and p not in self)
        achitat = sum(
            p._suma_in_moneda_comenzii(comanda) * (1 if p.payment_type == "inbound" else -1) for p in alte
        ) + in_lot[comanda.id]
        if self.payment_type == "inbound":
            if comanda.state != "sale":
                raise UserError(_(
                    "Comanda %s nu e confirmată: încasările se înregistrează doar după semnarea "
                    "contractului și confirmarea comenzii.", comanda.name,
                ))
            rest = comanda.amount_total - achitat
            if float_compare(suma, rest, precision_rounding=moneda.rounding) > 0:
                raise UserError(_(
                    "Suma %(suma)s %(m)s e mai mare decât restul de plată al comenzii %(comanda)s: %(rest)s %(m)s.",
                    suma=fmt_ro(suma), rest=fmt_ro(max(rest, 0)), m=moneda.name, comanda=comanda.name,
                ))
            in_lot[comanda.id] += suma
        else:
            if float_compare(suma, achitat, precision_rounding=moneda.rounding) > 0:
                raise UserError(_(
                    "Restituirea de %(suma)s %(m)s e mai mare decât suma achitată pe comanda %(comanda)s: %(a)s %(m)s.",
                    suma=fmt_ro(suma), a=fmt_ro(max(achitat, 0)), m=moneda.name, comanda=comanda.name,
                ))
            in_lot[comanda.id] -= suma

    # ------------------------------------------------------------ R12
    def action_confirma_primirea(self):
        """R12 – confirmarea primirii numerarului din teren: Contabil sau Vânzări, nu pe propria
        încasare. Se poate face pentru mai multe încasări odată."""
        user = self.env.user
        if is_teren(user) or not (user.has_group(GROUP_CONTABIL) or user.has_group(GROUP_VANZARI)):
            raise AccessError(_("Doar Contabilul și Vânzările pot confirma primirea numerarului din teren."))
        for pay in self:
            if not pay.mobila_nord_teren or pay.state not in STARI_PLATA_ACHITAT:
                raise UserError(_(
                    "Încasarea %s nu e o încasare postată în Numerar – teren.", pay.display_name
                ))
            if pay.primire_confirmata:
                raise UserError(_("Primirea pentru încasarea %s e deja confirmată.", pay.display_name))
            if pay.incasat_de == user:
                raise UserError(_(
                    "Nu vă puteți confirma propria încasare (%s). Primirea o confirmă altcineva.",
                    pay.display_name,
                ))
        acum = fields.Datetime.now()
        self.sudo().write({
            "primire_confirmata": True, "primire_confirmata_de": user.id, "primire_confirmata_data": acum,
        })
        for pay in self:
            pay._mesaj_comanda(_("Primire numerar confirmată"))
        return True

    def action_anuleaza_confirmarea(self):
        """R12 – anularea confirmării primirii: doar Contabilul; apare în istoric."""
        if not self.env.user.has_group(GROUP_CONTABIL):
            raise AccessError(_("Doar Contabilul poate anula confirmarea primirii numerarului."))
        confirmate = self.filtered("primire_confirmata")
        for pay in confirmate:
            pay._mesaj_comanda(_("Confirmarea primirii anulată (confirmată anterior de %s)",
                                 pay.primire_confirmata_de.name), cu_primire=False)
        confirmate.sudo().write({
            "primire_confirmata": False, "primire_confirmata_de": False, "primire_confirmata_data": False,
        })
        return True

    # ------------------------------------------------------------ R9
    def _mesaj_comanda(self, titlu, cu_primire=True):
        """Istoric (R9) pe comandă și pe încasare; autorul e utilizatorul real (sudo păstrează uid)."""
        self.ensure_one()
        comanda = self.comanda_id.sudo()
        randuri = [
            _("Suma: %(s)s %(m)s", s=fmt_ro(self.amount), m=self.currency_id.name),
            _("Jurnal: %s", self.journal_id.name),
            _("Încasat de: %s", self.incasat_de.name or "-"),
        ]
        if self.nr_bon_fiscal:
            randuri.append(_("Bon fiscal: %s", self.nr_bon_fiscal))
        if cu_primire and self.primire_confirmata:
            randuri.append(_("Primire confirmată de: %s", self.primire_confirmata_de.name))
        body = Markup("<p><b>%s</b> (%s)</p><ul>%s</ul>") % (
            titlu, self.name or _("ciornă"),
            Markup("").join(Markup("<li>%s</li>") % r for r in randuri),
        )
        if comanda:
            comanda.message_post(body=body)
        self.sudo().message_post(body=body)
