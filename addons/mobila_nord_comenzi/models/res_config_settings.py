from odoo import fields, models

PARAM_LUNI_REFUZ = "mobila_nord_comenzi.luni_refuz"
LUNI_REFUZ_IMPLICIT = 6  # de confirmat cu clientul


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mobila_nord_luni_refuz = fields.Integer(
        string="Oferte refuzate vechi după (luni)",
        config_parameter=PARAM_LUNI_REFUZ,
        default=LUNI_REFUZ_IMPLICIT,
        help="Filtrul „Refuzate de peste X luni” din Comenzi mobilă folosește această valoare.",
    )
