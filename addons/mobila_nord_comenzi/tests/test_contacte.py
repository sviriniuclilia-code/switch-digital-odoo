from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestContacte(MobilaNordCommon):
    """Dependența `contacts`: Producția și Montatorul nu primesc acces la contactele clienților."""

    def test_productie_montator_sunt_utilizatori_light(self):
        regular = self.env.ref("base.group_user_regular")
        for user in (self.user_productie, self.user_montator_test):
            self.assertEqual(user.role, "light_user", user.name)
            self.assertNotIn(regular, user.all_group_ids, user.name)
        self.assertIn(regular, self.user_vanzator.all_group_ids)

    def test_productie_montator_nu_vad_meniul_contacte(self):
        meniu = self.env.ref("contacts.menu_contacts")
        for user in (self.user_productie, self.user_montator_test):
            vizibile = self.env["ir.ui.menu"].with_user(user)._visible_menu_ids()
            self.assertNotIn(meniu.id, vizibile, user.name)
        self.assertIn(meniu.id, self.env["ir.ui.menu"].with_user(self.user_vanzator)._visible_menu_ids())

    def test_productie_montator_nu_citesc_clientii(self):
        clienti = self.client_pf | self.client_pj
        for user in (self.user_productie, self.user_montator_test):
            Partner = self.env["res.partner"].with_user(user)
            self.assertFalse(Partner.search([("id", "in", clienti.ids)]), user.name)
            with self.assertRaises(AccessError):
                clienti.with_user(user).read(["name", "phone"])
            # își văd propriul contact și colegii (utilizatori interni)
            self.assertEqual(user.partner_id.with_user(user).name, user.name)
            self.assertTrue(self.user_vanzator.partner_id.with_user(user).name)

    def test_chiar_si_ca_utilizator_regular_nu_citesc_clientii(self):
        """Dacă administratorul alege din greșeală rolul „regular”, datele clienților rămân ascunse."""
        self.user_montator_test.group_ids += self.env.ref("base.group_user_regular")
        with self.assertRaises(AccessError):
            self.client_pf.with_user(self.user_montator_test).read(["phone"])

    def test_vanzari_si_contabil_vad_clientii(self):
        for user in (self.user_vanzator, self.user_manager, self.user_contabil):
            self.assertEqual(self.client_pf.with_user(user).phone, self.client_pf.phone, user.name)
