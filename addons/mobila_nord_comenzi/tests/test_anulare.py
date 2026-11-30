from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestAnulare(MobilaNordCommon):
    """R13 – „Anulează” și „Transformă în ofertă” standard nu ocolesc regulile."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.motiv_pret = cls.env.ref("mobila_nord_comenzi.motiv_refuz_pret")

    def _refuza(self, comanda):
        self.env["mobila_nord.refuz.oferta.wizard"].with_user(self.user_vanzator).create({
            "comanda_id": comanda.id, "motiv_id": self.motiv_pret.id,
        }).action_refuza()

    def _anuleaza_confirmata(self, comanda, user, motiv="Comandă confirmată din greșeală"):
        return self.env["mobila_nord.anulare.comanda.wizard"].with_user(user).create({
            "comanda_id": comanda.id, "motiv": motiv,
        }).action_anuleaza()

    def _arch(self, user):
        return etree.fromstring(
            self.env["sale.order"].with_user(user).get_views([(False, "form")])["views"]["form"]["arch"]
        )

    # ------------------------------------------------ 1. oferta refuzată → „Transformă în ofertă”
    def test_oferta_refuzata_nu_revine_cu_action_draft(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        self._refuza(comanda)
        for user in (self.user_vanzator, self.user_manager):
            with self.assertRaisesRegex(UserError, "Redeschide oferta"):
                comanda.with_user(user).action_draft()
            with self.assertRaisesRegex(UserError, "Redeschide oferta"):
                comanda.with_user(user).write({"state": "draft"})
        self.assertEqual(comanda.state, "cancel")
        self.assertEqual(comanda.motiv_refuz_id, self.motiv_pret, "câmpurile de refuz rămân")
        # calea corectă: Managerul, „Redeschide oferta”
        comanda.with_user(self.user_manager).action_redeschide_oferta()
        self.assertEqual(comanda.state, "draft")
        self.assertFalse(comanda.motiv_refuz_id)

    def test_buton_transforma_in_oferta_ascuns_pe_refuzate(self):
        buton = self._arch(self.user_manager).xpath("//header/button[@name='action_draft']")[0]
        self.assertIn("motiv_refuz_id", buton.get("invisible"))
        self.assertFalse(
            self._arch(self.user_vanzator).xpath("//header/button[@name='action_draft']"),
            "Vânzări nu văd „Transformă în ofertă”",
        )

    # ------------------------------------------------ 2. comandă confirmată → „Anulează”
    def test_comanda_confirmata_vanzari_nu_anuleaza(self):
        comanda = self._comanda()
        self._la_productie(comanda)
        self.assertTrue(comanda.sudo().incasare_ids, "comanda are încasări")
        with self.assertRaisesRegex(UserError, "rezilierea după semnarea contractului"):
            comanda.action_cancel()
        with self.assertRaisesRegex(UserError, "rezilierea"):
            self.env["sale.mass.cancel.orders"].with_user(self.user_vanzator).create({
                "sale_order_ids": [comanda.id],
            }).action_mass_cancel()
        with self.assertRaises(AccessError):
            self._anuleaza_confirmata(comanda, self.user_vanzator)
        self.assertEqual(comanda.state, "sale")

    def test_comanda_confirmata_managerul_anuleaza_doar_cu_motiv(self):
        comanda = self._comanda()
        self._la_productie(comanda)
        with self.assertRaisesRegex(UserError, "Anulează comanda"):
            comanda.with_user(self.user_manager).action_cancel()
        with self.assertRaisesRegex(UserError, "motivul anulării"):
            self._anuleaza_confirmata(comanda, self.user_manager, motiv="  ")
        self.assertEqual(comanda.state, "sale")

        self._anuleaza_confirmata(comanda, self.user_manager)
        self.assertEqual(comanda.state, "cancel")
        self.assertEqual(comanda.etapa_id, self.etapa["productie"], "etapa rămâne")
        self.assertFalse(comanda.motiv_refuz_id, "nu e o ofertă refuzată")
        mesaj = comanda.message_ids.filtered(lambda m: "Comandă confirmată anulată" in (m.body or ""))
        self.assertEqual(mesaj.author_id, self.user_manager.partner_id, "autorul real, nu sudo")
        self.assertIn("din greșeală", mesaj.body)

        # readucerea la Ofertă: doar Managerul
        with self.assertRaisesRegex(UserError, "Doar Managerul"):
            comanda.action_draft()
        comanda.with_user(self.user_manager).action_draft()
        self.assertEqual(comanda.state, "draft")

    # ------------------------------------------------ 3. ofertă → „Anulează” fără motiv
    def test_oferta_nu_se_anuleaza_fara_motiv(self):
        for etapa in ("masurare", "proiect"):
            comanda = self._comanda()
            if etapa == "proiect":
                self._la_proiect(comanda)
            for user in (self.user_vanzator, self.user_manager):
                with self.assertRaisesRegex(UserError, "Ofertă refuzată"):
                    comanda.with_user(user).action_cancel()
                with self.assertRaisesRegex(UserError, "Ofertă refuzată"):
                    comanda.with_user(user).write({"state": "cancel"})
            with self.assertRaisesRegex(UserError, "Ofertă refuzată"):
                self.env["sale.mass.cancel.orders"].with_user(self.user_vanzator).create({
                    "sale_order_ids": [comanda.id],
                }).action_mass_cancel()
            self.assertEqual(comanda.state, "draft")
            self._refuza(comanda)
            self.assertEqual(comanda.state, "cancel", "prin „Ofertă refuzată” merge")

    def test_butoane_anulare_in_formular(self):
        arch = self._arch(self.user_manager)
        self.assertEqual(arch.xpath("//header/button[@name='action_cancel']")[0].get("invisible"), "1")
        anuleaza = arch.xpath("//header/button[@name='action_deschide_anulare_comanda']")[0]
        self.assertIn("state != 'sale'", anuleaza.get("invisible"))
        self.assertFalse(
            self._arch(self.user_vanzator).xpath("//header/button[@name='action_deschide_anulare_comanda']"),
            "Vânzări nu văd „Anulează comanda”",
        )
        refuz = arch.xpath("//header/button[@name='action_deschide_refuz_oferta']")[0]
        self.assertIn("not id", refuz.get("invisible"), "nu apare pe o comandă nesalvată")

    # ------------------------------------------------ note după pasul 1
    def test_comanda_confirmata_readusa_la_oferta_revine_in_proiect(self):
        comanda = self._comanda()
        self._la_productie(comanda)
        self._anuleaza_confirmata(comanda, self.user_manager)
        comanda.with_user(self.user_manager).action_draft()
        self.assertEqual(comanda.state, "draft")
        self.assertEqual(comanda.etapa_id, self.etapa["proiect"], "o ofertă stă în Măsurare sau Proiect")
        self.assertTrue(comanda.message_ids.filtered(lambda m: "etapa revine" in (m.body or "")))
        # are din nou o cale de anulare: „Ofertă refuzată”
        self._refuza(comanda)
        self.assertEqual(comanda.state, "cancel")

    def test_vanzari_anuleaza_comanda_cu_factura_ciorna_mesaj_r13(self):
        comanda = self._comanda(client=self.client_pj)
        self._la_proiect(comanda)
        self._confirma(comanda)
        factura = comanda.with_env(self.env)._create_invoices()
        self.assertEqual(factura.state, "draft")
        with self.assertRaisesRegex(UserError, "rezilierea după semnarea contractului"):
            comanda.action_cancel()
        self.assertEqual(factura.state, "draft", "factura ciornă nu e atinsă")
