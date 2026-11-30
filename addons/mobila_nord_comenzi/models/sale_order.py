import math

from dateutil.relativedelta import relativedelta
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .account_payment import STARI_PLATA_ACHITAT  # paid, reconciled (draft/canceled/rejected nu)
from .res_config_settings import LUNI_REFUZ_IMPLICIT, PARAM_LUNI_REFUZ
from .tools import (
    GROUP_MANAGER,
    GROUP_MONTATOR,
    GROUP_PRODUCTIE,
    GROUP_VANZARI,
    fmt_ro,
    is_import_initial,
)

# Activitățile automate (base_automation) pe foaia de montaj, pe etapă
TIPURI_ACTIVITATE = {
    "productie": "mobila_nord_comenzi.activitate_productie",
    "montaj": "mobila_nord_comenzi.activitate_montaj",
}

# Context folosit doar împreună cu sudo: etapa se schimbă fără R1/R2 (readucerea la Ofertă)
CTX_ETAPA_SISTEM = "mobila_nord_etapa_sistem"

# Câmpuri care se setează doar prin butoanele dedicate (sau la importul inițial de Administrator).
CAMPURI_PROTEJATE = {
    "exceptie_avans_aprobata",
    "exceptie_avans_motiv",
    "exceptie_avans_aprobat_de",
    "exceptie_avans_data",
    "finalizat_cu_rest",
    "motiv_finalizare_cu_rest",
    "data_finalizare",
    "motiv_refuz_id",
    "nota_refuz",
    "data_refuz",
    "refuzat_de",
}


