"""Configurarea companiei pentru Mobila Nord, reproductibilă: rulează la instalare
(post_init_hook), la actualizări (migrations/) și se poate rula ca script
pe baza clientului real:

    docker compose run --rm -T odoo odoo shell -d <baza> --no-http <<'EOF'
    from odoo.addons.mobila_nord_comenzi.hooks import configureaza_compania
    configureaza_compania(env); env.cr.commit()
    EOF
"""
import logging

_logger = logging.getLogger(__name__)


def configureaza_compania(env, companies=None):
    """Idempotent. Pentru companiile din Moldova:
    - țara fiscală MD și moneda MDL (planul generic pune US/USD), doar dacă nu există contabilitate;
    - listele de prețuri ale companiei în MDL;
    - „Semnătură online” dezactivată (spec. 7.1), inclusiv pe ofertele deschise;
    - fără TVA (firma nu e plătitoare): fără taxe implicite pe companie, taxele planului
      generic (US) arhivate, scoase de pe produse și de pe liniile comenzilor nefacturate.
    Pentru toți utilizatorii interni: adresele client vizibile pe comandă („Adresa apartamentului”).
    """
    md = env.ref("base.md")
    mdl = env.ref("base.MDL")
    if companies is None:
        companies = env["res.company"].search([("partner_id.country_id", "=", md.id)])

    if companies and not mdl.active:
        mdl.active = True

    for company in companies:
        if company.account_fiscal_country_id != md:
            company.account_fiscal_country_id = md
        if company.currency_id != mdl:
            if company.root_id._existing_accounting():
                _logger.warning(
                    "Mobila Nord: compania %s are deja înregistrări contabile în %s; "
                    "moneda NU a fost schimbată în MDL.", company.name, company.currency_id.name,
                )
            else:
                company.currency_id = mdl
        pricelists = env["product.pricelist"].with_context(active_test=False).search([
            ("company_id", "in", (company.id, False)), ("currency_id", "!=", mdl.id),
        ])
        if pricelists:
            pricelists.currency_id = mdl

        # Semnătură online: oprită (semnarea e pe hârtie sau mSign, spec. 7.1)
        company.portal_confirmation_sign = False
        env["sale.order"].search([
            ("company_id", "=", company.id), ("state", "in", ("draft", "sent")),
            ("require_signature", "=", True),
        ]).require_signature = False

        _fara_taxe(env, company)
        jurnale_incasare(env, company)

    # Echivalentul setării „Adrese client” (Facturare → Setări): toți utilizatorii interni
    group_user = env.ref("base.group_user")
    group_adrese = env.ref("account.group_delivery_invoice_address")
    if group_adrese not in group_user.implied_ids:
        group_user.write({"implied_ids": [(4, group_adrese.id)]})


def _fara_taxe(env, company):
    """Firma nu e plătitoare de TVA (spec. 4, note): nicio taxă pe vânzări/cumpărări.
    La înregistrarea ca plătitor, TVA-ul se configurează separat (spec. 8)."""
    company.write({"account_sale_tax_id": False, "account_purchase_tax_id": False})
    Tax = env["account.tax"].with_context(active_test=False)
    taxe = Tax.search([("company_id", "child_of", company.id)])
    if not taxe:
        return
    produse = env["product.template"].with_context(active_test=False).search([
        "|", ("taxes_id", "in", taxe.ids), ("supplier_taxes_id", "in", taxe.ids),
    ])
    for produs in produse:
        produs.write({
            "taxes_id": [(3, t.id) for t in produs.taxes_id & taxe],
            "supplier_taxes_id": [(3, t.id) for t in produs.supplier_taxes_id & taxe],
        })
    # liniile comenzilor încă nefacturate (ex. S00006 în mobila_nord_dev)
    linii = env["sale.order.line"].search([
        ("company_id", "=", company.id), ("tax_ids", "in", taxe.ids),
        ("order_id.state", "in", ("draft", "sent", "sale")), ("invoice_lines", "=", False),
    ])
    for linie in linii:
        _logger.info("Mobila Nord: taxe scoase de pe %s / %s", linie.order_id.name, linie.product_id.display_name)
        linie.tax_ids = [(3, t.id) for t in linie.tax_ids & taxe]
    taxe.filtered("active").active = False


def jurnale_incasare(env, company):
    """Spec. 4.4: Numerar – oficiu și Numerar – teren (cu confirmarea primirii, R12).
    Jurnalul Bancă vine din planul de conturi. Nu redenumește și nu dublează jurnale existente."""
    Journal = env["account.journal"].with_context(active_test=False)
    numerar = Journal.search([("company_id", "=", company.id), ("type", "=", "cash")])
    vals = []
    if not numerar.filtered(lambda j: not j.mobila_nord_teren):
        vals.append({"name": "Numerar – oficiu", "code": "NUMO", "type": "cash", "company_id": company.id})
    if not numerar.filtered("mobila_nord_teren"):
        vals.append({
            "name": "Numerar – teren", "code": "NUMT", "type": "cash", "company_id": company.id,
            "mobila_nord_teren": True,
        })
    if vals:
        create = Journal.create(vals)
        _logger.info("Mobila Nord: jurnale create pentru %s: %s", company.name, ", ".join(create.mapped("name")))
    return Journal.search([("company_id", "=", company.id), ("type", "=", "cash")])


def post_init_hook(env):
    configureaza_compania(env)
    env["sale.order"].with_context(active_test=False).search([])._asigura_foaie_montaj()


def uninstall_hook(env):
    """La dezinstalare, eticheta câmpului vat pentru Moldova revine la cea standard (goală în `base`)."""
    env.ref("base.md").vat_label = False
    # „Aplicații” revine la regula modulului base_install_request (utilizatori interni „regular”)
    regular = env.ref("base.group_user_regular", raise_if_not_found=False)
    if regular:
        env.ref("base.menu_management").group_ids = [(6, 0, regular.ids)]
    env.ref("sales_team.group_sale_salesman").write({
        "implied_ids": [(3, env.ref("base.group_partner_manager").id)],
    })
