from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from ..models.tools import CTX_IMPORT_INITIAL
from .common import MobilaNordCommon


@tagged("post_install", "-at_install")
class TestFoaieMontaj(MobilaNordCommon):
    """Foaia de montaj (varianta A): Producție și Montator, fără acces la comandă și la prețuri."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.alt_montator = new_test_user(
            cls.env, login="ion.montator2", name="Alt Montator Exemplu",
            groups="mobila_nord_comenzi.group_montator",
            company_id=cls.env.company.id, company_ids=[Command.set(cls.env.company.ids)],
        )

    def _foaie(self, comanda, user):
        return self.env["mobila_nord.foaie_montaj"].with_user(user).browse(comanda.foaie_montaj_id.id)

    def _in_productie(self, suma=None):
        comanda = self._comanda()
        comanda.fisiere_proiect_ids = [Command.link(self._atasament(comanda, "proiect.pdf").id)]
        self._la_productie(comanda, suma)
        return comanda

    # ------------------------------------------------ 1:1, conținut, fără prețuri
    def test_foaie_creata_automat_una_pe_comanda(self):
        comanda = self._comanda()
        self.assertEqual(len(comanda.foaie_montaj_ids), 1)
        with self.assertRaises(Exception):
            with self.cr.savepoint():
                self.env["mobila_nord.foaie_montaj"].create({"comanda_id": comanda.id})

    def test_foaia_nu_are_preturi(self):
        campuri = self.env["mobila_nord.foaie_montaj"]._fields
        for interzis in ("amount_total", "amount_untaxed", "order_line", "price_unit", "suma_achitata"):
            self.assertNotIn(interzis, campuri)

    def test_productia_vede_datele_de_lucru_fara_comanda(self):
        comanda = self._in_productie()
        foaie = self._foaie(comanda, self.user_productie)
        self.assertEqual(foaie.client_nume, "Client Exemplu")
        self.assertEqual(foaie.client_telefon, "+373 60 000 000")
        self.assertIn("Bălți", foaie.adresa_montaj)
        self.assertIn("3,20 m", foaie.dimensiuni)
        self.assertEqual(foaie.de_incasat, 10000)
        with self.assertRaises(AccessError):
            comanda.with_user(self.user_productie).read(["amount_total"])

    def test_formularul_se_incarca_pentru_productie_si_montator(self):
        """Ca în interfață: web_read cu câmpurile din formular, inclusiv fișierele comenzii."""
        comanda = self._in_productie()
        spec = {
            "name": {}, "client_nume": {}, "client_telefon": {}, "adresa_montaj": {}, "de_incasat": {},
            "etapa_id": {"fields": {"display_name": {}}}, "montator_id": {"fields": {"display_name": {}}},
            "poze_masurare_ids": {"fields": {"name": {}, "mimetype": {}}},
            "fisiere_proiect_ids": {"fields": {"name": {}, "mimetype": {}}},
            "poze_montaj_ids": {"fields": {"name": {}, "mimetype": {}}},
            "poate_planifica": {},
        }
        date = self._foaie(comanda, self.user_productie).web_read(spec)[0]
        self.assertEqual(date["poze_masurare_ids"][0]["name"], "poza.jpg")
        self.assertEqual(date["fisiere_proiect_ids"][0]["name"], "proiect.pdf")
        self.assertTrue(date["poate_planifica"])
        comanda.montator_id = self.user_montator_test
        comanda.etapa_id = self.etapa["montaj"]
        date = self._foaie(comanda, self.user_montator_test).web_read(spec)[0]
        self.assertEqual(date["montator_id"]["display_name"], "Montator Exemplu")
        self.assertFalse(date["poate_planifica"])

    # ------------------------------------------------ cine vede ce foaie
    def test_productia_vede_doar_productie_si_montaj(self):
        in_proiect = self._comanda()
        self._la_proiect(in_proiect)
        in_productie = self._in_productie()
        vazute = self.env["mobila_nord.foaie_montaj"].with_user(self.user_productie).search([])
        self.assertIn(in_productie.foaie_montaj_id, vazute)
        self.assertNotIn(in_proiect.foaie_montaj_id, vazute)
        with self.assertRaises(AccessError):
            self._foaie(in_proiect, self.user_productie).read(["client_nume"])

    def test_montatorul_vede_doar_montajele_lui(self):
        comanda = self._comanda()
        self._la_montaj(comanda)  # montator: user_montator_test
        in_productie = self._in_productie()
        Foaie = self.env["mobila_nord.foaie_montaj"]
        self.assertEqual(Foaie.with_user(self.user_montator_test).search([]), comanda.foaie_montaj_id)
        self.assertFalse(Foaie.with_user(self.alt_montator).search([]))
        self.assertNotIn(in_productie.foaie_montaj_id, Foaie.with_user(self.user_montator_test).search([]))

    # ------------------------------------------------ atașamente prin foaie
    def test_atasamente_doar_cele_de_pe_foaie(self):
        comanda = self._in_productie()
        poza = comanda.poze_masurare_ids
        proiect = comanda.fisiere_proiect_ids
        contract = comanda.contract_semnat_ids
        Attachment = self.env["ir.attachment"].with_user(self.user_productie)
        self.assertEqual(Attachment.browse(poza.id).name, "poza.jpg")
        self.assertEqual(Attachment.browse(proiect.id).name, "proiect.pdf")
        with self.assertRaises(AccessError):
            Attachment.browse(contract.id).read(["name"])
        with self.assertRaises(AccessError):
            Attachment.browse(poza.id).with_user(self.user_montator_test).read(["name"])

    def test_atasamentele_comenzii_in_proiect_raman_inaccesibile(self):
        comanda = self._comanda()
        self._la_proiect(comanda)
        with self.assertRaises(AccessError):
            self.env["ir.attachment"].with_user(self.user_productie).browse(comanda.poze_masurare_ids.id).read(["name"])

    def test_montatorul_pierde_accesul_dupa_finalizare(self):
        comanda = self._comanda()
        self._la_montaj(comanda)
        poza = comanda.poze_masurare_ids
        Attachment = self.env["ir.attachment"].with_user(self.user_montator_test)
        self.assertTrue(Attachment.browse(poza.id).read(["name"]))
        self._incaseaza(comanda, comanda.rest_de_plata)
        comanda.etapa_id = self.etapa["finalizat"]
        Attachment.invalidate_model()
        with self.assertRaises(AccessError):
            Attachment.browse(poza.id).read(["name"])

    # ------------------------------------------------ modificări pe rol
    def test_productia_planifica_pe_comanda(self):
        comanda = self._in_productie()
        foaie = self._foaie(comanda, self.user_productie)
        self._flush_tracking()
        foaie.write({"termen_productie": "2027-01-20", "montator_id": self.user_montator_test.id,
                     "nota_montaj": "Blat livrat separat"})
        self.assertEqual(str(comanda.termen_productie), "2027-01-20")
        self.assertEqual(comanda.montator_id, self.user_montator_test)
        self.assertEqual(comanda.nota_montaj, "Blat livrat separat")
        mesaj = self._mesaje_tracking(comanda, "Montator").filtered(
            lambda m: m.author_id == self.user_productie.partner_id)
        self.assertTrue(mesaj, "istoricul comenzii arată utilizatorul Producție, nu superutilizatorul")

    def test_montatorul_doar_nota_si_poze(self):
        comanda = self._comanda()
        self._la_montaj(comanda)
        foaie = self._foaie(comanda, self.user_montator_test)
        with self.assertRaisesRegex(AccessError, "Termen"):
            foaie.write({"termen_productie": "2027-01-20"})
        with self.assertRaises(AccessError):
            foaie.write({"montator_id": self.alt_montator.id})
        foaie.write({"nota_montaj": "Montaj terminat, client mulțumit"})
        poza = self.env["ir.attachment"].with_user(self.user_montator_test).create({
            "name": "montaj.jpg", "raw": b"poza fictiva", "res_model": "mobila_nord.foaie_montaj", "res_id": foaie.id,
        })
        foaie.write({"poze_montaj_ids": [Command.link(poza.id)]})
        self.assertIn(poza, comanda.poze_montaj_ids)
        self.assertEqual(comanda.nota_montaj, "Montaj terminat, client mulțumit")

    # ------------------------------------------------ etape de pe foaie (R1, R6, R7, R8)
    def test_productia_muta_in_montaj_doar_cu_montator(self):
        comanda = self._in_productie()
        foaie = self._foaie(comanda, self.user_productie)
        with self.assertRaisesRegex(UserError, "[Mm]ontator"):
            foaie.action_urmatoarea_etapa()
        foaie.montator_id = self.user_montator_test
        foaie.action_urmatoarea_etapa()
        self.assertEqual(comanda.etapa_id, self.etapa["montaj"])
        with self.assertRaises(AccessError):
            foaie.action_urmatoarea_etapa()  # Montaj → Finalizat nu e al Producției

    def test_montatorul_finalizeaza_doar_fara_rest(self):
        comanda = self._comanda()
        self._la_montaj(comanda)
        foaie = self._foaie(comanda, self.user_montator_test)
        with self.assertRaisesRegex(UserError, "mai este de încasat"):
            foaie.action_urmatoarea_etapa()
        self.assertEqual(comanda.etapa_id, self.etapa["montaj"])
        with self.assertRaises(AccessError):
            self._foaie(comanda, self.alt_montator).action_urmatoarea_etapa()

    def test_montatorul_incaseaza_restul_si_finalizeaza(self):
        comanda = self._comanda(total=30000)
        self._la_montaj(comanda)  # 15 000 achitat
        foaie = self._foaie(comanda, self.user_montator_test)
        self.assertEqual(foaie.de_incasat, 15000)
        actiune = foaie.action_incaseaza()
        self.assertEqual(actiune["context"]["default_comanda_id"], comanda.id)
        wizard = self.env["mobila_nord.incasare.wizard"].with_user(self.user_montator_test).create({
            "comanda_id": comanda.id, "nr_bon_fiscal": "BON-0100",
        })
        self.assertEqual(wizard.jurnal_id, self.jurnal_teren, "doar Numerar – teren")
        self.assertEqual(wizard.jurnale_permise_ids, self.jurnal_teren)
        self.assertEqual(wizard.suma, 15000)
        self.assertEqual(wizard.comanda_nume, comanda.name)
        wizard.action_incaseaza()
        plata = comanda.incasare_ids.filtered(lambda p: p.journal_id == self.jurnal_teren)
        self.assertEqual(plata.incasat_de, self.user_montator_test)
        self.assertEqual(plata.stare_primire, "de_primit")
        self.assertEqual(comanda.rest_de_plata, 0)
        with self.assertRaises(AccessError):
            plata.with_user(self.user_montator_test).write({"amount": 1})
        with self.assertRaises(AccessError):
            plata.with_user(self.user_montator_test).action_cancel()
        foaie.action_urmatoarea_etapa()
        self.assertEqual(comanda.etapa_id, self.etapa["finalizat"])

    def test_montatorul_nu_alege_alt_jurnal(self):
        comanda = self._comanda()
        self._la_montaj(comanda)
        with self.assertRaisesRegex(UserError, "Numerar – teren"):
            self.env["mobila_nord.incasare.wizard"].with_user(self.user_montator_test).create({
                "comanda_id": comanda.id, "nr_bon_fiscal": "B1", "suma": 100, "jurnal_id": self.jurnal_numerar.id,
            }).action_incaseaza()

    def test_montatorul_nu_incaseaza_pe_comanda_altuia(self):
        comanda = self._comanda()
        self._la_montaj(comanda)
        with self.assertRaises(AccessError):
            self.env["mobila_nord.incasare.wizard"].with_user(self.alt_montator).create({
                "comanda_id": comanda.id, "nr_bon_fiscal": "B1", "suma": 100,
            }).action_incaseaza()

    # ------------------------------------------------ activități (base_automation)
    def test_activitati_la_intrarea_in_productie_si_montaj(self):
        comanda = self._in_productie()
        foaie = comanda.foaie_montaj_id
        activitati = foaie.activity_ids
        self.assertIn(self.user_productie, activitati.user_id, "activitate pentru Producție")
        comanda.montator_id = self.user_montator_test
        comanda.etapa_id = self.etapa["montaj"]
        montaj = foaie.activity_ids.filtered(lambda a: a.user_id == self.user_montator_test)
        self.assertEqual(len(montaj), 1, "activitate pentru montatorul desemnat")
        self.assertIn(comanda.name, montaj.summary)

    # ------------------------------------------------ PDF-uri
    def test_pdf_foaie_fara_preturi(self):
        comanda = self._comanda(total=30000)
        self._la_montaj(comanda)
        html = self.env["ir.actions.report"].with_user(self.user_montator_test)._render_qweb_html(
            "mobila_nord_comenzi.report_foaie_montaj", comanda.foaie_montaj_id.ids,
        )[0].decode()
        self.assertIn("Client Exemplu", html)
        self.assertIn("De încasat", html)
        self.assertNotIn("Corp bucătărie", html, "fără liniile ofertei")
        self.assertNotIn("30", html.split("De încasat")[0].split("Data montajului")[-1], "fără total")

    def test_pdf_contract_conditii_pf_si_pj(self):
        for client, text in ((self.client_pf, "bonului fiscal"), (self.client_pj, "e-Factura")):
            comanda = self._comanda(client=client)
            html = self.env["ir.actions.report"]._render_qweb_html("sale.action_report_saleorder", comanda.ids)[0].decode()
            self.assertIn("Condiții comerciale", html)
            self.assertIn("Avans: 50%", html)
            self.assertIn("10", html)
            self.assertIn("nu este plătitor de TVA", html)
            self.assertIn(text, html)

    # ------------------------------------------------ corecturi după retestare (S00017)
    def test_montator_doar_din_grupul_montator(self):
        comanda = self._in_productie()
        with self.assertRaisesRegex(ValidationError, "rolul Montator"):
            self._foaie(comanda, self.user_productie).write({"montator_id": self.user_vanzator.id})
        with self.assertRaisesRegex(ValidationError, "rolul Montator"):
            comanda.with_user(self.user_vanzator).write({"montator_id": self.user_vanzator.id})
        with self.assertRaisesRegex(ValidationError, "rolul Montator"):
            comanda.with_user(self.user_manager).montator_id = self.user_productie
        self.assertFalse(comanda.montator_id)
        # import (load) de Administrator, cu indicatorul de import inițial: tot refuzat
        admin = new_test_user(
            self.env, login="admin.import.montator", groups="base.group_system,mobila_nord_comenzi.group_manager",
            company_id=self.env.company.id, company_ids=[Command.set(self.env.company.ids)],
        )
        xmlid = comanda.with_env(self.env).export_data(["id"])["datas"][0][0]
        rezultat = self.env["sale.order"].with_user(admin).with_context(**{CTX_IMPORT_INITIAL: True}).load(
            ["id", "montator_id"], [[xmlid, self.user_vanzator.name]],
        )
        self.assertFalse(rezultat["ids"])
        self.assertTrue(any("rolul Montator" in m["message"] for m in rezultat["messages"]), rezultat["messages"])
        self._foaie(comanda, self.user_productie).montator_id = self.user_montator_test
        self.assertEqual(comanda.montator_id, self.user_montator_test)

    def test_montator_vechi_invalid_nu_blocheaza_alte_campuri(self):
        comanda = self._in_productie()
        self.env.cr.execute("UPDATE sale_order SET montator_id = %s WHERE id = %s", (self.user_vanzator.id, comanda.id))
        comanda.invalidate_recordset(["montator_id"])
        comanda.foaie_montaj_id.invalidate_recordset()
        comanda.with_user(self.user_vanzator).write({"nota_montaj": "Notă nouă"})
        self._foaie(comanda, self.user_productie).write({"termen_productie": "2027-02-01"})
        self.assertEqual(comanda.montator_id, self.user_vanzator, "datele vechi nu se schimbă")

    def test_dupa_finalizare_montatorul_revine_la_lista(self):
        comanda = self._comanda()
        self._la_montaj(comanda)
        self._incaseaza(comanda, comanda.rest_de_plata)
        rezultat = self._foaie(comanda, self.user_montator_test).action_urmatoarea_etapa()
        self.assertEqual(comanda.etapa_id, self.etapa["finalizat"])
        self.assertEqual(rezultat["tag"], "display_notification")
        self.assertIn(comanda.name, rezultat["params"]["message"])
        self.assertIn("Finalizat", rezultat["params"]["message"])
        # prin xmlid: clientul încarcă acțiunea cu /web/action/load (textul de ajutor ca HTML)
        self.assertEqual(rezultat["params"]["next"], "mobila_nord_comenzi.action_foaie_montaj")
        actiune = self.env.ref(rezultat["params"]["next"])
        self.assertEqual(actiune.target, "main", "fără breadcrumb spre foaia care nu mai e vizibilă")
        self.assertTrue(str(actiune.help).startswith("<p"), "textul de ajutor e HTML")

    def test_productia_ramane_pe_foaie_dupa_montaj(self):
        comanda = self._in_productie()
        foaie = self._foaie(comanda, self.user_productie)
        foaie.montator_id = self.user_montator_test
        self.assertIs(foaie.action_urmatoarea_etapa(), True, "foaia rămâne vizibilă în Montaj: se reîncarcă")

    def test_activitatile_se_inchid_la_iesirea_din_etapa(self):
        comanda = self._in_productie()
        foaie = comanda.foaie_montaj_id
        tip_productie = self.env.ref("mobila_nord_comenzi.activitate_productie")
        tip_montaj = self.env.ref("mobila_nord_comenzi.activitate_montaj")
        self.assertTrue(foaie.activity_ids.filtered(lambda a: a.activity_type_id == tip_productie))
        comanda.montator_id = self.user_montator_test
        comanda.etapa_id = self.etapa["montaj"]
        self.assertFalse(foaie.activity_ids.filtered(lambda a: a.activity_type_id == tip_productie),
                         "activitatea Producției s-a închis")
        self.assertTrue(foaie.message_ids.filtered(lambda m: "Închisă automat" in (m.body or "")))
        # montator schimbat în Montaj: activitatea trece la noul montator
        comanda.montator_id = self.alt_montator
        montaj = foaie.activity_ids.filtered(lambda a: a.activity_type_id == tip_montaj)
        self.assertEqual(montaj.user_id, self.alt_montator)
        self._incaseaza(comanda, comanda.rest_de_plata)
        comanda.etapa_id = self.etapa["finalizat"]
        self.assertFalse(foaie.activity_ids, "nicio activitate deschisă după Finalizat")
        self.assertFalse(self.env["mail.activity"].search([("user_id", "=", self.alt_montator.id)]))
