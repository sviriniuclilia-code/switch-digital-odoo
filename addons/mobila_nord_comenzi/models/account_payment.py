from odoo import fields, models


class AccountPayment(models.Model):
    _inherit = "account.payment"

    # Pasul 1: legătura cu comanda (pentru calculul „Achitat”).
    # Regulile R11/R12 și asistentul „Încasează” vin în pasul 2.
    comanda_id = fields.Many2one(
        "sale.order",
        string="Comandă",
        index="btree_not_null",
        tracking=True,
        copy=False,
    )