class SaleOrder(models.Model):
    _inherit = "sale.order"

    # ---------------------------------------------------------------- etapă
    etapa_id = fields.Many2one(
        "mobila_nord.etapa",
        string="Etapă",
        required=True,
        tracking=True,
        index=True,
        copy=False,
        ondelete="restrict",
        default=lambda self: self.env["mobila_nord.etapa"]._get_by_cod("masurare"),
        group_expand="_read_group_etapa_ids",
    )
    etapa_cod = fields.Selection(related="etapa_id.cod", string="Cod etapă")
    tip_mobila = fields.Selection(
        [("bucatarie", "Bucătărie"), ("dulap", "Dulap"), ("altele", "Altele")],
        string="Tip mobilă",
        required=True,
    )
    tip_client = fields.Selection(
        string="Tip client",
        related="partner_id.commercial_partner_id.tip_client",
        store=True,
    )

    # ------------------------------------------------------------- măsurare
    masurator_id = fields.Many2one(
        "res.users",
        string="Măsurător",
        compute="_compute_masurator_id",
        store=True,
        readonly=False,
        domain=lambda self: [("all_group_ids", "in", self.env.ref(GROUP_VANZARI).id)],
    )
    data_masurare = fields.Datetime(string="Data măsurării")
    dimensiuni = fields.Text(string="Dimensiuni")
    poze_masurare_ids = fields.Many2many(
        "ir.attachment",
        "mobila_nord_sale_order_poze_masurare_rel",
        "order_id",
        "attachment_id",
        string="Poze măsurare",
    )

    # -------------------------------------------------------- proiect, contract
    fisiere_proiect_ids = fields.Many2many(
        "ir.attachment",
        "mobila_nord_sale_order_fisiere_proiect_rel",
        "order_id",
        "attachment_id",
        string="Fișiere proiect",
    )
    contract_semnat_ids = fields.Many2many(
        "ir.attachment",
        "mobila_nord_sale_order_contract_semnat_rel",
        "order_id",
        "attachment_id",
        string="Contract semnat",
        help="Scanarea contractului olograf (PF) sau fișierul semnat din mSign (PJ). "
        "Se păstrează fără termen de ștergere.",
    )

    # --------------------------------------------------- producție și montaj
    termen_productie = fields.Date(string="Termen producție")
    montator_id = fields.Many2one(
        "res.users", string="Montator", tracking=True,
        domain=lambda self: [("all_group_ids", "in", self.env.ref("mobila_nord_comenzi.group_montator").ids)],
    )
    data_montaj = fields.Date(string="Data montajului")
    poze_montaj_ids = fields.Many2many(
        "ir.attachment",
        "mobila_nord_sale_order_poze_montaj_rel",
        "order_id",
        "attachment_id",
        string="Poze montaj",
    )
    nota_montaj = fields.Text(string="Notă montaj")

    # ------------------------------------------------------------ excepții
    exceptie_avans_aprobata = fields.Boolean(
        string="Excepție de avans aprobată", readonly=True, copy=False, tracking=True
    )
    exceptie_avans_motiv = fields.Text(string="Motivul excepției de avans", readonly=True, copy=False)
    exceptie_avans_aprobat_de = fields.Many2one(
        "res.users", string="Excepție aprobată de", readonly=True, copy=False
    )
    exceptie_avans_data = fields.Datetime(string="Data aprobării excepției", readonly=True, copy=False)
    data_finalizare = fields.Date(string="Data finalizării", readonly=True, copy=False, tracking=True)
    finalizat_cu_rest = fields.Boolean(string="Finalizat cu rest", readonly=True, copy=False, tracking=True)
    motiv_finalizare_cu_rest = fields.Text(
        string="Motivul finalizării cu rest", readonly=True, copy=False
    )

    # ------------------------------------------------------------ refuz (R13)
    motiv_refuz_id = fields.Many2one(
        "mobila_nord.motiv_refuz", string="Motiv refuz", readonly=True, copy=False,
        tracking=True, ondelete="restrict",
    )
    nota_refuz = fields.Text(string="Notă refuz", readonly=True, copy=False)
    data_refuz = fields.Date(string="Data refuzului", readonly=True, copy=False, tracking=True)
    refuzat_de = fields.Many2one("res.users", string="Refuz înregistrat de", readonly=True, copy=False)
    refuz_vechi = fields.Boolean(
        string="Refuzată de mult",
        compute="_compute_refuz_vechi",
        search="_search_refuz_vechi",
        help="Refuzată de mai mult de X luni (X din Setări → Vânzări → Comenzi mobilă).",
    )

    # ------------------------------------------------------------ contract (PDF)
    procent_avans_contract = fields.Float(compute="_compute_avans_contract", string="Avans contract (%)")
    suma_avans_contract = fields.Monetary(compute="_compute_avans_contract", string="Avans contract")
    rest_dupa_avans_contract = fields.Monetary(compute="_compute_avans_contract", string="Rest după avans")

    # ------------------------------------------------------------ foaia de montaj (1:1)
    foaie_montaj_ids = fields.One2many("mobila_nord.foaie_montaj", "comanda_id", string="Foi de montaj")
    foaie_montaj_id = fields.Many2one(
        "mobila_nord.foaie_montaj", string="Foaie de montaj", compute="_compute_foaie_montaj_id",
    )

    # ------------------------------------------------------------ încasări
    incasare_ids = fields.One2many("account.payment", "comanda_id", string="Încasări")
    suma_achitata = fields.Monetary(
        string="Achitat", compute="_compute_achitat", store=True, compute_sudo=True
    )
    rest_de_plata = fields.Monetary(
        string="Rest de plată", compute="_compute_achitat", store=True, compute_sudo=True
    )
    procent_achitat = fields.Float(
        string="% achitat", compute="_compute_achitat", store=True, compute_sudo=True,
        help="Stocat fără rotunjire: 49,995% nu trebuie să apară ca 50%.",
    )
    avans_insuficient = fields.Boolean(
        string="Sub avansul minim",
        compute="_compute_avans_insuficient",
        search="_search_avans_insuficient",
        help="Comanda are achitat mai puțin decât procentul minim al etapei Producție.",
    )

    # ------------------------------------------------------------ tablou (kanban)
    responsabil_etapa_id = fields.Many2one(
        "res.users", string="Responsabil etapă", compute="_compute_tablou",
        help="Măsurare/Proiect: măsurătorul; Producție: vânzătorul; Montaj: montatorul; Finalizat: vânzătorul.",
    )
    data_relevanta = fields.Date(
        string="Data relevantă", compute="_compute_tablou",
        help="Măsurare/Proiect: data măsurării; Producție: termenul; Montaj: data montajului; Finalizat: data finalizării.",
    )
    fara_contract = fields.Boolean(
        string="Fără contract semnat", compute="_compute_tablou", search="_search_fara_contract",
    )

    # ------------------------------------------------------------ tablou: antetul coloanelor
    @api.model
    def web_read_group(self, domain, groupby, aggregates=(), limit=None, offset=0, order=None, **kwargs):
        """Kanbanul „Comenzi mobilă” (context `mobila_nord_tablou`, grupat pe etapă): titlul coloanei
        arată numărul de comenzi și suma „Rest de plată”, ex. „Producție (3) · 93 300 MDL” (spec. 6.1).
        Coloanele pliate primesc doar suma (Odoo afișează singur numărul în paranteză).
        Doar în kanban (`auto_unfold`): în listă grupurile au deja numărul și totalurile pe coloane."""
        tablou = (
            self.env.context.get("mobila_nord_tablou") and kwargs.get("auto_unfold")
            and list(groupby)[:1] == ["etapa_id"]
        )
        if tablou and "rest_de_plata:sum" not in aggregates:
            aggregates = [*aggregates, "rest_de_plata:sum"]
        rezultat = super().web_read_group(domain, groupby, aggregates, limit, offset, order, **kwargs)
        if tablou:
            moneda = self.env.company.currency_id.name
            for grup in rezultat.get("groups", []):
                etapa = grup.get("etapa_id")
                if not etapa:
                    continue
                suma = f"{fmt_ro(grup.get('rest_de_plata:sum') or 0.0)} {moneda}"
                # web_read_group scoate „__fold”: o coloană deschisă are „__records”
                pliata = "__records" not in grup and "__groups" not in grup
                titlu = f"{etapa[1]} · {suma}" if pliata else f"{etapa[1]} ({grup.get('__count', 0)}) · {suma}"
                grup["etapa_id"] = (etapa[0], titlu)
        return rezultat

    # ------------------------------------------------------------ compute
    @api.model
    def _read_group_etapa_ids(self, etape, domain):
        return self.env["mobila_nord.etapa"].search([])

    @api.depends("user_id")
    def _compute_masurator_id(self):
        for order in self:
            if not order.masurator_id:
                order.masurator_id = order.user_id

    @api.depends(
        "amount_total",
        "currency_id",
        "incasare_ids.state",
        "incasare_ids.amount",
        "incasare_ids.payment_type",
        "incasare_ids.currency_id",
    )
    def _compute_achitat(self):
        for order in self:
            total = 0.0
            for plata in order.incasare_ids:
                if plata.state not in STARI_PLATA_ACHITAT:
                    continue
                suma = plata.currency_id._convert(
                    plata.amount,
                    order.currency_id or plata.currency_id,
                    order.company_id or self.env.company,
                    plata.date or fields.Date.context_today(order),
                )
                total += suma if plata.payment_type == "inbound" else -suma
            order.suma_achitata = total
            order.rest_de_plata = order.amount_total - total
            order.procent_achitat = (total / order.amount_total * 100.0) if order.amount_total else 0.0

    @api.depends("amount_total")
    def _compute_avans_contract(self):
        procent = self.env["mobila_nord.etapa"]._get_by_cod("productie").procent_minim_achitat
        for order in self:
            order.procent_avans_contract = procent
            order.suma_avans_contract = order._suma_minima(procent)
            order.rest_dupa_avans_contract = order.amount_total - order.suma_avans_contract

    @api.depends("foaie_montaj_ids")
    def _compute_foaie_montaj_id(self):
        for order in self:
            order.foaie_montaj_id = order.foaie_montaj_ids[:1]

    def _asigura_foaie_montaj(self):
        """Fiecare comandă are foaia ei de montaj (creată cu sudo; e o vedere asupra comenzii)."""
        fara = self.sudo().filtered(lambda o: not o.foaie_montaj_ids)
        if fara:
            self.env["mobila_nord.foaie_montaj"].sudo().create([{"comanda_id": o.id} for o in fara])

    @api.depends("etapa_id", "masurator_id", "montator_id", "user_id", "data_masurare",
                 "termen_productie", "data_montaj", "data_finalizare", "contract_semnat_ids")
    def _compute_tablou(self):
        for order in self:
            cod = order.etapa_id.cod
            if cod in ("masurare", "proiect"):
                order.responsabil_etapa_id = order.masurator_id
                order.data_relevanta = order.data_masurare and order.data_masurare.date()
            elif cod == "productie":
                order.responsabil_etapa_id = order.user_id
                order.data_relevanta = order.termen_productie
            elif cod == "montaj":
                order.responsabil_etapa_id = order.montator_id
                order.data_relevanta = order.data_montaj
            else:
                order.responsabil_etapa_id = order.user_id
                order.data_relevanta = order.data_finalizare
            order.fara_contract = not order.contract_semnat_ids

    @staticmethod
    def _cauta_adevarat(operator, value):
        """Pentru un câmp boolean calculat: True dacă domeniul cere valoarea True, False dacă cere
        False, None dacă operatorul nu e suportat. Odoo 20 normalizează `= False` la `not in [True]`."""
        if operator == "in":
            return True in value
        if operator == "not in":
            return True not in value
        if operator in ("=", "!=") and isinstance(value, bool):
            return value if operator == "=" else not value
        return None

    def _search_fara_contract(self, operator, value):
        cauta = self._cauta_adevarat(operator, value)
        if cauta is None:
            return NotImplemented
        return [("contract_semnat_ids", "=" if cauta else "!=", False)]

    def _search_avans_insuficient(self, operator, value):
        """Sub procentul minim al etapei Producție (pe totalul > 0), ca filtrul din tablou."""
        cauta = self._cauta_adevarat(operator, value)
        if cauta is None:
            return NotImplemented
        minim = self.env["mobila_nord.etapa"]._get_by_cod("productie").procent_minim_achitat
        domeniu = [("amount_total", ">", 0), ("procent_achitat", "<", minim)]
        return domeniu if cauta else ["!", "&", *domeniu]

    @api.depends("procent_achitat", "amount_total")
    def _compute_avans_insuficient(self):
        minim = self.env["mobila_nord.etapa"]._get_by_cod("productie").procent_minim_achitat
        for order in self:
            order.avans_insuficient = order._sub_minim(minim)

    @api.model
    def _data_limita_refuz(self):
        luni = self.env["ir.config_parameter"].sudo().get_int(PARAM_LUNI_REFUZ) or LUNI_REFUZ_IMPLICIT
        return fields.Date.context_today(self) - relativedelta(months=luni)

    @api.depends("data_refuz")
    def _compute_refuz_vechi(self):
        limita = self._data_limita_refuz()
        for order in self:
            order.refuz_vechi = bool(order.data_refuz) and order.data_refuz < limita

    def _search_refuz_vechi(self, operator, value):
        if operator not in ("=", "!=") or not isinstance(value, bool):
            return NotImplemented
        domeniu = [("data_refuz", "!=", False), ("data_refuz", "<", self._data_limita_refuz())]
        if (operator == "=") == value:
            return domeniu
        return ["!", "&", *domeniu]

    # ------------------------------------------------------------ helpers
    def _suma_minima(self, procent):
        self.ensure_one()
        return self.currency_id.round(self.amount_total * procent / 100.0)

    def _procent_afisat(self):
        """Procentul achitat trunchiat la 2 zecimale (nu rotunjit), pentru mesaje."""
        self.ensure_one()
        return math.floor(self.procent_achitat * 100 + 1e-6) / 100

    def _sub_minim(self, procent):
        """True dacă suma achitată e sub `procent` % din total."""
        self.ensure_one()
        if not procent:
            return False
        currency = self.currency_id or self.env.company.currency_id
        return currency.compare_amounts(self.suma_achitata, self._suma_minima(procent)) < 0

    def _este_manager(self):
        return self.env.user.has_group(GROUP_MANAGER)

    @api.model
    def _etape_ordonate(self):
        return self.env["mobila_nord.etapa"].sudo().search([])

    # ------------------------------------------------------------ ORM
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._verifica_montator(vals)
        import_initial = is_import_initial(self.env)
        if not import_initial and not self.env.su:
            prima = self._etape_ordonate()[:1]
            for vals in vals_list:
                protejate = CAMPURI_PROTEJATE & set(vals)
                if protejate:
                    raise AccessError(_(
                        "Câmpurile de excepție și finalizare se completează doar prin butoanele dedicate."
                    ))
                if vals.get("etapa_id") and vals["etapa_id"] != prima.id:
                    raise UserError(_(
                        "O comandă nouă pornește întotdeauna în etapa „%(etapa)s”.", etapa=prima.name
                    ))
        orders = super().create(vals_list)
        orders._asigura_foaie_montaj()
        if import_initial:
            for order in orders:
                order.message_post(body=_("Importată inițial (etapa: %s).", order.etapa_id.name))
        return orders

    def _verifica_montator(self, vals):
        """Montatorul comenzii e doar un utilizator din grupul Montator, pe orice cale (formular,
        foaie de montaj cu sudo, import, editare în masă). Se verifică doar când câmpul se scrie,
        ca valorile vechi invalide să nu blocheze salvarea altor câmpuri."""
        if not vals.get("montator_id"):
            return
        user = self.env["res.users"].sudo().browse(vals["montator_id"])
        if not user.has_group(GROUP_MONTATOR):
            raise ValidationError(_(
                "„%s” nu poate fi montator: alegeți un utilizator cu rolul Montator.", user.name
            ))

    def write(self, vals):
        self._verifica_montator(vals)
        import_initial = is_import_initial(self.env)
        if not import_initial and not self.env.su and CAMPURI_PROTEJATE & set(vals):
            raise AccessError(_(
                "Câmpurile de excepție și finalizare se completează doar prin butoanele dedicate."
            ))
        if not import_initial and not self.env.su:
            # Un singur punct de control pentru „Anulează” / „Transformă în ofertă”, anularea în
            # masă și scrierea directă a stării. Asistenții R13 trec cu sudo (autorul rămâne real).
            if vals.get("state") == "cancel":
                self._verifica_anulare()
            elif vals.get("state") == "draft":
                self._verifica_readucere_la_oferta()
        if "etapa_id" not in vals or import_initial or (self.env.su and self.env.context.get(CTX_ETAPA_SISTEM)):
            res = super().write(vals)
            if "montator_id" in vals:
                # montator schimbat în Montaj: activitatea trece la noul montator
                self.filtered(lambda o: o.etapa_id.cod == "montaj").planifica_activitate_etapa()
            return res

        etapa_noua = self.env["mobila_nord.etapa"].sudo().browse(vals["etapa_id"])
        vechi = {order.id: order.etapa_id for order in self}
        if etapa_noua.cod == "finalizat" and "data_finalizare" not in vals:
            vals = dict(vals, data_finalizare=fields.Date.context_today(self))
        res = super().write(vals)
        for order in self:
            etapa_veche = vechi[order.id]
            if etapa_veche != etapa_noua:
                order._verifica_tranzitie(etapa_veche, etapa_noua)
                order._inchide_activitati_etapa(etapa_veche)
                if etapa_veche.cod == "finalizat" and order.finalizat_cu_rest:
                    order.sudo().write({"finalizat_cu_rest": False})
        return res

    # ------------------------------------------------------------ reguli
    def _verifica_tranzitie(self, etapa_veche, etapa_noua):
        """R1, R2, R8 (rol) și condițiile de intrare R3, R5, R6, R7. Se apelează după scriere:
        o excepție anulează toată tranzacția."""
        self.ensure_one()
        etape = list(self._etape_ordonate())
        pas = etape.index(etapa_noua) - etape.index(etapa_veche)

        # R1 – doar etapa imediat următoare; R2 – înapoi doar Managerul, câte o etapă
        if pas < 0:
            if not self._este_manager():
                raise UserError(_(
                    "Doar Managerul poate muta o comandă la o etapă anterioară (%(din)s → %(spre)s).",
                    din=etapa_veche.name, spre=etapa_noua.name,
                ))
            if pas != -1:
                raise UserError(_("Managerul poate muta o comandă înapoi doar cu o etapă."))
            return
        if pas != 1:
            raise UserError(_(
                "Comanda poate avansa doar la etapa imediat următoare: din „%(din)s” urmează „%(urm)s”, nu „%(spre)s”.",
                din=etapa_veche.name, urm=etape[etape.index(etapa_veche) + 1].name,
                spre=etapa_noua.name,
            ))

        # R8 – cine poate avansa comenzile
        if not self._poate_avansa(etapa_veche, etapa_noua):
            raise AccessError(_(
                "Nu aveți dreptul să mutați comanda din „%(din)s” în „%(spre)s”.",
                din=etapa_veche.name, spre=etapa_noua.name,
            ))

        verificare = getattr(self, f"_verifica_intrare_{etapa_noua.cod}", None)
        if verificare:
            verificare(etapa_noua)

    def _poate_avansa(self, etapa_veche, etapa_noua):
        """R8 (spec. 3): Manager și Vânzări mută înainte orice etapă; Producția doar
        Producție → Montaj; Montatorul doar Montaj → Finalizat, pe comenzile lui. Contabilul nu."""
        user = self.env.user
        if user.has_group(GROUP_MANAGER) or user.has_group(GROUP_VANZARI):
            return True
        tranzitie = (etapa_veche.cod, etapa_noua.cod)
        if tranzitie == ("productie", "montaj") and user.has_group(GROUP_PRODUCTIE):
            return True
        if tranzitie == ("montaj", "finalizat") and user.has_group(GROUP_MONTATOR):
            return self.montator_id == user
        return False

    # ------------------------------------------------------------ activități (base_automation)
    def planifica_activitate_etapa(self):
        """Apelată de regulile de automatizare (data/automatizari_data.xml) la intrarea în etapă:
        Producție → câte o activitate pentru fiecare utilizator Producție;
        Montaj → o activitate pentru montatorul desemnat. Activitatea e pe foaia de montaj
        (Producția și Montatorul nu au acces la comandă). Idempotentă."""
        for order in self.sudo():
            foaie = order.foaie_montaj_id
            cod = order.etapa_id.cod
            if not foaie or cod not in TIPURI_ACTIVITATE:
                continue
            tip = self.env.ref(TIPURI_ACTIVITATE[cod])
            if cod == "productie":
                users = self.env.ref(GROUP_PRODUCTIE).sudo().all_user_ids.filtered(lambda u: u.active and not u.share)
                rezumat = _("Producție: stabiliți termenul și montatorul (%s)", order.name)
                termen = order.termen_productie
            else:
                users = order.montator_id
                rezumat = _("Montaj: %s", order.name)
                termen = order.data_montaj
            existente = foaie.activity_ids.filtered(lambda a: a.activity_type_id == tip)
            # montator schimbat: activitatea vechiului montator se închide
            (existente - existente.filtered(lambda a: a.user_id in users)).action_feedback(
                feedback=_("Montatorul s-a schimbat.")
            )
            for user in users - existente.user_id:
                foaie.activity_schedule(
                    activity_type_id=tip.id, summary=rezumat, user_id=user.id,
                    date_deadline=termen or fields.Date.context_today(self),
                )
        return True

    def _inchide_activitati_etapa(self, etapa_veche):
        """La ieșirea din etapă, activitățile automate ale etapei se marchează efectuate,
        cu mesaj în istoricul foii (nu rămân în lista utilizatorului)."""
        tip_xmlid = TIPURI_ACTIVITATE.get(etapa_veche.cod)
        if not tip_xmlid:
            return
        tip = self.env.ref(tip_xmlid)
        for order in self.sudo():
            activitati = order.foaie_montaj_id.activity_ids.filtered(lambda a: a.activity_type_id == tip)
            if activitati:
                activitati.action_feedback(feedback=_(
                    "Închisă automat: comanda a trecut din „%(din)s” în „%(spre)s”.",
                    din=etapa_veche.name, spre=order.etapa_id.name,
                ))

    def _verifica_intrare_proiect(self, etapa):
        """R3 – ieșirea din Măsurare."""
        lipsa = []
        if not self.masurator_id:
            lipsa.append(_("măsurătorul"))
        if not (self.dimensiuni or "").strip():
            lipsa.append(_("dimensiunile"))
        if not self.poze_masurare_ids:
            lipsa.append(_("cel puțin o poză de la măsurare"))
        if lipsa:
            raise ValidationError(_(
                "Comanda %(comanda)s nu poate trece în Proiect. Lipsesc: %(lipsa)s.",
                comanda=self.name, lipsa=", ".join(lipsa),
            ))

    def _verifica_intrare_productie(self, etapa):
        """R5 – intrarea în Producție."""
        if self.state != "sale":
            raise ValidationError(_(
                "Comanda %s nu poate intra în Producție: comanda nu este confirmată (contract semnat).",
                self.name,
            ))
        if self.currency_id.is_zero(self.amount_total) or self.amount_total < 0:
            raise ValidationError(_(
                "Comanda %s nu poate intra în Producție: totalul comenzii trebuie să fie mai mare decât 0.",
                self.name,
            ))
        minim = etapa.procent_minim_achitat
        if self._sub_minim(minim) and not self.exceptie_avans_aprobata:
            lipsa = self._suma_minima(minim) - self.suma_achitata
            raise ValidationError(_(
                "Comanda nu poate intra în Producție: achitat %(achitat)s%% din minim %(minim)s%%. "
                "Mai trebuie încasat %(lipsa)s %(moneda)s sau aprobată o excepție.",
                achitat=fmt_ro(self._procent_afisat()), minim=fmt_ro(minim),
                lipsa=fmt_ro(lipsa), moneda=self.currency_id.name,
            ))

    def _verifica_intrare_montaj(self, etapa):
        """R6 – intrarea în Montaj."""
        if not self.montator_id:
            raise ValidationError(_(
                "Comanda %s nu poate intra în Montaj: alegeți montatorul.", self.name
            ))
        self._verifica_procent_generic(etapa)

    def _verifica_intrare_finalizat(self, etapa):
        """R7 – intrarea în Finalizat."""
        if self._sub_minim(etapa.procent_minim_achitat) and not self.finalizat_cu_rest:
            rest = fmt_ro(self.rest_de_plata)
            if self._este_manager():
                raise ValidationError(_(
                    "Comanda %(comanda)s are rest de plată %(rest)s %(moneda)s. Pentru a o finaliza cu rest, "
                    "folosiți butonul „Finalizează cu rest” și completați motivul.",
                    comanda=self.name, rest=rest, moneda=self.currency_id.name,
                ))
            raise ValidationError(_(
                "Comanda %(comanda)s nu poate fi finalizată: mai este de încasat %(rest)s %(moneda)s.",
                comanda=self.name, rest=rest, moneda=self.currency_id.name,
            ))

    def _verifica_intrare_masurare(self, etapa):
        self._verifica_procent_generic(etapa)

    def _verifica_procent_generic(self, etapa):
        if self._sub_minim(etapa.procent_minim_achitat):
            raise ValidationError(_(
                "Comanda %(comanda)s nu poate intra în %(etapa)s: achitat %(achitat)s%% din minim %(minim)s%%.",
                comanda=self.name, etapa=etapa.name,
                achitat=fmt_ro(self._procent_afisat()), minim=fmt_ro(etapa.procent_minim_achitat),
            ))

    # R4 – confirmare doar cu contract semnat
    def _confirmation_error_message(self):
        error = super()._confirmation_error_message()
        if error:
            return error
        if not self.contract_semnat_ids:
            return _(
                "Comanda %s nu poate fi confirmată: încărcați contractul semnat la „Contract semnat”.",
                self.name,
            )
        return False

    # R10 – clientul trebuie să aibă telefon și „Tip client”
    @api.constrains("partner_id")
    def _check_client_mobila(self):
        for order in self:
            partner = order.partner_id.sudo()
            lipsa = []
            if not (partner.phone or partner.commercial_partner_id.phone):
                lipsa.append(_("telefonul"))
            if not partner.commercial_partner_id.tip_client:
                lipsa.append(_("„Tip client” (persoană fizică / juridică)"))
            if lipsa:
                raise ValidationError(_(
                    "Comanda nu poate fi salvată. La clientul „%(client)s” lipsesc: %(lipsa)s.\n"
                    "Deschideți clientul din câmpul „Client” (săgeata de lângă nume), completați "
                    "datele și salvați din nou comanda.",
                    client=partner.commercial_partner_id.display_name, lipsa=", ".join(lipsa),
                ))

    # Fără factură pentru PF (bon fiscal de la casa de marcat, spec. 1 și R14)
    def _verifica_facturare_pj(self):
        pf = self.filtered(lambda o: o.tip_client == "pf")
        if pf:
            raise UserError(_(
                "Comenzile pentru persoane fizice nu se facturează în Odoo (documentul fiscal e bonul "
                "de la casa de marcat): %s.", ", ".join(pf.mapped("name")),
            ))

    def _create_invoices(self, final=False, grouped=False):
        self._verifica_facturare_pj()
        return super()._create_invoices(final=final, grouped=grouped)

    # ------------------------------------------------------------ acțiuni
    def action_urmatoarea_etapa(self):
        for order in self:
            etape = list(self._etape_ordonate())
            idx = etape.index(order.etapa_id)
            if idx + 1 >= len(etape):
                raise UserError(_("Comanda %s este deja în ultima etapă.", order.name))
            order.etapa_id = etape[idx + 1]
        return True

    def action_deschide_exceptie_avans(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Aprobă excepția de avans"),
            "res_model": "mobila_nord.exceptie.avans.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_comanda_id": self.id},
        }

    def action_deschide_refuz_oferta(self):
        self.ensure_one()
        self._verifica_poate_refuza()
        return {
            "type": "ir.actions.act_window",
            "name": _("Ofertă refuzată"),
            "res_model": "mobila_nord.refuz.oferta.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_comanda_id": self.id},
        }

    def _verifica_poate_refuza(self):
        """R13 – refuzul: doar Vânzări/Manager, doar pe oferte (Măsurare sau Proiect)."""
        if not (self.env.user.has_group(GROUP_VANZARI) or self._este_manager()):
            raise AccessError(_("Doar Vânzări și Managerul pot înregistra refuzul unei oferte."))
        for order in self:
            if order.state not in ("draft", "sent") or order.etapa_cod not in ("masurare", "proiect"):
                raise UserError(_(
                    "Comanda %s nu mai este ofertă (e confirmată sau anulată): refuzul nu se poate "
                    "înregistra. Rezilierea după semnarea contractului nu face parte din etapa 1.",
                    order.name,
                ))

    def _verifica_anulare(self):
        """R13 – anularea directă (fără asistent) e refuzată: ofertele se anulează doar prin
        „Ofertă refuzată”, comenzile confirmate doar de Manager, prin „Anulează comanda”."""
        for order in self.filtered(lambda o: o.state != "cancel"):
            if order.state in ("draft", "sent"):
                raise UserError(_(
                    "Oferta %s se anulează doar prin butonul „Ofertă refuzată”, cu motivul refuzului.",
                    order.name,
                ))
            if not self._este_manager():
                raise UserError(_(
                    "Comanda %s e confirmată și nu poate fi anulată: rezilierea după semnarea "
                    "contractului nu face parte din etapa 1. Dacă e o greșeală, cereți Managerului "
                    "s-o anuleze.",
                    order.name,
                ))
            raise UserError(_(
                "Comanda confirmată %s se anulează doar prin butonul „Anulează comanda”, cu motiv.",
                order.name,
            ))

    def _verifica_readucere_la_oferta(self):
        """R13 – o comandă anulată revine la Ofertă doar prin Manager: ofertele refuzate doar
        prin „Redeschide oferta” (care golește câmpurile de refuz)."""
        for order in self.filtered(lambda o: o.state == "cancel"):
            if order.motiv_refuz_id:
                raise UserError(_(
                    "Oferta refuzată %s se redeschide doar de Manager, prin butonul „Redeschide oferta”.",
                    order.name,
                ))
            if not self._este_manager():
                raise UserError(_(
                    "Doar Managerul poate readuce la Ofertă comanda anulată %s.", order.name,
                ))

    def _action_cancel(self):
        # R13 înaintea anulării facturilor ciornă: mesajul corect, nu o eroare de acces la facturi
        if not self.env.su and not is_import_initial(self.env):
            self._verifica_anulare()
        return super()._action_cancel()

    def action_draft(self):
        """O comandă confirmată anulată de Manager și readusă la Ofertă revine în etapa Proiect
        (o ofertă stă doar în Măsurare sau Proiect, 5.2), ca să poată fi refuzată sau reconfirmată."""
        proiect = self.env["mobila_nord.etapa"]._get_by_cod("proiect")
        etape = list(self._etape_ordonate())
        de_mutat = self.filtered(
            lambda o: o.state == "cancel" and not o.motiv_refuz_id
            and o.etapa_id and etape.index(o.etapa_id) > etape.index(proiect)
        )
        vechi = {o.id: o.etapa_id for o in de_mutat}
        res = super().action_draft()
        for order in de_mutat:
            order.sudo().with_context(**{CTX_ETAPA_SISTEM: True}).write({
                "etapa_id": proiect.id, "data_finalizare": False, "finalizat_cu_rest": False,
            })
            order.message_post(body=_(
                "Readusă la Ofertă de %(user)s: etapa revine din „%(din)s” în „%(spre)s”.",
                user=self.env.user.name, din=vechi[order.id].name, spre=proiect.name,
            ))
        return res

    def action_deschide_foaie_montaj(self):
        self.ensure_one()
        self._asigura_foaie_montaj()
        return {
            "type": "ir.actions.act_window",
            "name": _("Foaie de montaj"),
            "res_model": "mobila_nord.foaie_montaj",
            "res_id": self.foaie_montaj_id.id,
            "view_mode": "form",
        }

    def action_deschide_incasare(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Încasează"),
            "res_model": "mobila_nord.incasare.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_comanda_id": self.id},
        }

    def action_deschide_anulare_comanda(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Anulează comanda"),
            "res_model": "mobila_nord.anulare.comanda.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_comanda_id": self.id},
        }

    def action_redeschide_oferta(self):
        """R13 – redeschiderea unei oferte refuzate: doar Managerul; aceeași etapă."""
        if not self._este_manager():
            raise AccessError(_("Doar Managerul poate redeschide o ofertă refuzată."))
        for order in self:
            if order.state != "cancel" or not order.motiv_refuz_id:
                raise UserError(_("Comanda %s nu este o ofertă refuzată.", order.name))
            order.message_post(body=Markup("<p><b>%s</b></p><ul><li>%s</li><li>%s</li></ul>") % (
                _("Ofertă redeschisă de %s", self.env.user.name),
                _("Motivul refuzului anterior: %s", order.motiv_refuz_id.name),
                _("Nota refuzului anterior: %s", order.nota_refuz or "-"),
            ))
            order.sudo().write({
                "motiv_refuz_id": False, "nota_refuz": False, "data_refuz": False, "refuzat_de": False,
            })
            order.action_draft()
        return True

    def action_deschide_finalizare_rest(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Finalizează cu rest"),
            "res_model": "mobila_nord.finalizare.rest.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_comanda_id": self.id},
        }
