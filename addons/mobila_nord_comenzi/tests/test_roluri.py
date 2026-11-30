from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestRoluri(MobilaNordCommon):
    """Roluri (spec. 3, R8): meniuri vizibile, Contabil, Director."""

    def _vede_meniul(self, user, xmlid):
        meniu = self.env.ref(xmlid)
        return meniu.id in self.env["ir.ui.menu"].with_user(user)._visible_menu_ids()

    def test_meniul_aplicatii_doar_administrator(self):
        for user in (self.user_vanzator, self.user_contabil, self.user_manager, self.user_productie):
            self.assertFalse(self._vede_meniul(user, "base.menu_management"), user.login)
        admin = self.env.ref("base.user_admin")
        self.assertTrue(self._vede_meniul(admin, "base.menu_management"))

    def test_teren_fara_facturare_si_fara_comenzi(self):
        for user in (self.user_productie, self.user_montator_test):
            self.assertFalse(self._vede_meniul(user, "account.menu_finance"), user.login)
            self.assertFalse(self._vede_meniul(user, "mobila_nord_comenzi.menu_root"), user.login)
            self.assertTrue(self._vede_meniul(user, "mobila_nord_comenzi.menu_root_teren"), user.login)

    def test_contabilul_nu_muta_comenzi(self):
        comanda = self._comanda()
        self._la_productie(comanda)
        with self.assertRaises(AccessError):
            comanda.with_user(self.user_contabil).write({"etapa_id": self.etapa["montaj"].id})
        self.assertEqual(comanda.etapa_id, self.etapa["productie"])

    def test_directorul_vede_tot_si_aproba_exceptii(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._confirma(comanda)
        self._incaseaza(comanda, 2000)
        director = self.user_director
        self.assertIn(comanda, self.env["sale.order"].with_user(director).search([]))
        self.env["mobila_nord.exceptie.avans.wizard"].with_user(director).create({
            "comanda_id": comanda.id, "motiv": "Client fidel, restul la livrare",
        }).action_aproba()
        self.assertTrue(comanda.exceptie_avans_aprobata)
        self.assertEqual(comanda.exceptie_avans_aprobat_de, director)
