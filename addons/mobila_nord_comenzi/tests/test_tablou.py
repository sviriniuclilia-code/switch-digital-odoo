from lxml import etree

from odoo.tests import tagged

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestTablou(MobilaNordCommon):
    """Tabloul (spec. 6.1–6.4): kanban, listă cu totaluri, pivot, grafic, câmpurile cardului."""

    def _arch(self, tip):
        actiune = self.env.ref("mobila_nord_comenzi.action_comenzi_mobila")
        view = actiune.view_ids.filtered(lambda v: v.view_mode == tip).view_id
        return etree.fromstring(
            self.env["sale.order"].with_user(self.user_manager).get_views([(view.id, tip)])["views"][tip]["arch"]
        )

    def test_actiunea_are_kanban_lista_pivot_grafic(self):
        actiune = self.env.ref("mobila_nord_comenzi.action_comenzi_mobila")
        self.assertEqual(actiune.view_mode, "kanban,list,pivot,graph,form")
        self.assertIn("search_default_fara_anulate", actiune.context)

    def test_kanban_antet_cu_suma_rest_si_marcaje(self):
        arch = self._arch("kanban")
        self.assertIn("mobila_nord_tablou", self.env.ref("mobila_nord_comenzi.action_comenzi_mobila").context)
        for camp in ("avans_insuficient", "fara_contract", "exceptie_avans_aprobata",
                     "responsabil_etapa_id", "data_relevanta", "rest_de_plata", "tip_client"):
            self.assertTrue(arch.xpath(f"//field[@name='{camp}']"), camp)

    def test_lista_cu_totaluri(self):
        arch = self._arch("list")
        self.assertFalse(arch.xpath("//field[@name='procent_achitat'][@avg or @sum]"), "fără media procentelor")
        for camp in ("amount_total", "suma_achitata", "rest_de_plata"):
            self.assertTrue(arch.xpath(f"//field[@name='{camp}'][@sum]"), camp)
        for camp in ("tip_client", "etapa_id", "procent_achitat", "termen_productie", "montator_id"):
            self.assertTrue(arch.xpath(f"//field[@name='{camp}']"), camp)

    def test_pivot_si_grafic(self):
        pivot = self._arch("pivot")
        self.assertTrue(pivot.xpath("//field[@name='etapa_id'][@type='row']"))
        self.assertTrue(pivot.xpath("//field[@name='rest_de_plata'][@type='measure']"))
        grafic = self._arch("graph")
        self.assertTrue(grafic.xpath("//field[@name='rest_de_plata'][@type='measure']"))

    def test_responsabil_si_data_pe_etapa(self):
        comanda = self._comanda()
        self.assertEqual(comanda.responsabil_etapa_id, self.user_vanzator, "Măsurare: măsurătorul")
        self.assertTrue(comanda.fara_contract)
        self._la_montaj(comanda)
        comanda.data_montaj = "2027-01-15"
        self.assertEqual(comanda.responsabil_etapa_id, self.user_montator_test, "Montaj: montatorul")
        self.assertEqual(str(comanda.data_relevanta), "2027-01-15")
        self.assertFalse(comanda.fara_contract)

    def test_comenzile_mele_o_singura_data(self):
        arch = etree.fromstring(self.env["sale.order"].get_views([(False, "search")])["views"]["search"]["arch"])
        filtre = [f for f in arch.xpath("//filter") if "('user_id', '=', uid)" in (f.get("domain") or "")]
        self.assertEqual(len(filtre), 1)

    def test_cautare_sub_avans(self):
        sub = self._comanda()
        self._la_proiect(sub)
        self._confirma(sub)
        self._incaseaza(sub, 2000)
        peste = self._comanda()
        self._la_productie(peste)
        gasite = self.env["sale.order"].search([("avans_insuficient", "=", True), ("id", "in", (sub | peste).ids)])
        self.assertEqual(gasite, sub)
        self.assertEqual(
            self.env["sale.order"].search([("avans_insuficient", "=", False), ("id", "in", (sub | peste).ids)]), peste
        )
