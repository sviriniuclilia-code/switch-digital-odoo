from odoo import SUPERUSER_ID, api

from odoo.addons.mobila_nord_comenzi.hooks import configureaza_compania


def migrate(cr, version):
    """Bazele instalate înainte de 20.0.2.0.0: jurnalele Numerar – oficiu și Numerar – teren;
    „Încasat de” pe încasările existente = utilizatorul care le-a creat."""
    cr.execute("UPDATE account_payment SET incasat_de = create_uid WHERE incasat_de IS NULL")
    configureaza_compania(api.Environment(cr, SUPERUSER_ID, {}))
