from odoo import api, fields, models

TIP_CLIENT = [("pf", "Persoană fizică"), ("pj", "Persoană juridică")]


class ResPartner(models.Model):
    _inherit = "res.partner"

    # IDNO se păstrează în câmpul standard `vat` (etichetat „IDNO”).
    # Dacă pe viitor e nevoie de codul TVA al clienților PJ plătitori, devine un câmp separat.
    tip_client = fields.Selection(
        TIP_CLIENT,
        string="Tip client",
        compute="_compute_tip_client",
        store=True,
        readonly=False,
        recursive=True,
        index=True,
        help="Obligatoriu pe contactul principal. Persoanele de contact ale unei firme "
        "moștenesc tipul de la firmă.",
    )

    @api.depends("parent_id.tip_client")
    def _compute_tip_client(self):
        for partner in self:
            if partner.parent_id:
                partner.tip_client = partner.parent_id.tip_client
            else:
                # contactul principal își păstrează valoarea aleasă
                partner.tip_client = partner.tip_client

    @api.depends("tip_client")
    def _compute_is_company(self):
        # În Odoo 20, is_company se deduce din `vat`. Pentru clienții noștri, decide „Tip client”.
        super()._compute_is_company()
        for partner in self:
            if partner.tip_client and partner.commercial_partner_id == partner:
                partner.is_company = partner.tip_client == "pj"
