from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.tools import is_teren


class IncasareWizard(models.TransientModel):
    _name = "mobila_nord.incasare.wizard"
    _description = "Încasează de la client"

    comanda_id = fields.Many2one("sale.order", string="Comandă", required=True, readonly=True)
    comanda_nume = fields.Char(string="Comanda", compute="_compute_comanda")
    company_id = fields.Many2one("res.company", compute="_compute_comanda")
    currency_id = fields.Many2one("res.currency", compute="_compute_comanda")
    rest_de_plata = fields.Monetary(string="Rest de plată", compute="_compute_comanda")
    tip_client = fields.Selection(
        [("pf", "Persoană fizică"), ("pj", "Persoană juridică")], compute="_compute_comanda"
    )
    jurnale_permise_ids = fields.Many2many("account.journal", compute="_compute_jurnale_permise_ids")
    jurnal_id = fields.Many2one(
        "account.journal", string="Jurnal", required=True,
        domain="[('id', 'in', jurnale_permise_ids)]",
        compute="_compute_jurnal_id", store=True, readonly=False, precompute=True,
    )
    jurnal_tip = fields.Selection(related="jurnal_id.type")
    suma = fields.Monetary(string="Suma", compute="_compute_suma", store=True, readonly=False, precompute=True)
    data = fields.Date(string="Data", required=True, default=fields.Date.context_today)
    nr_bon_fiscal = fields.Char(string="Nr. bon fiscal")
    confirmare_plata_ids = fields.Many2many(
        "ir.attachment", "mobila_nord_incasare_wizard_confirmare_rel", "wizard_id", "attachment_id",
        string="Confirmare de plată",
    )

    @api.depends("comanda_id")
    def _compute_comanda(self):
        # sudo: Producția și Montatorul (pasul 3) nu citesc comanda, dar văd „De încasat”
        for wizard in self:
            comanda = wizard.comanda_id.sudo()
            wizard.comanda_nume = comanda.name
            wizard.company_id = comanda.company_id
            wizard.currency_id = comanda.currency_id
            wizard.rest_de_plata = comanda.rest_de_plata
            wizard.tip_client = comanda.tip_client

    def _jurnale_permise(self):
        self.ensure_one()
        return self.env["account.journal"]._mobila_nord_jurnale_permise(
            self.comanda_id.sudo().company_id or self.env.company
        )

    @api.depends("comanda_id")
    def _compute_jurnale_permise_ids(self):
        for wizard in self:
            wizard.jurnale_permise_ids = wizard._jurnale_permise()

    @api.depends("comanda_id")
    def _compute_jurnal_id(self):
        for wizard in self:
            permise = wizard._jurnale_permise()
            if wizard.jurnal_id not in permise:
                numerar = permise.filtered(lambda j: j.type == "cash")
                oficiu = numerar.filtered(lambda j: not j.mobila_nord_teren)
                wizard.jurnal_id = (oficiu or numerar or permise)[:1]

    @api.depends("comanda_id")
    def _compute_suma(self):
        for wizard in self:
            wizard.suma = max(wizard.comanda_id.sudo().rest_de_plata, 0.0)

    def _verifica_acces(self):
        """Cine poate încasa pe comandă: cine o poate citi (Vânzări, Manager, Contabil);
        Producția și Montatorul doar dacă văd foaia de montaj a comenzii (regulile de pe foaie)."""
        if is_teren(self.env.user):
            foaie = self.env["mobila_nord.foaie_montaj"].search([("comanda_id", "=", self.comanda_id.id)])
            if not foaie:
                raise AccessError(_("Nu aveți acces la foaia de montaj a acestei comenzi."))
            return
        self.comanda_id.check_access("read")

    def action_incaseaza(self):
        """Creează și postează încasarea (R11 se verifică la postare, pe server). sudo doar pentru
        dreptul de creare; „Încasat de” și autorul din istoric rămân utilizatorul real."""
        self.ensure_one()
        self._verifica_acces()
        comanda = self.comanda_id.sudo()
        if comanda.state != "sale":
            raise UserError(_(
                "Comanda %s nu e confirmată: încasările se înregistrează doar după confirmare.", comanda.name
            ))
        plata = self.env["account.payment"].sudo().create({
            "payment_type": "inbound",
            "partner_type": "customer",
            "partner_id": comanda.partner_id.commercial_partner_id.id,
            "amount": self.suma,
            "currency_id": comanda.currency_id.id,
            "date": self.data,
            "journal_id": self.jurnal_id.id,
            "comanda_id": comanda.id,
            "nr_bon_fiscal": (self.nr_bon_fiscal or "").strip() or False,
            "memo": comanda.name,
        })
        if self.confirmare_plata_ids:
            self.confirmare_plata_ids.sudo().write({"res_model": "account.payment", "res_id": plata.id})
            plata.confirmare_plata_ids = self.confirmare_plata_ids
        plata.action_post()
        return {"type": "ir.actions.act_window_close"}
