from odoo import models


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = "sale.advance.payment.inv"

    def _create_invoices(self, sale_orders):
        # și facturile de avans (care nu trec prin sale.order._create_invoices)
        sale_orders._verifica_facturare_pj()
        return super()._create_invoices(sale_orders)
