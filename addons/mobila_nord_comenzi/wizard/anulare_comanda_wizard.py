from markupsafe import Markup

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.tools import GROUP_MANAGER


class AnulareComandaWizard(models.TransientModel):
    _name = "mobila_nord.anulare.comanda.wizard"
    _description = "Anularea unei comenzi confirmate (Manager)"

    comanda_id = fields.Many2one("sale.order", string="Comandă", required=True, readonly=True)
    motiv = fields.Text(string="Motiv")

    def action_anuleaza(self):
        """R13 – o comandă confirmată se anulează doar de Manager, cu motiv (ex. o greșeală).
        Rezilierea după semnarea contractului nu face parte din etapa 1."""
        self.ensure_one()
        if not self.env.user.has_group(GROUP_MANAGER):
            raise AccessError(_("Doar Managerul poate anula o comandă confirmată."))
        comanda = self.comanda_id
        if comanda.state != "sale":
            raise UserError(_(
                "Comanda %s nu e confirmată. O ofertă se anulează prin „Ofertă refuzată”.", comanda.name
            ))
        motiv = (self.motiv or "").strip()
        if not motiv:
            raise UserError(_("Completați motivul anulării."))
        # sudo trece de blocarea anulării directe; autorul din istoric rămâne utilizatorul real
        comanda.sudo().action_cancel()
        comanda.message_post(body=Markup("<p><b>%s</b></p><ul><li>%s</li><li>%s</li></ul>") % (
            _("Comandă confirmată anulată de %s", self.env.user.name),
            _("Motiv: %s", motiv),
            _("Etapa la anulare: %s", comanda.etapa_id.name),
        ))
        return {"type": "ir.actions.act_window_close"}
