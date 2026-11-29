from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestRefuzOferta(MobilaNordCommon):
    """R13 – oferta refuzată de client."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.motiv_pret = cls.env.ref("mobila_nord_comenzi.motiv_refuz_pret")
        cls.motiv_altul = cls.env.ref("mobila_nord_comenzi.motiv_refuz_altul")

    def _refuza(self, comanda, user=None, motiv=None, nota=None):
        user = user or self.user_vanzator
        wizard = self.env["mobila_nord.refuz.oferta.wizard"].with_user(user).create({
            "comanda_id": comanda.id,
            "motiv_id": motiv.id if motiv else False,
            "nota": nota,
        })
        return wizard.action_refuza()

    def test_motive_initiale(self):
        nume = self.env["mobila_nord.motiv_refuz"].search([]).mapped("name")
        self.assertEqual(nume, [
            "Preț prea mare", "Termen prea lung", "A ales alt furnizor",
            "S-a răzgândit / amână", "Nu mai răspunde", "Altul",
        ])
        self.assertTrue(self.motiv_altul.nota_obligatorie)

    def test_refuz_ok_anuleaza_in_aceeasi_etapa(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._refuza(comanda, motiv=self.motiv_pret, nota="Are ofertă mai ieftină")
        self.assertEqual(comanda.state, "cancel")
        self.assertEqual(comanda.etapa_id, self.etapa["proiect"], "etapa rămâne cea curentă")
        self.assertEqual(comanda.motiv_refuz_id, self.motiv_pret)
        self.assertEqual(comanda.nota_refuz, "Are ofertă mai ieftină")
        self.assertEqual(comanda.data_refuz, fields.Date.context_today(comanda))
        self.assertEqual(comanda.refuzat_de, self.user_vanzator)
        mesaj = comanda.message_ids.filtered(lambda m: "Ofertă refuzată de client" in (m.body or ""))
        self.assertEqual(mesaj.author_id, self.user_vanzator.partner_id)
        self.assertIn("Preț prea mare", mesaj.body)

    def test_refuz_fara_motiv(self):
        comanda = self._comanda()
        with self.assertRaisesRegex(UserError, "motivul"):
            self._refuza(comanda)
        self.assertEqual(comanda.state, "draft")

    def test_altul_fara_nota(self):
        comanda = self._comanda()
        with self.assertRaisesRegex(UserError, "completați nota"):
            self._refuza(comanda, motiv=self.motiv_altul, nota="  ")
        self._refuza(comanda, motiv=self.motiv_altul, nota="Se mută din oraș")
        self.assertEqual(comanda.state, "cancel")

    def test_refuz_pe_comanda_confirmata_blocat(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._confirma(comanda)
        with self.assertRaisesRegex(UserError, "nu mai este ofertă"):
            self._refuza(comanda, motiv=self.motiv_pret)
        with self.assertRaisesRegex(UserError, "nu mai este ofertă"):
            comanda.action_deschide_refuz_oferta()
        self.assertEqual(comanda.state, "sale")

    def test_productie_montator_nu_pot_refuza(self):
        comanda = self._comanda()
        for user in (self.user_productie, self.user_montator_test):
            with self.assertRaises(AccessError):
                self._refuza(comanda, user=user, motiv=self.motiv_pret)
            with self.assertRaises(AccessError):
                comanda.with_user(user).action_deschide_refuz_oferta()
        self.assertEqual(comanda.state, "draft")

    def test_campurile_de_refuz_nu_se_scriu_direct(self):
        comanda = self._comanda()
        with self.assertRaises(AccessError):
            comanda.write({"motiv_refuz_id": self.motiv_pret.id})

    def test_redeschidere_doar_manager(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._refuza(comanda, motiv=self.motiv_pret, nota="Prea scump")
        with self.assertRaises(AccessError):
            comanda.action_redeschide_oferta()  # vânzătorul
        comanda.with_user(self.user_manager).action_redeschide_oferta()
        self.assertEqual(comanda.state, "draft")
        self.assertEqual(comanda.etapa_id, self.etapa["proiect"])
        self.assertFalse(comanda.motiv_refuz_id or comanda.nota_refuz or comanda.data_refuz or comanda.refuzat_de)
        mesaj = comanda.message_ids.filtered(lambda m: "Ofertă redeschisă" in (m.body or ""))
        self.assertIn("Preț prea mare", mesaj.body, "motivul vechi rămâne în istoric")
        self.assertEqual(mesaj.author_id, self.user_manager.partner_id)

    def test_refuzata_nu_apare_in_kanbanul_implicit(self):
        comanda = self._comanda()
        self._refuza(comanda, motiv=self.motiv_pret)
        actiune = self.env.ref("mobila_nord_comenzi.action_comenzi_mobila")
        self.assertIn("search_default_fara_anulate", actiune.context)
        self.assertNotIn(comanda, self.env["sale.order"].search([("state", "!=", "cancel")]))
        refuzate = self.env["sale.order"].search([("motiv_refuz_id", "!=", False)])
        self.assertIn(comanda, refuzate, "apare în filtrul „Oferte refuzate”")

    def test_refuzate_de_peste_x_luni(self):
        vechi, recent = self._comanda(), self._comanda()
        self._refuza(vechi, motiv=self.motiv_pret)
        self._refuza(recent, motiv=self.motiv_pret)
        vechi.sudo().data_refuz = fields.Date.subtract(fields.Date.today(), months=7)
        gasite = self.env["sale.order"].search([("refuz_vechi", "=", True)])
        self.assertIn(vechi, gasite)
        self.assertNotIn(recent, gasite)
        self.env["ir.config_parameter"].sudo().set_int("mobila_nord_comenzi.luni_refuz", 8)
        self.assertNotIn(vechi, self.env["sale.order"].search([("refuz_vechi", "=", True)]))
