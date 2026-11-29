from odoo import SUPERUSER_ID, api

from odoo.addons.mobila_nord_comenzi.hooks import configureaza_compania


def migrate(cr, version):
    """Bazele instalate cu 20.0.1.0.0: moneda MDL, semnătura online oprită, adrese client."""
    configureaza_compania(api.Environment(cr, SUPERUSER_ID, {}))
