from odoo import SUPERUSER_ID, api

from odoo.addons.mobila_nord_comenzi.hooks import configureaza_compania


def migrate(cr, version):
    """Bazele instalate înainte de 20.0.1.2.0: în plus, fără taxe (firma nu e plătitoare de TVA)."""
    configureaza_compania(api.Environment(cr, SUPERUSER_ID, {}))
