from odoo import api, models


class ResGroups(models.Model):
    _inherit = "res.groups"

    @api.model
    def _get_light_group_xmlids(self):
        # Producția și Montatorul sunt utilizatori „light” în Odoo 20: nu primesc
        # base.group_user_regular, deci nici meniul Contacte (și alte aplicații generale).
        return (
            *super()._get_light_group_xmlids(),
            "mobila_nord_comenzi.group_productie",
            "mobila_nord_comenzi.group_montator",
        )
