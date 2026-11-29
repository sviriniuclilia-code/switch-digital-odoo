from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import Form, tagged

from ..models.res_partner import CTX_CLIENT_NOU
from .common import TELEFON_FICTIV, MobilaNordCommon

VEDERE_CLIENT_NOU = "mobila_nord_comenzi.view_partner_form_client_nou"


@tagged("post_install", "-at_install")
class TestClientNou(MobilaNordCommon):
    """Client nou creat din câmpul „Client” al comenzii (fereastra „Client nou”) și mesajul R10."""

    def _partner_env(self):
        return self.env["res.partner"].with_user(self.user_vanzator).with_context(
            **{CTX_CLIENT_NOU: True, "default_name": "Client Nou Exemplu"}
        )

    def test_campul_client_fara_creare_rapida(self):
        arch = self.env["sale.order"].with_user(self.user_vanzator).get_views([(False, "form")])["views"]["form"]["arch"]
        self.assertIn("no_quick_create", arch)
        self.assertIn(VEDERE_CLIENT_NOU, arch)

    def test_fereastra_cere_telefon_si_tip(self):
        form = Form(self._partner_env(), view=VEDERE_CLIENT_NOU)
        self.assertEqual(form.name, "Client Nou Exemplu", "numele scris în câmpul Client se preia")
        form.tip_client = "pf"
        with self.assertRaises(AssertionError):  # telefon obligatoriu în fereastră
            form.save()

    def test_server_refuza_client_nou_fara_telefon(self):
        with self.assertRaisesRegex(ValidationError, "Completați: Telefon"):
            self._partner_env().create({"name": "Client Nou Exemplu", "tip_client": "pf"})
        with self.assertRaisesRegex(ValidationError, "Tip client, Telefon"):
            self._partner_env().create({"name": "Client Nou Exemplu"})

    def test_cu_telefon_comanda_se_salveaza(self):
        form = Form(self._partner_env(), view=VEDERE_CLIENT_NOU)
        form.tip_client = "pf"
        form.phone = TELEFON_FICTIV
        form.street = "str. Exemplu 1, ap. 2"
        form.city = "Bălți"
        client = form.save()
        comanda = self.env["sale.order"].with_user(self.user_vanzator).create({
            "partner_id": client.id,
            "tip_mobila": "dulap",
            "order_line": [Command.create({"product_id": self.produs.id, "price_unit": 1000})],
        })
        self.assertEqual(comanda.partner_id, client)
        self.assertEqual(comanda.tip_client, "pf")

    def test_idno_in_fereastra_doar_pentru_pj(self):
        form = Form(self._partner_env(), view=VEDERE_CLIENT_NOU)
        form.tip_client = "pj"
        form.phone = TELEFON_FICTIV
        form.vat = "1000000000002"
        self.assertEqual(form.save().vat, "1000000000002")

    def test_mesaj_r10_spune_ce_lipseste_si_la_cine(self):
        fara_date = self.env["res.partner"].create({"name": "Client Incomplet"})
        with self.assertRaises(ValidationError) as err:
            self._comanda(client=fara_date)
        mesaj = str(err.exception)
        self.assertIn("„Client Incomplet”", mesaj)
        self.assertIn("telefonul", mesaj)
        self.assertIn("Tip client", mesaj)

    def test_vanzari_pot_crea_clienti(self):
        self.assertIn(self.env.ref("base.group_partner_manager"), self.user_vanzator.all_group_ids)
        self.assertNotIn(self.env.ref("base.group_partner_manager"), self.user_productie.all_group_ids)
