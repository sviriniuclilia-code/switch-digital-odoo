from odoo import api, fields, models


class SdNote(models.Model):
    """Model simplu de test: confirmă că modulele custom se încarcă și funcționează."""

    _name = "sd.note"
    _description = "Notă Switch Digital"
    _order = "create_date desc"

    name = fields.Char(string="Titlu", required=True)
    description = fields.Text(string="Descriere")
    state = fields.Selection(
        [("draft", "Ciornă"), ("done", "Finalizat")],
        string="Stare",
        default="draft",
        required=True,
    )
    char_count = fields.Integer(
        string="Nr. caractere", compute="_compute_char_count", store=True
    )

    @api.depends("description")
    def _compute_char_count(self):
        for note in self:
            note.char_count = len(note.description or "")

    def action_mark_done(self):
        self.write({"state": "done"})
