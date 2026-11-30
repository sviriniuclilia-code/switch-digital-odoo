from odoo import api, fields, models


class MobilaNordEtapa(models.Model):
    _name = "mobila_nord.etapa"
    _description = "Etapă comandă"
    _order = "sequence, id"

    name = fields.Char(string="Etapă", required=True, translate=True)
    sequence = fields.Integer(string="Ordine", required=True, default=10)
    cod = fields.Selection(
        [
            ("masurare", "Măsurare"),
            ("proiect", "Proiect"),
            ("productie", "Producție"),
            ("montaj", "Montaj"),
            ("finalizat", "Finalizat"),
        ],
        string="Cod",
        required=True,
        help="Logica regulilor se leagă de cod, nu de nume.",
    )
    procent_minim_achitat = fields.Float(
        string="Procent minim achitat (%)",
        help="Procentul minim achitat din totalul comenzii pentru a intra în această etapă.",
    )
    fold = fields.Boolean(string="Pliată în kanban")

    _cod_uniq = models.Constraint("UNIQUE(cod)", "Există deja o etapă cu acest cod.")
    _procent_range = models.Constraint(
        "CHECK(procent_minim_achitat >= 0 AND procent_minim_achitat <= 100)",
        "Procentul minim achitat trebuie să fie între 0 și 100.",
    )

    @api.model
    def _get_by_cod(self, cod):
        return self.sudo().search([("cod", "=", cod)], limit=1)
