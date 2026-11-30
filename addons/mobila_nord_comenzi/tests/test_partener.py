from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import IDNO_FICTIV, TELEFON_FICTIV, MobilaNordCommon


@tagged("post_install", "-at_install")
class TestPartener(MobilaNordCommon):
    """Tip client, IDNO (câmpul vat) și R10."""

    def test_idno_13_cifre_fara_validare_tva(self):
        firma = self.env["res.partner"].create({
            "name": "Altă Firmă Exemplu SRL",
            "tip_client": "pj",
            "country_id": self.md.id,
            "vat": "1003600000000",
        })
        self.assertEqual(firma.vat, "1003600000000", "IDNO-ul se păstrează exact, fără format TVA")
        self.assertEqual(self.client_pj.vat, IDNO_FICTIV)
        self.assertEqual(self.md.vat_label, "IDNO", "eticheta câmpului vat pentru Moldova")

    def test_is_company_urmeaza_tip_client(self):
        pj_fara_idno = self.env["res.partner"].create({"name": "Firma Fără IDNO SRL", "tip_client": "pj"})
        self.assertTrue(pj_fara_idno.is_company, "PJ fără IDNO rămâne PJ")
        pf_cu_vat = self.env["res.partner"].create({
            "name": "Persoană Exemplu", "tip_client": "pf", "vat": "2000000000002", "country_id": self.md.id,
        })
        self.assertFalse(pf_cu_vat.is_company, "PF cu vat completat rămâne PF")

    def test_contact_copil_mosteneste_tipul(self):
        contact = self.env["res.partner"].create({"name": "Persoană Contact Exemplu", "parent_id": self.client_pj.id})
        self.assertEqual(contact.tip_client, "pj")
        self.assertFalse(contact.is_company, "persoana de contact nu e companie")
        self.assertEqual(contact.commercial_partner_id, self.client_pj)
        self.client_pj.tip_client = "pf"
        self.assertEqual(contact.tip_client, "pf", "tipul se propagă de la firmă")

    def test_r10_comanda_fara_telefon(self):
        fara_tel = self.env["res.partner"].create({"name": "Client Fără Telefon", "tip_client": "pf"})
        with self.assertRaisesRegex(ValidationError, "lipsesc: telefonul"):
            self._comanda(client=fara_tel)
        fara_tel.phone = TELEFON_FICTIV
        self.assertTrue(self._comanda(client=fara_tel))

    def test_r10_comanda_fara_tip_client(self):
        fara_tip = self.env["res.partner"].create({"name": "Client Fără Tip", "phone": TELEFON_FICTIV})
        with self.assertRaisesRegex(ValidationError, "Tip client"):
            self._comanda(client=fara_tip)

    def test_r10_comanda_pentru_persoana_de_contact(self):
        contact = self.env["res.partner"].create({"name": "Contact Exemplu", "parent_id": self.client_pj.id})
        comanda = self._comanda(client=contact)
        self.assertEqual(comanda.tip_client, "pj", "telefonul și tipul se iau de la firmă")

    def test_r10_factura_pj_fara_idno(self):
        firma = self.env["res.partner"].create({
            "name": "Firma Fără IDNO SRL", "tip_client": "pj", "phone": TELEFON_FICTIV,
        })
        factura = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": firma.id,
            "invoice_line_ids": [Command.create({
                "product_id": self.produs.id, "quantity": 1, "price_unit": 100, "tax_ids": [Command.clear()],
            })],
        })
        with self.assertRaisesRegex(UserError, "nu are IDNO"):
            factura.action_post()
        firma.vat = IDNO_FICTIV
        factura.action_post()
        self.assertEqual(factura.state, "posted")
