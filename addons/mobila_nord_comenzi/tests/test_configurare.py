from lxml import etree

from odoo.tests import tagged

from ..hooks import configureaza_compania
from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestConfigurare(MobilaNordCommon):
    """Moneda MDL, semnătura online oprită (7.1), „Adresa apartamentului” vizibilă."""

    def test_compania_md_mdl_fara_semnatura_online(self):
        usd = self.env.ref("base.USD")
        companie = self.env["res.company"].create({
            "name": "Firma Test MD", "country_id": self.md.id, "currency_id": usd.id,
        })
        companie.account_fiscal_country_id = self.env.ref("base.us")  # ca după planul generic
        lista = self.env["product.pricelist"].create({
            "name": "Implicită", "company_id": companie.id, "currency_id": usd.id,
        })
        self.assertTrue(companie.portal_confirmation_sign, "în Odoo, semnătura online e implicit activă")

        configureaza_compania(self.env, companie)

        mdl = self.env.ref("base.MDL")
        self.assertTrue(mdl.active)
        self.assertEqual(companie.currency_id, mdl)
        self.assertEqual(companie.account_fiscal_country_id, self.md)
        self.assertEqual(lista.currency_id, mdl)
        self.assertFalse(companie.portal_confirmation_sign)
        comanda = self.env["sale.order"].with_company(companie).new({"company_id": companie.id})
        self.assertEqual(comanda.currency_id, mdl, "comanda nouă e în MDL")
        self.assertFalse(comanda.require_signature, "fără semnătură online pe comenzi")

    def test_configurare_idempotenta(self):
        companie = self.env["res.company"].create({"name": "Firma Test MD 2", "country_id": self.md.id})
        configureaza_compania(self.env, companie)
        configureaza_compania(self.env, companie)
        self.assertEqual(companie.currency_id, self.env.ref("base.MDL"))

    def test_adrese_client_active_dupa_instalare(self):
        # post_init_hook: toți utilizatorii interni au adresele client (setarea „Adrese client”)
        self.assertIn(
            self.env.ref("account.group_delivery_invoice_address"),
            self.env.ref("base.group_user").implied_ids,
        )

    def _arch_comanda(self, user):
        vederi = self.env["sale.order"].with_user(user).get_views([(False, "form")])
        return etree.fromstring(vederi["views"]["form"]["arch"])

    def test_adresa_apartamentului_vizibila_vanzari_si_manager(self):
        for user in (self.user_vanzator, self.user_manager):
            arch = self._arch_comanda(user)
            campuri = arch.xpath("//field[@name='partner_shipping_id']")
            self.assertTrue(campuri, f"{user.name}: adresa de livrare lipsește din formular")
            self.assertEqual(campuri[0].get("string"), "Adresa apartamentului")
            self.assertNotEqual(campuri[0].get("invisible"), "1")
