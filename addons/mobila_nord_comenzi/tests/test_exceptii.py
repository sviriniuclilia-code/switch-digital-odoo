from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestAvansSiExceptii(MobilaNordCommon):
    """R5 (avans 50% și excepția de avans) și R7 (finalizare cu rest)."""

    def _confirmata_in_proiect(self, total=20000.0, client=None):
        comanda = self._comanda(total=total, client=client)
        self._la_proiect(comanda)
        self._confirma(comanda)
        return comanda

    def _aproba_exceptie(self, comanda, user, motiv="Client fidel, avans restant la livrare"):
        wizard = self.env["mobila_nord.exceptie.avans.wizard"].with_user(user).create({
            "comanda_id": comanda.id, "motiv": motiv,
        })
        return wizard.action_aproba()

    # ---------------------------------------------------------------- R5
    def test_r5_sub_50_refuzat_cu_mesaj(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 9999)
        self.assertAlmostEqual(comanda.procent_achitat, 49.995)
        with self.assertRaises(ValidationError) as err:
            comanda.etapa_id = self.etapa["productie"]
        mesaj = str(err.exception)
        self.assertIn("achitat 49,99% din minim 50%", mesaj)
        self.assertIn(f"Mai trebuie încasat 1 {comanda.currency_id.name}", mesaj)

    def test_r5_50_la_suta_trece(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 10000)
        comanda.etapa_id = self.etapa["productie"]
        self.assertEqual(comanda.etapa_id, self.etapa["productie"])

    def test_r5_factura_avans_neachitata_nu_conteaza(self):
        comanda = self._confirmata_in_proiect(client=self.client_pj)
        wizard = self.env["sale.advance.payment.inv"].with_user(self.user_vanzator).with_context(
            active_model="sale.order", active_ids=comanda.ids, active_id=comanda.id,
        ).create({"advance_payment_method": "percentage", "amount": 60})
        wizard.create_invoices()
        factura = comanda.with_env(self.env).invoice_ids
        factura.action_post()
        self.assertEqual(factura.state, "posted")
        self.assertEqual(comanda.suma_achitata, 0)
        with self.assertRaisesRegex(ValidationError, "achitat 0% din minim 50%"):
            comanda.etapa_id = self.etapa["productie"]

    def test_r5_managerul_fara_exceptie_refuzat(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 4000)
        with self.assertRaisesRegex(ValidationError, "nu poate intra în Producție"):
            comanda.with_user(self.user_manager).etapa_id = self.etapa["productie"]

    def test_r5_exceptie_fara_motiv_refuzata(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 4000)
        with self.assertRaisesRegex(UserError, "motivul"):
            self._aproba_exceptie(comanda, self.user_manager, motiv="  ")
        self.assertFalse(comanda.exceptie_avans_aprobata)

    def test_r5_exceptie_cu_motiv_istoric(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 4000)  # 20%
        self._aproba_exceptie(comanda, self.user_manager)
        self.assertTrue(comanda.exceptie_avans_aprobata)
        self.assertEqual(comanda.exceptie_avans_aprobat_de, self.user_manager)
        self.assertTrue(comanda.exceptie_avans_data)
        self.assertEqual(comanda.exceptie_avans_motiv, "Client fidel, avans restant la livrare")
        mesaj = comanda.message_ids.filtered(lambda m: "Excepție de avans aprobată" in (m.body or ""))
        self.assertEqual(len(mesaj), 1)
        self.assertEqual(mesaj.author_id, self.user_manager.partner_id)
        self.assertIn("Achitat la aprobare: 20%", mesaj.body)
        self.assertIn("Client fidel", mesaj.body)

    def test_r5_directorul_aproba(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 4000)
        self._aproba_exceptie(comanda, self.user_director)
        self.assertEqual(comanda.exceptie_avans_aprobat_de, self.user_director)
        mesaj = comanda.message_ids.filtered(lambda m: "Excepție de avans aprobată" in (m.body or ""))
        self.assertEqual(mesaj.author_id, self.user_director.partner_id)

    def test_r5_managerul_aproba_pe_comanda_proprie(self):
        comanda = self._comanda(user=self.user_manager)
        self._la_proiect(comanda)
        self._confirma(comanda)
        self._incaseaza(comanda, 4000)
        self._aproba_exceptie(comanda, self.user_manager)
        comanda.etapa_id = self.etapa["productie"]
        cu_exceptie = self.env["sale.order"].search([
            ("etapa_id.cod", "=", "productie"), ("exceptie_avans_aprobata", "=", True),
        ])
        self.assertIn(comanda, cu_exceptie)

    def test_r5_cu_exceptie_trece_rest_neschimbat(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 4000)
        self._aproba_exceptie(comanda, self.user_manager)
        comanda.etapa_id = self.etapa["productie"]  # mutată de vânzător, după aprobare
        self.assertEqual(comanda.etapa_id, self.etapa["productie"])
        self.assertEqual(comanda.rest_de_plata, 16000)

    def test_r5_vanzatorul_nu_poate_aproba(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 4000)
        with self.assertRaises(AccessError):
            self._aproba_exceptie(comanda, self.user_vanzator)
        with self.assertRaises(AccessError):
            comanda.write({"exceptie_avans_aprobata": True})
        # import / editare în masă
        comanda_xmlid = comanda.with_env(self.env).export_data(["id"])["datas"][0][0]
        rezultat = self.env["sale.order"].with_user(self.user_vanzator).load(
            ["id", "exceptie_avans_aprobata"], [[comanda_xmlid, "1"]],
        )
        self.assertFalse(rezultat["ids"])
        self.assertFalse(comanda.exceptie_avans_aprobata)

    def test_r5_exceptie_doar_pe_comanda_confirmata(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        with self.assertRaisesRegex(UserError, "confirmată"):
            self._aproba_exceptie(comanda, self.user_manager)

    def test_r5_procent_configurabil_60(self):
        self.etapa["productie"].with_user(self.user_manager).procent_minim_achitat = 60
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 10000)
        with self.assertRaisesRegex(ValidationError, "din minim 60%"):
            comanda.etapa_id = self.etapa["productie"]
        self._incaseaza(comanda, 2000)
        comanda.etapa_id = self.etapa["productie"]
        self.assertEqual(comanda.etapa_id, self.etapa["productie"])

    def test_r5_modificare_in_masa(self):
        c1 = self._confirmata_in_proiect()
        c2 = self._confirmata_in_proiect()
        self._incaseaza(c1, 10000)
        self._incaseaza(c2, 9999)
        with self.assertRaisesRegex(ValidationError, "49,99%"):
            (c1 | c2).write({"etapa_id": self.etapa["productie"].id})
        self.assertEqual((c1 | c2).etapa_id, self.etapa["proiect"])

    def test_restituire_scade_din_achitat(self):
        comanda = self._confirmata_in_proiect()
        self._incaseaza(comanda, 10000)
        self._incaseaza(comanda, 3000, tip="outbound")
        self.assertEqual(comanda.suma_achitata, 7000)
        self.assertEqual(comanda.rest_de_plata, 13000)

    # ---------------------------------------------------------------- R7
    def _in_montaj_cu_rest(self):
        comanda = self._comanda()
        self._la_montaj(comanda)  # 50% achitat
        return comanda

    def _finalizeaza_cu_rest(self, comanda, user, motiv):
        wizard = self.env["mobila_nord.finalizare.rest.wizard"].with_user(user).create({
            "comanda_id": comanda.id, "motiv": motiv,
        })
        return wizard.action_finalizeaza()

    def test_r7_manager_fara_motiv_refuzat(self):
        comanda = self._in_montaj_cu_rest()
        with self.assertRaisesRegex(UserError, "motivul"):
            self._finalizeaza_cu_rest(comanda, self.user_manager, "")
        self.assertEqual(comanda.etapa_id, self.etapa["montaj"])

    def test_r7_manager_cu_motiv(self):
        comanda = self._in_montaj_cu_rest()
        self._finalizeaza_cu_rest(comanda, self.user_manager, "Reducere comercială negociată")
        self.assertEqual(comanda.etapa_id, self.etapa["finalizat"])
        self.assertTrue(comanda.finalizat_cu_rest)
        self.assertEqual(comanda.motiv_finalizare_cu_rest, "Reducere comercială negociată")
        self.assertTrue(comanda.data_finalizare)
        self.assertEqual(comanda.rest_de_plata, 10000)
        mesaj = comanda.message_ids.filtered(lambda m: "Finalizată cu rest" in (m.body or ""))
        self.assertIn("Reducere comercială negociată", mesaj.body)
        self.assertEqual(mesaj.author_id, self.user_manager.partner_id)

    def test_r7_vanzatorul_nu_finalizeaza_cu_rest(self):
        comanda = self._in_montaj_cu_rest()
        with self.assertRaises(AccessError):
            self._finalizeaza_cu_rest(comanda, self.user_vanzator, "motiv")
        with self.assertRaises(AccessError):
            comanda.write({"finalizat_cu_rest": True, "motiv_finalizare_cu_rest": "x"})
