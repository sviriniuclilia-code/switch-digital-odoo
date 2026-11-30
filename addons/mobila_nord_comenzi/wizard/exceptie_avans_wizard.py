from markupsafe import Markup

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.tools import GROUP_MANAGER, fmt_ro


class ExceptieAvansWizard(models.TransientModel):
    _name = "mobila_nord.exceptie.avans.wizard"
    _description = "Aprobă excepția de avans"

    comanda_id = fields.Many2one("sale.order", string="Comandă", required=True, readonly=True)
    procent_achitat = fields.Float(related="comanda_id.procent_achitat")
    motiv = fields.Text(string="Motiv")

    def action_aproba(self):
        """R5 – excepția de avans: doar Manager, comandă confirmată sub minim, cu motiv."""
        self.ensure_one()
        if not self.env.user.has_group(GROUP_MANAGER):
            raise AccessError(_("Doar Managerul poate aproba excepția de avans."))
        comanda = self.comanda_id
        if comanda.state != "sale":
            raise UserError(_("Excepția de avans se aprobă doar pe o comandă confirmată."))
        if comanda.exceptie_avans_aprobata:
            raise UserError(_("Comanda %s are deja excepția de avans aprobată.", comanda.name))
        if not comanda.avans_insuficient:
            raise UserError(_(
                "Comanda %s are deja avansul minim achitat; excepția nu este necesară.", comanda.name
            ))
        motiv = (self.motiv or "").strip()
        if not motiv:
            raise UserError(_("Completați motivul excepției de avans."))

        acum = fields.Datetime.now()
        # sudo doar pentru câmpurile protejate; utilizatorul real (env.uid) rămâne autorul în istoric
        comanda.sudo().write({
            "exceptie_avans_aprobata": True,
            "exceptie_avans_motiv": motiv,
            "exceptie_avans_aprobat_de": self.env.user.id,
            "exceptie_avans_data": acum,
        })
        comanda.message_post(body=Markup(
            "<p><b>%s</b></p><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>"
        ) % (
            _("Excepție de avans aprobată"),
            _("Aprobat de: %s", self.env.user.name),
            _("Data: %s", fields.Datetime.to_string(fields.Datetime.context_timestamp(self, acum))),
            _("Motiv: %s", motiv),
            _("Achitat la aprobare: %(p)s%% (%(s)s din %(t)s %(m)s)",
              p=fmt_ro(comanda._procent_afisat()), s=fmt_ro(comanda.suma_achitata),
              t=fmt_ro(comanda.amount_total), m=comanda.currency_id.name),
        ))
        return {"type": "ir.actions.act_window_close"}
