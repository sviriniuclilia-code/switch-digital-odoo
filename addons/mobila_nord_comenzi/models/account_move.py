from odoo import _, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = "account.move"

    def _post(self, soft=True):
        # R10 – o factură către o persoană juridică fără IDNO nu se poate posta
        for move in self:
            if not move.is_sale_document(include_receipts=False):
                continue
            client = move.partner_id.commercial_partner_id
            if client.tip_client == "pj" and not (client.vat or "").strip():
                raise UserError(_(
                    "Factura nu poate fi postată: clientul persoană juridică %s nu are IDNO.",
                    client.display_name,
                ))
        return super()._post(soft=soft)
