from odoo import models

from .tools import is_teren

# Fișierele comenzii pe care Producția și Montatorul le văd prin foaia de montaj (spec. 3, 6.6).
# Contractul semnat, confirmările de plată și atașamentele din istoricul comenzii NU intră aici.
CAMPURI_FISIERE_FOAIE = ("poze_masurare_ids", "fisiere_proiect_ids", "poze_montaj_ids")


class IrAttachment(models.Model):
    _inherit = "ir.attachment"

    def _compute_res_access(self, operation):
        """Producția și Montatorul nu au acces la comandă, deci nici la fișierele ei. Le pot citi
        doar pe cele afișate pe o foaie de montaj pe care o văd (regulile de acces pe foaie)."""
        super()._compute_res_access(operation)
        if operation != "read":
            return
        user_env = self.sudo(False).env
        if not is_teren(user_env.user):
            return
        candidate = self.filtered(
            lambda a: not a.res_access_read and a.res_model == "sale.order" and a.res_id and not a.res_field
        )
        if not candidate:
            return
        foi = user_env["mobila_nord.foaie_montaj"].search([("comanda_id", "in", list(set(candidate.mapped("res_id"))))])
        permise = set()
        for comanda in foi.sudo().comanda_id:
            for camp in CAMPURI_FISIERE_FOAIE:
                permise.update(comanda[camp].ids)
        for attachment in candidate:
            if attachment.id in permise:
                attachment.res_access_read = True
