from odoo import Command
from odoo.tests import new_test_user

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.mobila_nord_comenzi.hooks import jurnale_incasare

# Date fictive, după docs/mobila-nord-test/ (fără date reale de client).
TELEFON_FICTIV = "+373 60 000 000"
IDNO_FICTIV = "1000000000001"  # 13 cifre, fictiv


class MobilaNordCommon(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Etapa = cls.env["mobila_nord.etapa"]
        cls.etapa = {e.cod: e for e in cls.Etapa.search([])}
        cls.md = cls.env.ref("base.md")
        # utilizatorii lucrează în compania testului (jurnale, comenzi, încasări în aceeași companie)
        companie = {"company_id": cls.env.company.id, "company_ids": [Command.set(cls.env.company.ids)]}

        cls.user_vanzator = new_test_user(
            cls.env, login="andrei.vanzator", name="Vânzător Exemplu",
            groups="sales_team.group_sale_salesman_all_leads",
            **companie,
        )
        cls.user_manager = new_test_user(
            cls.env, login="elena.manager", name="Manager Exemplu",
            groups="mobila_nord_comenzi.group_manager",
            **companie,
        )
        cls.user_director = new_test_user(
            cls.env, login="victor.director", name="Director Exemplu",
            groups="mobila_nord_comenzi.group_manager,account.group_account_readonly",
            **companie,
        )
        cls.user_contabil = new_test_user(
            cls.env, login="natalia.contabil", name="Contabil Exemplu",
            groups="account.group_account_invoice",
            **companie,
        )
        cls.user_montator_test = new_test_user(
            cls.env, login="sergiu.montator", name="Montator Exemplu",
            groups="mobila_nord_comenzi.group_montator",
            **companie,
        )
        cls.user_productie = new_test_user(
            cls.env, login="mihai.productie", name="Producție Exemplu",
            groups="mobila_nord_comenzi.group_productie",
            **companie,
        )

        cls.client_pf = cls.env["res.partner"].create({
            "name": "Client Exemplu",
            "tip_client": "pf",
            "phone": TELEFON_FICTIV,
            "country_id": cls.md.id,
            "city": "Bălți",
        })
        cls.client_pj = cls.env["res.partner"].create({
            "name": "Firma Exemplu SRL",
            "tip_client": "pj",
            "vat": IDNO_FICTIV,
            "phone": TELEFON_FICTIV,
            "country_id": cls.md.id,
        })
        cls.produs = cls.env["product.product"].create({
            "name": "Corp bucătărie (metru liniar)",
            "type": "service",
            "list_price": 1.0,
            "taxes_id": [Command.clear()],
            "invoice_policy": "order",
        })
        # jurnalele din spec. 4.4, create ca la instalare
        numerar = jurnale_incasare(cls.env, cls.env.company)
        cls.jurnal_teren = numerar.filtered("mobila_nord_teren")
        cls.jurnal_numerar = cls.company_data["default_journal_cash"]  # Numerar – oficiu
        cls.jurnal_banca = cls.company_data["default_journal_bank"]

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _atasament(comanda, nume="poza.jpg"):
        """Atașament încărcat de utilizatorul comenzii, legat de comandă (ca widget-ul de upload)."""
        return comanda.env["ir.attachment"].create({
            "name": nume,
            "raw": b"continut fictiv",
            "res_model": "sale.order",
            "res_id": comanda.id,
        })

    def _comanda(self, total=20000.0, client=None, user=None):
        user = user or self.user_vanzator
        return self.env["sale.order"].with_user(user).create({
            "partner_id": (client or self.client_pf).id,
            "tip_mobila": "bucatarie",
            "user_id": user.id,
            "order_line": [Command.create({
                "product_id": self.produs.id,
                "product_uom_qty": 1,
                "price_unit": total,
                "tax_ids": [Command.clear()],
            })],
        })

    def _masoara(self, comanda):
        comanda.write({
            "dimensiuni": "Perete A 3,20 m; înălțime 2,60 m",
            "poze_masurare_ids": [Command.link(self._atasament(comanda).id)],
        })

    def _la_proiect(self, comanda):
        self._masoara(comanda)
        comanda.etapa_id = self.etapa["proiect"]

    def _confirma(self, comanda):
        comanda.write({"contract_semnat_ids": [Command.link(self._atasament(comanda, "contract.pdf").id)]})
        comanda.action_confirm()

    def _incaseaza(self, comanda, suma, tip="inbound"):
        """Încasare postată direct din Facturare (utilizatorul testului are drepturi de contabil)."""
        plata = self.env["account.payment"].create({
            "payment_type": tip,
            "partner_type": "customer",
            "partner_id": comanda.partner_id.commercial_partner_id.id,
            "amount": suma,
            "journal_id": self.jurnal_numerar.id,
            "comanda_id": comanda.id,
            "nr_bon_fiscal": "BON-TEST" if tip == "inbound" else False,
        })
        plata.action_post()
        return plata

    def _incaseaza_wizard(self, comanda, user, suma=None, jurnal=None, bon="BON-0001", confirmare=None):
        """„Încasează” de pe comandă, ca utilizatorul dat. Întoarce încasarea creată."""
        Wizard = self.env["mobila_nord.incasare.wizard"].with_user(user)
        vals = {"comanda_id": comanda.id, "nr_bon_fiscal": bon}
        if suma is not None:
            vals["suma"] = suma
        if jurnal:
            vals["jurnal_id"] = jurnal.id
        if confirmare:
            vals["confirmare_plata_ids"] = [Command.set(confirmare.ids)]
        wizard = Wizard.create(vals)
        inainte = self.env["account.payment"].search([("comanda_id", "=", comanda.id)])
        wizard.action_incaseaza()
        return self.env["account.payment"].search([("comanda_id", "=", comanda.id)]) - inainte

    def _la_productie(self, comanda, suma=None):
        """Comandă în Producție: măsurată, confirmată, cu avans 50% (implicit)."""
        self._la_proiect(comanda)
        self._confirma(comanda)
        self._incaseaza(comanda, suma if suma is not None else comanda.amount_total / 2)
        comanda.etapa_id = self.etapa["productie"]

    def _la_montaj(self, comanda, suma=None):
        self._la_productie(comanda, suma)
        comanda.montator_id = self.user_montator_test
        comanda.etapa_id = self.etapa["montaj"]

    def _flush_tracking(self):
        """Tracking-ul (istoricul câmpurilor) se scrie la flush, ca în mail/tests/common.py."""
        self.env.flush_all()
        self.env.cr.flush()

    def _mesaje_tracking(self, comanda, text):
        """Mesajele din istoric care conțin `text`. În Odoo 20, nucleul `mail` scrie
        modificările urmărite direct în corpul mesajului (mail.mail_tracking_template)."""
        self._flush_tracking()
        comanda.invalidate_recordset(["message_ids"])
        return comanda.message_ids.filtered(lambda m: text in (m.body or "")).sorted("id")
