from odoo import api, fields, models

from .tools import GROUP_CONTABIL, is_teren


class AccountJournal(models.Model):
    _inherit = "account.journal"

    mobila_nord_teren = fields.Boolean(
        string="Numerar – teren",
        help="Jurnalul de numerar încasat în teren (Montator, Producție). Încasările din el "
        "apar ca „de primit” până la „Confirmă primirea” (R12).",
    )

    @api.model
    def _mobila_nord_jurnale_permise(self, company=None):
        """R11 – jurnalele în care utilizatorul curent poate încasa pe o comandă:
        Producția și Montatorul doar Numerar – teren; Vânzări doar numerar (oficiu sau teren);
        Contabilul numerar și bancă."""
        company = company or self.env.company
        jurnale = self.sudo().search([
            ("company_id", "=", company.id), ("type", "in", ("cash", "bank")), ("active", "=", True),
        ])
        user = self.env.user
        if user.has_group(GROUP_CONTABIL):
            return jurnale
        if is_teren(user):
            return jurnale.filtered("mobila_nord_teren")
        return jurnale.filtered(lambda j: j.type == "cash")
