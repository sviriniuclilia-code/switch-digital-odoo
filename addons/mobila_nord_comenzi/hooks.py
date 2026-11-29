"""Configurarea companiei pentru Mobila Nord, reproductibilă: rulează la instalare
(post_init_hook), la actualizarea la 20.0.1.1.0 (migrations/) și se poate rula ca script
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
    - „Semnătură online” dezactivată (spec. 7.1), inclusiv pe ofertele deschise.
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

    # Echivalentul setării „Adrese client” (Facturare → Setări): toți utilizatorii interni
    group_user = env.ref("base.group_user")
    group_adrese = env.ref("account.group_delivery_invoice_address")
    if group_adrese not in group_user.implied_ids:
        group_user.write({"implied_ids": [(4, group_adrese.id)]})


def post_init_hook(env):
    configureaza_compania(env)


def uninstall_hook(env):
    """La dezinstalare, eticheta câmpului vat pentru Moldova revine la cea standard (goală în `base`)."""
    env.ref("base.md").vat_label = False
