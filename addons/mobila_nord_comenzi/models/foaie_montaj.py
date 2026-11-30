from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from .tools import GROUP_MONTATOR, GROUP_PRODUCTIE, is_teren

# Câmpurile foii care se scriu pe comandă (sudo), pe rol (spec. 3)
CAMPURI_PRODUCTIE = {"termen_productie", "montator_id", "data_montaj", "nota_montaj", "poze_montaj_ids"}
CAMPURI_MONTATOR = {"nota_montaj", "poze_montaj_ids"}
CAMPURI_COMANDA = ("termen_productie", "montator_id", "data_montaj", "nota_montaj")



class FoaieMontaj(models.Model):
    """Foaia de montaj (varianta A): 1:1 cu comanda, pentru Producție și Montator, care nu au acces
    la comandă. Arată doar datele de lucru, fără prețuri; datele comenzii se citesc cu sudo."""

    _name = "mobila_nord.foaie_montaj"
    _description = "Foaie de montaj"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "termen_productie, id desc"

    comanda_id = fields.Many2one(
        "sale.order", string="Comandă", required=True, readonly=True, index=True, ondelete="cascade",
    )
    _comanda_unica = models.Constraint("unique(comanda_id)", "O comandă are o singură foaie de montaj.")

    # stocate (pentru reguli de acces, filtre, ordine); citite din comandă ca superutilizator
    name = fields.Char(related="comanda_id.name", store=True, string="Număr comandă")
    company_id = fields.Many2one(related="comanda_id.company_id", store=True)
    etapa_id = fields.Many2one(related="comanda_id.etapa_id", store=True, string="Etapă")
    etapa_cod = fields.Selection(related="comanda_id.etapa_id.cod", store=True, string="Cod etapă")
    termen_productie = fields.Date(
        string="Termen producție", compute="_compute_din_comanda", inverse="_inverse_spre_comanda",
        store=True, readonly=False,
    )
    montator_id = fields.Many2one(
        "res.users", string="Montator", compute="_compute_din_comanda", inverse="_inverse_spre_comanda",
        store=True, readonly=False, index=True,
        domain=lambda self: [("all_group_ids", "in", self.env.ref(GROUP_MONTATOR).ids)],
    )
    data_montaj = fields.Date(
        string="Data montajului", compute="_compute_din_comanda", inverse="_inverse_spre_comanda",
        store=True, readonly=False,
    )
    nota_montaj = fields.Text(
        string="Notă", compute="_compute_din_comanda", inverse="_inverse_spre_comanda",
        store=True, readonly=False,
    )

    # doar afișare (calculate cu sudo, nestocate)
    client_nume = fields.Char(string="Client", compute="_compute_date_lucru", compute_sudo=True)
    client_telefon = fields.Char(string="Telefon", compute="_compute_date_lucru", compute_sudo=True)
    adresa_montaj = fields.Text(string="Adresa apartamentului", compute="_compute_date_lucru", compute_sudo=True)
    tip_mobila = fields.Selection(related="comanda_id.tip_mobila")  # related: citit ca superutilizator
    dimensiuni = fields.Text(compute="_compute_date_lucru", compute_sudo=True)
    data_masurare = fields.Date(string="Data măsurării", compute="_compute_date_lucru", compute_sudo=True)
    currency_id = fields.Many2one("res.currency", compute="_compute_date_lucru", compute_sudo=True)
    de_incasat = fields.Monetary(string="De încasat", compute="_compute_date_lucru", compute_sudo=True)
    poze_masurare_ids = fields.Many2many(
        "ir.attachment", string="Poze măsurare", compute="_compute_date_lucru", compute_sudo=True,
    )
    fisiere_proiect_ids = fields.Many2many(
        "ir.attachment", string="Fișiere proiect", compute="_compute_date_lucru", compute_sudo=True,
    )
    poze_montaj_ids = fields.Many2many(
        "ir.attachment", string="Poze montaj", compute="_compute_date_lucru", compute_sudo=True,
        inverse="_inverse_poze_montaj", readonly=False,
    )

    poate_planifica = fields.Boolean(compute="_compute_poate_planifica")

    @api.depends_context("uid")
    def _compute_poate_planifica(self):
        # Montatorul nu schimbă termenul, montatorul sau data montajului (le stabilește Producția)
        self.poate_planifica = not self.env.user.has_group(GROUP_MONTATOR) or self.env.user.has_group(GROUP_PRODUCTIE)

    @api.depends(*(f"comanda_id.{f}" for f in CAMPURI_COMANDA))
    def _compute_din_comanda(self):
        for foaie in self:
            comanda = foaie.comanda_id.sudo()
            for camp in CAMPURI_COMANDA:
                foaie[camp] = comanda[camp]

    def _inverse_spre_comanda(self):
        for foaie in self:
            vals = {camp: foaie[camp] for camp in CAMPURI_COMANDA if foaie.comanda_id.sudo()[camp] != foaie[camp]}
            if vals:
                if "montator_id" in vals:
                    vals["montator_id"] = vals["montator_id"].id
                # sudo: Producția nu are drept pe comandă; autorul din istoric rămâne utilizatorul real
                foaie.comanda_id.sudo().write(vals)

    @api.depends("comanda_id")
    def _compute_date_lucru(self):
        for foaie in self:
            comanda = foaie.comanda_id
            client = comanda.partner_id
            adresa = comanda.partner_shipping_id or client
            foaie.client_nume = client.name
            foaie.client_telefon = client.phone or client.commercial_partner_id.phone
            foaie.adresa_montaj = adresa._display_address(without_name=True).strip() if adresa else False
            foaie.dimensiuni = comanda.dimensiuni
            foaie.data_masurare = comanda.data_masurare
            foaie.currency_id = comanda.currency_id
            foaie.de_incasat = max(comanda.rest_de_plata, 0.0) if comanda.state == "sale" else 0.0
            foaie.poze_masurare_ids = comanda.poze_masurare_ids
            foaie.fisiere_proiect_ids = comanda.fisiere_proiect_ids
            foaie.poze_montaj_ids = comanda.poze_montaj_ids

    def _inverse_poze_montaj(self):
        for foaie in self:
            foaie.comanda_id.sudo().poze_montaj_ids = foaie.poze_montaj_ids

    # ------------------------------------------------------------ drepturi pe câmp
    def write(self, vals):
        if not self.env.su:
            user = self.env.user
            if user.has_group(GROUP_PRODUCTIE):
                permise = CAMPURI_PRODUCTIE
            elif user.has_group(GROUP_MONTATOR):
                permise = CAMPURI_MONTATOR
            else:
                permise = set()
                if set(vals) & (CAMPURI_PRODUCTIE | CAMPURI_MONTATOR):
                    # biroul modifică direct comanda; pe foaie doar cine poate scrie comanda
                    self.comanda_id.check_access("write")
                    permise = CAMPURI_PRODUCTIE
            interzise = set(vals) & (CAMPURI_PRODUCTIE | CAMPURI_MONTATOR) - permise
            if interzise:
                nume = ", ".join(self._fields[c].string for c in sorted(interzise))
                raise AccessError(_("Nu puteți modifica pe foaia de montaj: %s.", nume))
        return super().write(vals)

    # ------------------------------------------------------------ acțiuni
    def _verifica_acces_teren(self):
        """Foaia trebuie să fie vizibilă utilizatorului (regulile de acces pe foaie)."""
        self.check_access("read")

    def action_urmatoarea_etapa(self):
        """Producția: Producție → Montaj; Montatorul: Montaj → Finalizat (R1, R6, R7, R8).
        Mutarea se face cu sudo, dar regulile se verifică pentru utilizatorul real."""
        self.ensure_one()
        self._verifica_acces_teren()
        comanda = self.comanda_id.sudo()
        comanda.action_urmatoarea_etapa()
        if self.search_count([("id", "=", self.id)]):
            return True
        # Foaia nu mai e vizibilă (ex. Montatorul după Finalizat): înapoi la listă, cu notificare,
        # în loc de eroarea de acces la reîncărcarea formularului. Acțiunea se trimite prin xmlid:
        # clientul web o încarcă din /web/action/load și afișează textul de ajutor ca HTML
        # (un dicționar trimis direct ar afișa etichetele HTML). target="main" e pe acțiune.
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "message": _("Comanda %(comanda)s a trecut în %(etapa)s.", comanda=comanda.name, etapa=comanda.etapa_id.name),
                "type": "success",
                "sticky": False,
                "next": "mobila_nord_comenzi.action_foaie_montaj",
            },
        }

    def action_incaseaza(self):
        self.ensure_one()
        self._verifica_acces_teren()
        return {
            "type": "ir.actions.act_window",
            "name": _("Încasează"),
            "res_model": "mobila_nord.incasare.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_comanda_id": self.comanda_id.id},
        }

    def action_deschide_comanda(self):
        """Din foaie spre comandă (doar pentru birou: Vânzări, Manager, Contabil)."""
        self.ensure_one()
        self.comanda_id.check_access("read")
        return {
            "type": "ir.actions.act_window",
            "res_model": "sale.order",
            "res_id": self.comanda_id.id,
            "view_mode": "form",
        }

    @api.model
    def _teren(self):
        return is_teren(self.env.user)
