from lxml import etree

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from ..hooks import configureaza_compania
from .common import TELEFON_FICTIV, MobilaNordCommon


@tagged("post_install", "-at_install")
class TestFacturare(MobilaNordCommon):
    """Facturi doar pentru PJ (R14), fără TVA, R10 la postare."""

    def _confirmata(self, client):
        comanda = self._comanda(client=client)
        self._la_proiect(comanda)
        self._confirma(comanda)
        return comanda

    def _factura_avans(self, comanda, procent=60):
        wizard = self.env["sale.advance.payment.inv"].with_user(self.user_vanzator).with_context(
            active_model="sale.order", active_ids=comanda.ids, active_id=comanda.id,
        ).create({"advance_payment_method": "percentage", "amount": procent})
        wizard.create_invoices()
        return comanda.with_env(self.env).invoice_ids

    def test_pj_factura_de_avans_si_finala(self):
        comanda = self._confirmata(self.client_pj)
        avans = self._factura_avans(comanda)
        avans.action_post()
        self.assertEqual(avans.state, "posted")
        self.assertAlmostEqual(avans.amount_total, 12000)
        finala = comanda.with_env(self.env)._create_invoices(final=True)
        finala.action_post()
        self.assertEqual(finala.state, "posted")
        self.assertAlmostEqual(finala.amount_total, 8000, msg="totalul minus avansul")
        self.assertFalse((avans | finala).invoice_line_ids.tax_ids, "fără TVA")

    def test_pj_fara_idno_nu_se_posteaza(self):
        firma = self.env["res.partner"].create({
            "name": "Firma Fără IDNO SRL", "tip_client": "pj", "phone": TELEFON_FICTIV,
        })
        comanda = self._confirmata(firma)
        factura = comanda.with_env(self.env)._create_invoices()
        with self.assertRaisesRegex(UserError, "nu are IDNO"):
            factura.action_post()

    def test_pf_nu_se_factureaza(self):
        comanda = self._confirmata(self.client_pf)
        with self.assertRaisesRegex(UserError, "persoane fizice nu se facturează"):
            comanda.with_env(self.env)._create_invoices()
        with self.assertRaisesRegex(UserError, "persoane fizice nu se facturează"):
            self._factura_avans(comanda)
        self.assertFalse(comanda.with_env(self.env).invoice_ids)

    def test_butoanele_de_facturare_ascunse_pentru_pf(self):
        arch = etree.fromstring(
            self.env["sale.order"].with_user(self.user_vanzator).get_views([(False, "form")])["views"]["form"]["arch"]
        )
        for buton in ("create_invoice", "create_invoice_percentage"):
            invizibil = arch.xpath(f"//button[@id='{buton}']")[0].get("invisible")
            self.assertTrue(invizibil.startswith("tip_client == 'pf' or"), buton)

    def test_fara_taxe_dupa_configurare(self):
        company = self.env.company
        taxa = self.env["account.tax"].create({
            "name": "0% Exports (US) test", "amount": 0, "type_tax_use": "sale", "company_id": company.id,
        })
        company.account_sale_tax_id = taxa
        produs = self.env["product.product"].create({"name": "Blat (m²)", "taxes_id": [Command.set(taxa.ids)]})
        comanda = self._comanda(client=self.client_pj)
        comanda.order_line.tax_ids = taxa
        self._la_proiect(comanda)
        self._confirma(comanda)  # ca S00006: confirmată, nefacturată, cu taxă pe linie

        configureaza_compania(self.env, company)

        self.assertFalse(company.account_sale_tax_id)
        self.assertFalse(company.account_purchase_tax_id)
        self.assertFalse(taxa.active, "taxa generică e arhivată")
        self.assertFalse(produs.taxes_id)
        self.assertFalse(comanda.order_line.tax_ids)
        self.assertFalse(self.env["account.tax"].search([("company_id", "=", company.id)]))
        # liniile noi nu primesc taxe
        produs_nou = self.env["product.product"].create({"name": "Mâner"})
        self.assertFalse(produs_nou.taxes_id)
        factura = comanda.with_env(self.env)._create_invoices()
        factura.action_post()
        self.assertEqual(factura.state, "posted")
