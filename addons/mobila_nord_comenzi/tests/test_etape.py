from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestEtape(MobilaNordCommon):
    """R1–R4, R6–R9 și datele etapelor."""

    def test_comanda_noua_in_masurare(self):
        comanda = self._comanda()
        self.assertEqual(comanda.etapa_id, self.etapa["masurare"])
        self.assertEqual(comanda.masurator_id, self.user_vanzator)

    def test_cinci_etape_si_coloane_goale(self):
        self.assertEqual(
            [e.cod for e in self.Etapa.search([])],
            ["masurare", "proiect", "productie", "montaj", "finalizat"],
        )
        self.assertEqual(self.etapa["productie"].procent_minim_achitat, 50)
        self.assertEqual(self.etapa["finalizat"].procent_minim_achitat, 100)
        self.assertTrue(self.etapa["finalizat"].fold)
        # group_expand: toate etapele apar în kanban, chiar fără comenzi
        coloane = self.env["sale.order"]._read_group_etapa_ids(self.Etapa, [])
        self.assertEqual(len(coloane), 5)

    def test_r1_nu_sare_etape(self):
        comanda = self._comanda()
        self._masoara(comanda)
        with self.assertRaisesRegex(UserError, "imediat următoare"):
            comanda.etapa_id = self.etapa["productie"]
        # nici Managerul nu sare etape
        with self.assertRaisesRegex(UserError, "imediat următoare"):
            comanda.with_user(self.user_manager).etapa_id = self.etapa["productie"]
        self.assertEqual(comanda.etapa_id, self.etapa["masurare"])

    def test_r2_inapoi_doar_managerul(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        with self.assertRaisesRegex(UserError, "Doar Managerul"):
            comanda.etapa_id = self.etapa["masurare"]
        self._flush_tracking()
        comanda.with_user(self.user_manager).etapa_id = self.etapa["masurare"]
        self.assertEqual(comanda.etapa_id, self.etapa["masurare"])
        # R9 – schimbarea de etapă apare în istoric, cu autorul
        ultimul = self._tracking(comanda, "etapa_id")[-1:]
        self.assertTrue(ultimul, "schimbarea de etapă e în istoric")
        self.assertEqual(ultimul.mail_message_id.author_id, self.user_manager.partner_id)
        self.assertEqual(ultimul.old_value_char, "Proiect")
        self.assertEqual(ultimul.new_value_char, "Măsurare")

    def test_r2_inapoi_doar_cu_o_etapa(self):
        comanda = self._comanda()
        self._la_productie(comanda)
        with self.assertRaisesRegex(UserError, "doar cu o etapă"):
            comanda.with_user(self.user_manager).etapa_id = self.etapa["masurare"]

    def test_r3_iesire_din_masurare(self):
        comanda = self._comanda()
        with self.assertRaises(ValidationError) as err:
            comanda.etapa_id = self.etapa["proiect"]
        self.assertIn("dimensiunile", str(err.exception))
        self.assertIn("cel puțin o poză", str(err.exception))
        comanda.dimensiuni = "Perete A 3,20 m"
        with self.assertRaises(ValidationError) as err:
            comanda.etapa_id = self.etapa["proiect"]
        self.assertNotIn("dimensiunile", str(err.exception))
        self.assertIn("cel puțin o poză", str(err.exception))
        comanda.poze_masurare_ids = [Command.link(self._atasament(comanda).id)]
        comanda.etapa_id = self.etapa["proiect"]
        self.assertEqual(comanda.etapa_id, self.etapa["proiect"])

    def test_r4_confirmare_doar_cu_contract(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        with self.assertRaisesRegex(UserError, "contractul semnat"):
            comanda.action_confirm()
        self.assertIn(comanda.state, ("draft", "sent"))
        comanda.contract_semnat_ids = [Command.link(self._atasament(comanda, "contract-pagina1.jpg").id)]
        comanda.action_confirm()
        self.assertEqual(comanda.state, "sale")

    def test_productie_cere_comanda_confirmata(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        with self.assertRaisesRegex(ValidationError, "nu este confirmată"):
            comanda.etapa_id = self.etapa["productie"]

    def test_r6_montaj_cere_montator(self):
        comanda = self._comanda()
        self._la_productie(comanda)
        with self.assertRaisesRegex(ValidationError, "alegeți montatorul"):
            comanda.etapa_id = self.etapa["montaj"]
        comanda.montator_id = self.user_montator_test
        comanda.etapa_id = self.etapa["montaj"]
        self.assertEqual(comanda.etapa_id, self.etapa["montaj"])

    def test_r7_finalizat_cu_rest_refuzat(self):
        comanda = self._comanda()
        self._la_montaj(comanda)
        with self.assertRaisesRegex(ValidationError, "mai este de încasat 10 000"):
            comanda.etapa_id = self.etapa["finalizat"]
        # Managerul, prin drag-and-drop: e trimis la butonul „Finalizează cu rest”
        with self.assertRaisesRegex(ValidationError, "Finalizează cu rest"):
            comanda.with_user(self.user_manager).etapa_id = self.etapa["finalizat"]

    def test_r7_finalizat_fara_rest_seteaza_data(self):
        comanda = self._comanda()
        self._la_montaj(comanda)
        self._incaseaza(comanda, 10000)
        self.assertEqual(comanda.rest_de_plata, 0)
        comanda.etapa_id = self.etapa["finalizat"]
        self.assertEqual(comanda.data_finalizare, fields.Date.context_today(comanda))
        self.assertFalse(comanda.finalizat_cu_rest)

    def test_r8_contabilul_nu_muta_comenzi(self):
        comanda = self._comanda()
        self._masoara(comanda)
        with self.assertRaisesRegex(AccessError, "Nu aveți dreptul"):
            comanda.with_user(self.user_contabil).etapa_id = self.etapa["proiect"]

    def test_urmatoarea_etapa_buton(self):
        comanda = self._comanda()
        self._masoara(comanda)
        comanda.action_urmatoarea_etapa()
        self.assertEqual(comanda.etapa_id, self.etapa["proiect"])

    def test_modificare_in_masa_aplica_regulile(self):
        c1, c2 = self._comanda(), self._comanda()
        self._masoara(c1)  # c2 nu are măsurători
        with self.assertRaisesRegex(ValidationError, "Lipsesc"):
            (c1 | c2).write({"etapa_id": self.etapa["proiect"].id})
        self.assertEqual((c1 | c2).etapa_id, self.etapa["masurare"], "nimic nu se mută parțial")

    def test_configurare_etape_doar_manager(self):
        with self.assertRaises(AccessError):
            self.etapa["productie"].with_user(self.user_vanzator).procent_minim_achitat = 60
        with self.assertRaises(AccessError):
            self.etapa["productie"].with_user(self.user_contabil).procent_minim_achitat = 60
        self.etapa["productie"].with_user(self.user_manager).procent_minim_achitat = 60
        self.assertEqual(self.etapa["productie"].procent_minim_achitat, 60)
