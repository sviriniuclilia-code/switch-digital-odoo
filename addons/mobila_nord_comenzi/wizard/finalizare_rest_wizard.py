from markupsafe import Markup

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.tools import GROUP_MANAGER, fmt_ro


class FinalizareRestWizard(models.TransientModel):
    _name = "mobila_nord.finalizare.rest.wizard"
    _description = "Finalizează comanda cu rest de plată"

    comanda_id = fields.Many2one("sale.order", string="Comandă", required=True, readonly=True)
    rest_de_plata = fields.Monetary(related="comanda_id.rest_de_plata")
    currency_id = fields.Many2one(related="comanda_id.currency_id")
    motiv = fields.Text(string="Motiv")

    def action_finalizeaza(self):
        """R7 – Managerul poate finaliza cu rest de plată doar cu motiv."""
        self.ensure_one()
        if not self.env.user.has_group(GROUP_MANAGER):
            raise AccessError(_("Doar Managerul poate finaliza o comandă cu rest de plată."))
        comanda = self.comanda_id
        finalizat = self.env["mobila_nord.etapa"]._get_by_cod("finalizat")
        motiv = (self.motiv or "").strip()
        if not motiv:
            raise UserError(_("Completați motivul finalizării cu rest de plată."))
        if not comanda._sub_minim(finalizat.procent_minim_achitat):
            # nu există rest: mutare normală
            comanda.etapa_id = finalizat
            return {"type": "ir.actions.act_window_close"}

        comanda.sudo().write({"finalizat_cu_rest": True, "motiv_finalizare_cu_rest": motiv})
        # mutarea se face ca utilizatorul real: R1/R2 rămân valabile
        comanda.etapa_id = finalizat
        comanda.message_post(body=Markup("<p><b>%s</b></p><ul><li>%s</li><li>%s</li></ul>") % (
            _("Finalizată cu rest de plată"),
            _("Rest: %(r)s %(m)s", r=fmt_ro(comanda.rest_de_plata), m=comanda.currency_id.name),
            _("Motiv: %s", motiv),
        ))
        return {"type": "ir.actions.act_window_close"}
