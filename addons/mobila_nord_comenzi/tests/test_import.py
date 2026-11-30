from odoo.tests import new_test_user, tagged

from ..models.tools import CTX_IMPORT_INITIAL
from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestImportInitial(MobilaNordCommon):
    """Import inițial (7.4): excepție doar pentru Administrator, cu indicatorul de context.
    Încasările istorice se importă „primite” doar de Administrator (R12)."""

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

    # ------------------------------------------------ R12: încasări istorice
    CAMPURI_PLATA = ["partner_id/id", "partner_type", "payment_type", "amount", "journal_id/id",
                     "comanda_id/id", "primire_confirmata"]

    def _rand_plata(self, comanda, suma):
        xmlid = lambda rec: rec.with_env(self.env).export_data(["id"])["datas"][0][0]  # noqa: E731
        return [xmlid(comanda.partner_id), "customer", "inbound", str(suma), xmlid(self.jurnal_teren),
                xmlid(comanda), "True"]

    def _comanda_confirmata(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._confirma(comanda)
        return comanda

    def test_utilizator_obisnuit_import_incasari_primite_oprit_r12(self):
        """Contabilul (are drept de creare pe încasări) nu poate importa încasări „primite”."""
        comanda = self._comanda_confirmata()
        rezultat = self.env["account.payment"].with_user(self.user_contabil).with_context(
            **{CTX_IMPORT_INITIAL: True}
        ).load(self.CAMPURI_PLATA, [self._rand_plata(comanda, 5000)])
        self.assertFalse(rezultat["ids"])
        self.assertTrue(any("Confirmă primirea" in m["message"] for m in rezultat["messages"]))

    def test_administrator_import_incasari_istorice_primite(self):
        admin = new_test_user(
            self.env, login="admin.import.plati",
            groups="base.group_system,mobila_nord_comenzi.group_manager,account.group_account_manager",
        )
        comanda = self._comanda_confirmata()
        Payment = self.env["account.payment"].with_user(admin).with_context(**{CTX_IMPORT_INITIAL: True})
        rezultat = Payment.load(self.CAMPURI_PLATA, [self._rand_plata(comanda, 5000)])
        self.assertFalse(rezultat["messages"], rezultat["messages"])
        plata = Payment.browse(rezultat["ids"])
        plata.action_post()  # fără bon fiscal: istoricul nu are bonuri în Odoo
        self.assertEqual(plata.stare_primire, "primit")
        self.assertEqual(comanda.suma_achitata, 5000)
