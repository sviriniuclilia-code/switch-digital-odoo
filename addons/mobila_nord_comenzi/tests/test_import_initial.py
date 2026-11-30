from datetime import date, datetime

from dateutil.relativedelta import relativedelta
from lxml import etree

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tools import file_open
from odoo.tools.binary import BinaryBytes
from odoo.tools.safe_eval import safe_eval

from .common import MobilaNordCommon

SABLON = "mobila_nord_comenzi/static/import/sablon-import-initial-mobila-nord.xlsx"

# Rezultatele așteptate din foaia „Verificare” a șablonului (date fictive, docs/mobila-nord-test/)
ASTEPTAT = {
    "masurare": (1, 0), "proiect": (3, 65845), "productie": (3, 93300),
    "montaj": (2, 20480), "finalizat": (3, 3200),
}


@tagged("post_install", "-at_install")
class TestImportInitialSablon(MobilaNordCommon):
    """Importul inițial din șablonul Excel (spec. 7.4) și tabloul pe datele importate (spec. 6)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        companie = {"company_id": cls.env.company.id, "company_ids": [Command.set(cls.env.company.ids)]}
        utilizatori = {
            "andrei.lupu": "sales_team.group_sale_salesman_all_leads",
            "elena.moraru": "mobila_nord_comenzi.group_manager",
            "natalia.cojocaru": "account.group_account_invoice",
            "sergiu.bodiu": "mobila_nord_comenzi.group_montator",
            "mihai.rotaru": "mobila_nord_comenzi.group_productie",
        }
        cls.utilizatori = {
            login: new_test_user(cls.env, login=f"{login}@mobilanord.example", groups=grupuri, **companie)
            for login, grupuri in utilizatori.items()
        }
        cls.admin = new_test_user(
            cls.env, login="admin.import.sablon",
            groups="base.group_system,mobila_nord_comenzi.group_manager,account.group_account_manager", **companie,
        )
        # jurnalele cu numele din spec. 4.4 (ca în baza clientului)
        cls.jurnal_numerar.name = "Numerar – oficiu"
        cls.jurnal_banca.name = "Bancă"
        with file_open(SABLON, "rb") as f:
            cls.fisier = BinaryBytes(f.read(), filename="sablon.xlsx")

    def _wizard(self, user=None):
        return self.env["mobila_nord.import.initial.wizard"].with_user(user or self.admin).create({
            "fisier": self.fisier, "nume_fisier": "sablon.xlsx",
        })

    def _importa(self):
        self._wizard().action_importa()
        return self.env["sale.order"].search([("name", "in", [f"C{i:03d}" for i in range(1, 13)])])

    # ------------------------------------------------ import
    def test_import_sablon_cifre_ca_in_foaia_verificare(self):
        comenzi = self._importa()
        self.assertEqual(len(comenzi), 12)
        for cod, (numar, rest) in ASTEPTAT.items():
            din_etapa = comenzi.filtered(lambda c, cod=cod: c.etapa_id.cod == cod)
            self.assertEqual(len(din_etapa), numar, cod)
            self.assertAlmostEqual(sum(din_etapa.mapped("rest_de_plata")), rest, places=2, msg=cod)
        self.assertAlmostEqual(sum(comenzi.mapped("rest_de_plata")), 182825, places=2)
        c004 = comenzi.filtered(lambda c: c.name == "C004")
        self.assertTrue(c004.exceptie_avans_aprobata)
        self.assertEqual(c004.exceptie_avans_aprobat_de, self.utilizatori["elena.moraru"])
        c009 = comenzi.filtered(lambda c: c.name == "C009")
        self.assertTrue(c009.finalizat_cu_rest)
        self.assertEqual(c009.tip_client, "pj")
        self.assertTrue(comenzi.filtered(lambda c: c.name == "C001").message_ids.filtered(
            lambda m: "Importată inițial" in (m.body or "")))

    def test_incasarile_istorice_din_teren_sunt_primite(self):
        comenzi = self._importa()
        teren = comenzi.incasare_ids.filtered(lambda p: p.journal_id == self.jurnal_teren)
        self.assertEqual(len(teren), 3)
        self.assertEqual(set(teren.mapped("stare_primire")), {"primit"})
        self.assertTrue(all(p.state == "paid" for p in comenzi.incasare_ids))
        i006 = teren.filtered(lambda p: p.memo == "I006")
        self.assertEqual(i006.incasat_de, self.utilizatori["mihai.rotaru"])
        self.assertEqual(i006.primire_confirmata_de, self.utilizatori["natalia.cojocaru"])

    def test_dupa_import_regulile_se_aplica(self):
        comenzi = self._importa()
        c011 = comenzi.filtered(lambda c: c.name == "C011")
        with self.assertRaisesRegex(UserError, "nu poate intra în Producție"):
            c011.with_user(self.utilizatori["andrei.lupu"]).etapa_id = self.etapa["productie"]
        c010 = comenzi.filtered(lambda c: c.name == "C010")
        c010.with_user(self.utilizatori["andrei.lupu"]).etapa_id = self.etapa["productie"]
        self.assertEqual(c010.etapa_id, self.etapa["productie"])

    def test_numele_fisierului_se_reincarca(self):
        """Câmpul cu numele fișierului nu e ascuns static: interfața îl reîncarcă după „Verifică fișierul”."""
        arch = etree.fromstring(self.env["mobila_nord.import.initial.wizard"].with_user(self.admin).get_views(
            [(False, "form")])["views"]["form"]["arch"])
        camp = arch.xpath("//field[@name='nume_fisier']")[0]
        self.assertNotIn(camp.get("invisible"), ("1", "True"))
        self.assertEqual(arch.xpath("//field[@name='fisier']")[0].get("filename"), "nume_fisier")
        wizard = self._wizard()
        wizard.action_verifica()
        self.assertEqual(wizard.nume_fisier, "sablon.xlsx")

    def test_verificarea_nu_salveaza_nimic(self):
        wizard = self._wizard()
        wizard.action_verifica()
        self.assertIn("nimic nu a fost salvat", wizard.rezultat)
        self.assertIn("✓", wizard.rezultat)
        self.assertNotIn("✗", wizard.rezultat)
        self.assertFalse(self.env["sale.order"].search([("name", "=", "C001")]))
        self.assertFalse(self.env["res.partner"].search([("ref", "=", "CL01")]), "nici clienții probei")
        # Ca la sfârșitul unei cereri din interfață: coada precommit nu trebuie să mai conțină
        # nimic din probă (mesaje, abonați, istoric) – altfel „Înregistrare lipsă” la commit.
        self.env.flush_all()
        self.env.cr.precommit.run()
        self.env.cr.postcommit.run()
        wizard.action_importa()  # după probă, importul real merge în aceeași tranzacție
        self.assertTrue(self.env["sale.order"].search([("name", "=", "C001")]))

    def test_import_fara_limba_in_context(self):
        """Apelul RPC nu are limbă în context: jurnalele („Bancă”), unitățile și etapele se găsesc
        după numele din fișier în oricare limbă activă."""
        self.env["res.lang"]._activate_lang("ro_RO")
        self.jurnal_banca.with_context(lang="en_US").name = "Bank"
        self.jurnal_banca.with_context(lang="ro_RO").name = "Bancă"
        self._wizard().with_context(lang="en_US").action_importa()
        self.assertTrue(self.env["sale.order"].search([("name", "=", "C005")]).incasare_ids)

    def test_doar_administratorul_si_o_singura_data(self):
        with self.assertRaises(AccessError):
            self._wizard(self.user_manager).action_importa()
        self._importa()
        with self.assertRaisesRegex(UserError, "există deja"):
            self._wizard().action_importa()

    def test_utilizator_lipsa_opreste_tot_importul(self):
        self.utilizatori["sergiu.bodiu"].login = "altul@mobilanord.example"
        with self.assertRaisesRegex(UserError, "sergiu.bodiu@mobilanord.example"):
            self._wizard().action_importa()
        self.assertFalse(self.env["sale.order"].search([("name", "=", "C001")]), "nimic creat")

    # ------------------------------------------------ tablou pe datele importate
    def _filtru(self, nume):
        arch = etree.fromstring(self.env["sale.order"].get_views([(False, "search")])["views"]["search"]["arch"])
        domeniu = arch.xpath(f"//filter[@name='{nume}']")[0].get("domain")
        return safe_eval(domeniu, {
            "context_today": date.today, "relativedelta": relativedelta, "uid": self.env.uid,
            "datetime": datetime,
        })

    def test_filtre_salvate(self):
        comenzi = self._importa()
        SaleOrder = self.env["sale.order"]
        nume = lambda filtru: set(SaleOrder.search(self._filtru(filtru) + [("id", "in", comenzi.ids)]).mapped("name"))  # noqa: E731
        self.assertEqual(nume("in_productie"), {"C003", "C004", "C005"})
        self.assertEqual(nume("productie_exceptie"), {"C004"})
        self.assertEqual(nume("finalizate_cu_rest"), {"C009"})
        self.assertEqual(nume("finalizate_2_ani"), {"C012"})
        self.assertEqual(nume("fara_avans"), {"C004", "C011"})
        # contractele semnate nu se importă din Excel (se încarcă apoi manual): după încărcare, comanda iese din filtru
        self.assertIn("C003", nume("fara_contract"))
        self.assertNotIn("C001", nume("fara_contract"), "Măsurare: încă nu are contract, nu e marcată")
        c003 = comenzi.filtered(lambda c: c.name == "C003")
        c003.contract_semnat_ids = self._atasament(c003, "contract-C003.pdf")
        self.assertNotIn("C003", nume("fara_contract"))
        self.assertEqual(nume("cu_rest"), {"C003", "C004", "C005", "C006", "C009", "C010", "C011"})

    def test_titlul_coloanei_kanban_numar_si_rest(self):
        comenzi = self._importa()
        rezultat = self.env["sale.order"].with_user(self.utilizatori["elena.moraru"]).with_context(
            mobila_nord_tablou=1, read_group_expand=True,
        ).web_read_group([("id", "in", comenzi.ids)], ["etapa_id"], auto_unfold=True)
        titluri = {g["etapa_id"][0]: g["etapa_id"][1] for g in rezultat["groups"] if g["etapa_id"]}
        moneda = self.env.company.currency_id.name
        # numărul de comenzi îl adaugă Odoo după titlu, pe toate coloanele: nu se repetă în titlu
        self.assertEqual(titluri[self.etapa["productie"].id], f"Producție · 93 300 {moneda}")
        self.assertEqual(titluri[self.etapa["masurare"].id], f"Măsurare · 0 {moneda}")
        self.assertEqual(titluri[self.etapa["finalizat"].id], f"Finalizat · 3 200 {moneda}")
        numar = {g["etapa_id"][0]: g["__count"] for g in rezultat["groups"] if g["etapa_id"]}
        self.assertEqual(numar[self.etapa["productie"].id], 3, "numărul pe care îl afișează Odoo")
        # în listă (fără auto_unfold) titlul rămâne numele etapei
        lista = self.env["sale.order"].with_context(mobila_nord_tablou=1).web_read_group(
            [("id", "in", comenzi.ids)], ["etapa_id"])
        self.assertIn("Producție", {g["etapa_id"][1] for g in lista["groups"]})

    def test_antet_kanban_suma_rest_pe_etapa(self):
        comenzi = self._importa()
        grupuri = self.env["sale.order"].with_user(self.utilizatori["elena.moraru"])._read_group(
            [("id", "in", comenzi.ids)], ["etapa_id"], ["__count", "rest_de_plata:sum"],
        )
        pe_etapa = {etapa.cod: (numar, rest) for etapa, numar, rest in grupuri}
        for cod, (numar, rest) in ASTEPTAT.items():
            self.assertEqual(pe_etapa[cod][0], numar)
            self.assertAlmostEqual(pe_etapa[cod][1], rest, places=2)
