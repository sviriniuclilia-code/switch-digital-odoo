from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestPrimireNumerarTeren(MobilaNordCommon):
    """R12 – confirmarea primirii numerarului din teren."""

    def _incasare_teren(self, comanda=None, suma=1000, user=None):
        if not comanda:
            comanda = self._comanda()
            self._la_proiect(comanda)
            self._confirma(comanda)
        return self._incaseaza_wizard(comanda, user or self.user_vanzator, suma=suma, jurnal=self.jurnal_teren)

    def _de_primit(self):
        actiune = self.env.ref("mobila_nord_comenzi.action_numerar_teren")
        domeniu = safe_eval(actiune.domain) + [("primire_confirmata", "=", False)]
        return self.env["account.payment"].with_user(self.user_contabil).search(domeniu)

    def test_incasarea_din_teren_intra_in_achitat_si_e_de_primit(self):
        plata = self._incasare_teren(suma=3000)
        self.assertEqual(plata.comanda_id.suma_achitata, 3000, "intră în „Achitat” de la postare")
        self.assertEqual(plata.stare_primire, "de_primit")
        self.assertIn(plata, self._de_primit())

    def test_contabilul_confirma_primirea(self):
        plata = self._incasare_teren()
        plata.with_user(self.user_contabil).action_confirma_primirea()
        self.assertTrue(plata.primire_confirmata)
        self.assertEqual(plata.primire_confirmata_de, self.user_contabil)
        self.assertTrue(plata.primire_confirmata_data)
        self.assertEqual(plata.stare_primire, "primit")
        self.assertNotIn(plata, self._de_primit())
        mesaj = plata.comanda_id.message_ids.filtered(lambda m: "Primire numerar confirmată" in (m.body or ""))
        self.assertEqual(mesaj.author_id, self.user_contabil.partner_id)

    def test_vanzator_confirma_trei_odata(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._confirma(comanda)
        plati = self.env["account.payment"]
        for _i in range(3):
            plati |= self._incasare_teren(comanda=comanda, suma=1000)
        plati.with_user(self.user_manager).action_confirma_primirea()  # alt vânzător (Manager)
        self.assertEqual(set(plati.mapped("stare_primire")), {"primit"})
        self.assertEqual(plati.primire_confirmata_de, self.user_manager)

    def test_nu_isi_confirma_propria_incasare(self):
        plata = self._incasare_teren(user=self.user_vanzator)
        with self.assertRaisesRegex(UserError, "propria încasare"):
            plata.with_user(self.user_vanzator).action_confirma_primirea()
        self.assertFalse(plata.primire_confirmata)

    def test_montatorul_si_productia_nu_confirma(self):
        plata = self._incasare_teren()
        for user in (self.user_montator_test, self.user_productie):
            with self.assertRaises(AccessError):
                plata.with_user(user).action_confirma_primirea()
        self.assertFalse(plata.primire_confirmata)

    def test_confirmarea_nu_se_scrie_direct(self):
        plata = self._incasare_teren()
        with self.assertRaises(AccessError):
            plata.with_user(self.user_contabil).write({"primire_confirmata": True})
        self.assertFalse(plata.primire_confirmata)

    def test_numerar_oficiu_nu_are_confirmare(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._confirma(comanda)
        plata = self._incaseaza_wizard(comanda, self.user_vanzator, suma=1000)
        self.assertFalse(plata.stare_primire)
        with self.assertRaisesRegex(UserError, "Numerar – teren"):
            plata.with_user(self.user_contabil).action_confirma_primirea()

    def test_anularea_confirmarii_doar_contabilul(self):
        plata = self._incasare_teren()
        plata.with_user(self.user_manager).action_confirma_primirea()
        with self.assertRaises(AccessError):
            plata.with_user(self.user_vanzator).action_anuleaza_confirmarea()
        self.assertTrue(plata.primire_confirmata)
        plata.with_user(self.user_contabil).action_anuleaza_confirmarea()
        self.assertFalse(plata.primire_confirmata)
        self.assertFalse(plata.primire_confirmata_de)
        self.assertEqual(plata.stare_primire, "de_primit")
        mesaj = plata.comanda_id.message_ids.filtered(lambda m: "Confirmarea primirii anulată" in (m.body or ""))
        self.assertEqual(mesaj.author_id, self.user_contabil.partner_id)
        self.assertIn("confirmată anterior de Manager Exemplu", mesaj.body)
        self.assertNotIn("Primire confirmată de", mesaj.body, "nu se repetă cine a confirmat")
