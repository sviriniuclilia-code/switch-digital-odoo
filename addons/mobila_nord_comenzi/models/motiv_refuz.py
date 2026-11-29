from odoo import fields, models


class MobilaNordMotivRefuz(models.Model):
    _name = "mobila_nord.motiv_refuz"
    _description = "Motiv refuz ofertă"
    _order = "sequence, id"

    name = fields.Char(string="Motiv", required=True, translate=True)
    sequence = fields.Integer(string="Ordine", default=10)
    nota_obligatorie = fields.Boolean(
        string="Notă obligatorie", help="La acest motiv (ex. „Altul”), nota refuzului e obligatorie."
    )
    active = fields.Boolean(string="Activ", default=True)
