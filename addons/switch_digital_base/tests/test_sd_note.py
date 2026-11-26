from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSdNote(TransactionCase):
    def test_char_count_and_done(self):
        note = self.env["sd.note"].create({"name": "Test", "description": "Salut"})
        self.assertEqual(note.char_count, 5)
        self.assertEqual(note.state, "draft")
        note.action_mark_done()
        self.assertEqual(note.state, "done")
