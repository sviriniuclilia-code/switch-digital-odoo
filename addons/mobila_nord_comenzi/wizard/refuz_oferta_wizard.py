from markupsafe import Markup

from odoo import _, fields, models
from odoo.exceptions import UserError


class RefuzOfertaWizard(models.TransientModel):
    _name = "mobila_nord.refuz.oferta.wizard"
    _description = "Ofertă refuzată de client"

    comanda_id = fields.Many2one("sale.order", string="Comandă", required=True, readonly=True)
    motiv_id = fields.Many2one("mobila_nord.motiv_refuz", string="Motiv")
    nota_obligatorie = fields.Boolean(related="motiv_id.nota_obligatorie")
    nota = fields.Text(string="Notă")

    def action_refuza(self):
        """R13 – oferta refuzată: motiv obligatoriu, notă obligatorie la „Altul”;
        anulare standard (state = cancel), etapa rămâne cea curentă."""
        self.ensure_one()
        comanda = self.comanda_id
        comanda._verifica_poate_refuza()
        if not self.motiv_id:
            raise UserError(_("Alegeți motivul refuzului."))
        nota = (self.nota or "").strip()
        if self.motiv_id.nota_obligatorie and not nota:
            raise UserError(_("La motivul „%s” completați nota refuzului.", self.motiv_id.name))

        # sudo doar pentru câmpurile protejate; autorul din istoric rămâne utilizatorul real
        comanda.sudo().write({
            "motiv_refuz_id": self.motiv_id.id,
            "nota_refuz": nota or False,
            "data_refuz": fields.Date.context_today(self),
            "refuzat_de": self.env.user.id,
        })
        # anularea directă e blocată pentru oferte (sale_order._verifica_anulare); asistentul trece cu sudo
        comanda.sudo().action_cancel()
        comanda.message_post(body=Markup("<p><b>%s</b></p><ul><li>%s</li><li>%s</li><li>%s</li></ul>") % (
            _("Ofertă refuzată de client"),
            _("Motiv: %s", self.motiv_id.name),
            _("Notă: %s", nota or "-"),
            _("Etapa la refuz: %s", comanda.etapa_id.name),
        ))
        return {"type": "ir.actions.act_window_close"}
