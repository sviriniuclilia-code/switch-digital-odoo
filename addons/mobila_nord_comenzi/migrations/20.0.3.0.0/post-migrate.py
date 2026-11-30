from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Bazele instalate înainte de 20.0.3.0.0: câte o foaie de montaj pentru fiecare comandă existentă."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env["sale.order"].with_context(active_test=False).search([])._asigura_foaie_montaj()
