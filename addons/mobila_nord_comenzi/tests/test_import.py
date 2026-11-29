from odoo.tests import new_test_user, tagged

from ..models.tools import CTX_IMPORT_INITIAL
from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestImportInitial(MobilaNordCommon):
    """Import inițial (7.4): excepție doar pentru Administrator, cu indicatorul de context.
    Partea cu încasările istorice „primite” (R12) se adaugă în pasul 2."""

    CAMPURI = ["partner_id/id", "tip_mobila", "etapa_id/id", "order_line/product_id/id",
               "order_line/price_unit", "order_line/product_uom_qty"]

    def setUp(self):
        super().setUp()
        self.client_xmlid = self.client_pf.export_data(["id"])["datas"][0][0]
        self.produs_xmlid = self.produs.export_data(["id"])["datas"][0][0]

    def _rand(self, etapa_xmlid):
        return [self.client_xmlid, "bucatarie", etapa_xmlid, self.produs_xmlid, "20000", "1"]

    def test_administrator_import_initial_in_productie(self):
        admin = new_test_user(
            self.env, login="admin.import", groups="base.group_system,mobila_nord_comenzi.group_manager",
        )
        SaleOrder = self.env["sale.order"].with_user(admin).with_context(**{CTX_IMPORT_INITIAL: True})
        rezultat = SaleOrder.load(self.CAMPURI, [self._rand("mobila_nord_comenzi.etapa_productie")])
        self.assertFalse(rezultat["messages"], rezultat["messages"])
        comanda = self.env["sale.order"].browse(rezultat["ids"])
        self.assertEqual(comanda.etapa_id, self.etapa["productie"])
        self.assertTrue(comanda.message_ids.filtered(lambda m: "Importată inițial" in (m.body or "")))

    def test_utilizator_obisnuit_import_oprit_r1(self):
        """Indicatorul de context nu are efect pentru un vânzător: R1 se aplică."""
        SaleOrder = self.env["sale.order"].with_user(self.user_vanzator).with_context(
            **{CTX_IMPORT_INITIAL: True}
        )
        rezultat = SaleOrder.load(self.CAMPURI, [self._rand("mobila_nord_comenzi.etapa_productie")])
        self.assertFalse(rezultat["ids"])
        self.assertTrue(any("pornește întotdeauna" in m["message"] for m in rezultat["messages"]))

    def test_utilizator_obisnuit_import_oprit_r5(self):
        """Actualizare prin import a etapei unei comenzi confirmate sub 50%: R5 se aplică."""
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._confirma(comanda)
        self._incaseaza(comanda, 2000)
        comanda_xmlid = comanda.with_env(self.env).export_data(["id"])["datas"][0][0]
        rezultat = self.env["sale.order"].with_user(self.user_vanzator).with_context(
            **{CTX_IMPORT_INITIAL: True}
        ).load(["id", "etapa_id/id"], [[comanda_xmlid, "mobila_nord_comenzi.etapa_productie"]])
        self.assertFalse(rezultat["ids"])
        self.assertTrue(any("nu poate intra în Producție" in m["message"] for m in rezultat["messages"]))
        self.assertEqual(comanda.etapa_id, self.etapa["proiect"])
