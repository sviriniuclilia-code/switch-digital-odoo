from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestIncasari(MobilaNordCommon):
    """R11 (încasare), R9 (istoric) și asistentul „Încasează”."""

    def _confirmata(self, client=None, total=20000.0):
        comanda = self._comanda(client=client, total=total)
        self._la_proiect(comanda)
        self._confirma(comanda)
        return comanda

    def _plata_contabil(self, comanda, suma, jurnal=None, **extra):
        vals = {
            "payment_type": "inbound", "partner_type": "customer",
            "partner_id": comanda.partner_id.commercial_partner_id.id, "amount": suma,
            "journal_id": (jurnal or self.jurnal_numerar).id, "comanda_id": comanda.id,
        }
        vals.update(extra)
        return self.env["account.payment"].with_user(self.user_contabil).create(vals)

    # ------------------------------------------------ calcul, istoric, utilizatorul real
    def test_vanzari_incaseaza_numerar_oficiu_cu_bon(self):
        comanda = self._confirmata()
        plata = self._incaseaza_wizard(comanda, self.user_vanzator, suma=5000, bon="BON-0042")
        self.assertEqual(plata.state, "paid")
        self.assertEqual(plata.journal_id, self.jurnal_numerar)
        self.assertEqual((comanda.suma_achitata, comanda.rest_de_plata), (5000, 15000))
        self.assertAlmostEqual(comanda.procent_achitat, 25)
        self.assertIn(plata, comanda.incasare_ids, "apare în fila „Încasări” (citire pentru Vânzări)")
        self.assertEqual(comanda.incasare_ids.nr_bon_fiscal, "BON-0042")

    def test_incasat_de_si_istoricul_arata_utilizatorul_real(self):
        """Asistentul creează încasarea cu sudo, dar autorul rămâne vânzătorul."""
        comanda = self._confirmata()
        plata = self._incaseaza_wizard(comanda, self.user_vanzator, suma=5000)
        self.assertEqual(plata.incasat_de, self.user_vanzator)
        self.assertEqual(plata.create_uid, self.user_vanzator)
        mesaj = comanda.message_ids.filtered(lambda m: "Încasare înregistrată" in (m.body or ""))
        self.assertEqual(len(mesaj), 1)
        self.assertEqual(mesaj.author_id, self.user_vanzator.partner_id)
        self.assertIn("5 000", mesaj.body)
        self.assertIn("BON-0001", mesaj.body)

    def test_incasat_de_nu_se_poate_falsifica(self):
        comanda = self._confirmata()
        plata = self._plata_contabil(comanda, 1000, nr_bon_fiscal="B1", incasat_de=self.user_vanzator.id)
        self.assertEqual(plata.incasat_de, self.user_contabil, "se ia utilizatorul care creează")
        with self.assertRaises(AccessError):
            plata.with_user(self.user_contabil).write({"incasat_de": self.user_vanzator.id})

    # ------------------------------------------------ R11
    def test_r11_pf_numerar_fara_bon_refuzat(self):
        comanda = self._confirmata()
        with self.assertRaisesRegex(UserError, "bonului fiscal"):
            self._incaseaza_wizard(comanda, self.user_vanzator, suma=1000, bon=False)
        with self.assertRaisesRegex(UserError, "bonului fiscal"):
            self._plata_contabil(comanda, 1000).action_post()
        self.assertEqual(comanda.suma_achitata, 0)

    def test_r11_pf_banca_cere_confirmare_de_plata(self):
        comanda = self._confirmata()
        plata = self._plata_contabil(comanda, 4000, jurnal=self.jurnal_banca)
        with self.assertRaisesRegex(UserError, "confirmarea de plată"):
            plata.action_post()
        plata.confirmare_plata_ids = self.env["ir.attachment"].create({
            "name": "transfer.pdf", "raw": b"pdf fictiv", "res_model": "account.payment", "res_id": plata.id,
        })
        plata.action_post()
        self.assertEqual(comanda.suma_achitata, 4000)

    def test_r11_pf_banca_prin_asistent_de_contabil(self):
        comanda = self._confirmata()
        confirmare = self.env["ir.attachment"].with_user(self.user_contabil).create({
            "name": "transfer.pdf", "raw": b"pdf fictiv",
        })
        plata = self._incaseaza_wizard(
            comanda, self.user_contabil, suma=4000, jurnal=self.jurnal_banca, bon=False, confirmare=confirmare,
        )
        self.assertEqual(plata.confirmare_plata_ids, confirmare)
        self.assertEqual((confirmare.res_model, confirmare.res_id), ("account.payment", plata.id))

    def test_r11_suma_zero_sau_peste_rest_refuzata(self):
        comanda = self._confirmata()
        with self.assertRaisesRegex(UserError, "mai mare decât 0"):
            self._incaseaza_wizard(comanda, self.user_vanzator, suma=0)
        with self.assertRaisesRegex(UserError, "mai mare decât restul de plată"):
            self._incaseaza_wizard(comanda, self.user_vanzator, suma=20000.01)
        self._incaseaza_wizard(comanda, self.user_vanzator, suma=15000)
        with self.assertRaisesRegex(UserError, "restul de plată .*5 000"):
            self._incaseaza_wizard(comanda, self.user_vanzator, suma=6000)
        plata = self._incaseaza_wizard(comanda, self.user_vanzator)  # implicit: restul
        self.assertEqual(plata.amount, 5000)
        self.assertEqual(comanda.rest_de_plata, 0)

    def test_r11_comanda_neconfirmata_refuzata(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        with self.assertRaisesRegex(UserError, "nu e confirmată"):
            self._incaseaza_wizard(comanda, self.user_vanzator, suma=1000)
        with self.assertRaisesRegex(UserError, "nu e confirmată"):
            self._plata_contabil(comanda, 1000, nr_bon_fiscal="B1").action_post()

    def test_r11_buton_incaseaza_doar_pe_comenzi_confirmate(self):
        arch = etree.fromstring(self.env["sale.order"].with_user(self.user_vanzator).get_views(
            [(False, "form")])["views"]["form"]["arch"])
        buton = arch.xpath("//header/button[@name='action_deschide_incasare']")[0]
        self.assertIn("state != 'sale'", buton.get("invisible"))
        self.assertIn("rest_de_plata", buton.get("invisible"))

    def test_r11_jurnale_pe_rol(self):
        Journal = self.env["account.journal"]
        company = self.env.company
        for user in (self.user_montator_test, self.user_productie):
            self.assertEqual(Journal.with_user(user)._mobila_nord_jurnale_permise(company), self.jurnal_teren)
        vanzari = Journal.with_user(self.user_vanzator)._mobila_nord_jurnale_permise(company)
        self.assertIn(self.jurnal_numerar, vanzari)
        self.assertIn(self.jurnal_teren, vanzari)
        self.assertNotIn(self.jurnal_banca, vanzari)
        self.assertIn(self.jurnal_banca, Journal.with_user(self.user_contabil)._mobila_nord_jurnale_permise(company))

        comanda = self._confirmata()
        with self.assertRaisesRegex(UserError, "Transferurile bancare le înregistrează Contabilul"):
            self._incaseaza_wizard(comanda, self.user_vanzator, suma=1000, jurnal=self.jurnal_banca,
                                   confirmare=self._atasament(comanda, "transfer.pdf"))
        plata = self._incaseaza_wizard(comanda, self.user_vanzator, suma=1000, jurnal=self.jurnal_teren)
        self.assertEqual(plata.stare_primire, "de_primit")

    def test_r11_dupa_postare_doar_contabilul_modifica_sau_anuleaza(self):
        comanda = self._confirmata()
        plata = self._incaseaza_wizard(comanda, self.user_vanzator, suma=8000)
        with self.assertRaises(AccessError):
            plata.with_user(self.user_vanzator).write({"amount": 1})
        with self.assertRaises(AccessError):
            plata.with_user(self.user_vanzator).action_cancel()
        with self.assertRaises(AccessError):
            plata.with_user(self.user_manager).action_draft()
        self.assertEqual(comanda.suma_achitata, 8000)

        plata.with_user(self.user_contabil).action_cancel()
        self.assertEqual(plata.state, "canceled")
        self.assertEqual((comanda.suma_achitata, comanda.rest_de_plata), (0, 20000))
        self.assertTrue(comanda.message_ids.filtered(lambda m: "Încasare anulată" in (m.body or "")))

    def test_r11_readusa_la_ciorna_nu_se_mai_numara(self):
        comanda = self._confirmata()
        plata = self._incaseaza_wizard(comanda, self.user_vanzator, suma=8000)
        plata.with_user(self.user_contabil).action_draft()
        self.assertEqual(comanda.suma_achitata, 0)
        plata.with_user(self.user_contabil).action_post()
        self.assertEqual(comanda.suma_achitata, 8000)

    def test_r11_contabilul_corecteaza_suma_cu_verificare(self):
        comanda = self._confirmata()
        plata = self._incaseaza_wizard(comanda, self.user_vanzator, suma=8000)
        plata.with_user(self.user_contabil).amount = 7000
        self.assertEqual(comanda.suma_achitata, 7000)
        with self.assertRaisesRegex(UserError, "mai mare decât restul de plată"):
            plata.with_user(self.user_contabil).amount = 25000

    def test_r11_incasare_fara_comanda_refuzata_daca_clientul_are_comenzi(self):
        self._confirmata()
        plata = self.env["account.payment"].with_user(self.user_contabil).create({
            "payment_type": "inbound", "partner_type": "customer", "partner_id": self.client_pf.id,
            "amount": 100, "journal_id": self.jurnal_numerar.id, "nr_bon_fiscal": "B1",
        })
        with self.assertRaisesRegex(UserError, "completați „Comandă”"):
            plata.action_post()

    def test_r11_client_diferit_de_comanda_refuzat(self):
        comanda = self._confirmata()
        plata = self._plata_contabil(comanda, 100, partner_id=self.client_pj.id)
        with self.assertRaisesRegex(UserError, "dar comanda"):
            plata.action_post()

    def test_r11_restituire_maxim_suma_achitata(self):
        comanda = self._confirmata()
        self._incaseaza(comanda, 5000)
        with self.assertRaisesRegex(UserError, "Restituirea"):
            self._incaseaza(comanda, 6000, tip="outbound")
        self._incaseaza(comanda, 2000, tip="outbound")
        self.assertEqual(comanda.suma_achitata, 3000)
        self.assertTrue(comanda.message_ids.filtered(lambda m: "Restituire înregistrată" in (m.body or "")))

    def test_plata_pe_factura_pj_se_leaga_de_comanda(self):
        comanda = self._confirmata(client=self.client_pj)
        factura = comanda.with_env(self.env)._create_invoices()
        factura.action_post()
        register = self.env["account.payment.register"].with_user(self.user_contabil).with_context(
            active_model="account.move", active_ids=factura.ids,
        ).create({"journal_id": self.jurnal_banca.id})
        self.assertEqual(register.comanda_id, comanda, "completată automat (o singură comandă)")
        register.action_create_payments()
        self.assertEqual(comanda.suma_achitata, 20000)
        self.assertEqual(comanda.incasare_ids.journal_id, self.jurnal_banca)

    def test_vanzari_vad_doar_incasarile_comenzilor(self):
        comanda = self._confirmata()
        self._incaseaza_wizard(comanda, self.user_vanzator, suma=1000)
        Payment = self.env["account.payment"].with_user(self.user_vanzator)
        self.assertTrue(Payment.search([("comanda_id", "=", comanda.id)]))
        self.assertFalse(Payment.search([("comanda_id", "=", False)]))
        with self.assertRaises(AccessError):
            Payment.create({
                "payment_type": "inbound", "partner_type": "customer", "partner_id": self.client_pf.id,
                "amount": 10, "journal_id": self.jurnal_numerar.id,
            })
