from odoo import SUPERUSER_ID, api

# Activitățile create automat în 20.0.3.0.0 erau de tip To-Do; se recunosc după rezumat.
PREFIXE = {"productie": "Producție: stabiliți termenul", "montaj": "Montaj: "}


def migrate(cr, version):
    """Activitățile automate vechi trec pe tipurile noi (Producție / Montaj), iar cele ale unei
    etape deja depășite se închid (marcate efectuate, cu mesaj), ca la corectura din 20.0.3.1.0."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    todo = env.ref("mail.mail_activity_data_todo")
    activitati = env["mail.activity"].search([
        ("res_model", "=", "mobila_nord.foaie_montaj"), ("activity_type_id", "=", todo.id),
    ])
    for cod, prefix in PREFIXE.items():
        tip = env.ref(f"mobila_nord_comenzi.activitate_{cod}")
        ale_etapei = activitati.filtered(lambda a, p=prefix: (a.summary or "").startswith(p))
        ale_etapei.activity_type_id = tip
        foi = env["mobila_nord.foaie_montaj"].browse(ale_etapei.mapped("res_id"))
        for foaie in foi.filtered(lambda f, c=cod: f.etapa_cod != c):
            ale_etapei.filtered(lambda a, f=foaie: a.res_id == f.id).action_feedback(
                feedback="Închisă automat: comanda a trecut în „%s”." % foaie.etapa_id.name
            )
