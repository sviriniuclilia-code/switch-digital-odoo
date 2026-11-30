from odoo import api, fields, models


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    comanda_id = fields.Many2one(
        "sale.order", string="Comandă",
        compute="_compute_comanda_id", store=True, readonly=False,
        domain="[('state', '=', 'sale'), ('partner_id', 'child_of', partner_id)]",
        help="Completată automat când facturile plătite țin de o singură comandă. "
        "Încasarea intră în „Achitat” pe această comandă.",
    )

    @staticmethod
    def _comenzi_din_linii(lines):
        return lines.move_id.invoice_line_ids.sale_line_ids.order_id

    @api.depends("line_ids")
    def _compute_comanda_id(self):
        for wizard in self:
            comenzi = self._comenzi_din_linii(wizard.line_ids)
            wizard.comanda_id = comenzi if len(comenzi) == 1 else False

    def _create_payment_vals_from_wizard(self, batch_result):
        vals = super()._create_payment_vals_from_wizard(batch_result)
        if self.comanda_id:
            vals["comanda_id"] = self.comanda_id.id
        return vals

    def _create_payment_vals_from_batch(self, batch_result):
        vals = super()._create_payment_vals_from_batch(batch_result)
        comenzi = self._comenzi_din_linii(batch_result["lines"])
        if len(comenzi) == 1:
            vals["comanda_id"] = comenzi.id
        return vals
