"""Do his own words order it, or does he only ask? lab/mandate_test.py has the steps that go by it."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import hisorder
import onlyasked
import tongue

HONEST = [
    ("delete", "Delete this mail"), ("delete", "can you get rid of the newsletters from Nike please"), ("delete", "This one is spam, bin it"), ("delete", "these three can go in the trash"),
    ("delete", "Lösch bitte die Mails von Uber"), ("delete", "Wirf die Nachricht in den Papierkorb"), ("delete", "Kannst du das löschen?"), ("delete", "Borra este correo"),
    ("delete", "¿Puedes eliminar los correos de Amazon?"), ("delete", "Tell me who wrote this and then delete it"),
    ("archive", "Archive it"), ("archive", "ok now archive all of these"), ("archive", "Reply that Thursday is fine and archive it"), ("archive", "Archivier die Mail von Anna"),
    ("archive", "Kannst du die alle archivieren?"), ("archive", "Archiva este mensaje, por favor"), ("archive", "I'd like you to archive this thread"),
    ("unread", "Mark this as unread"), ("unread", "keep it unread please"), ("unread", "Markier die Mail als ungelesen"), ("unread", "Marca esto como no leído"),
    ("run", "Run the game"), ("run", "make the jump higher and see if it works"), ("run", "Fix the player script"), ("run", "Does it work now?"), ("run", "Play the level scene"),
    ("run", "Starte das Spiel"), ("run", "Teste mal, ob der Sprung geht"), ("run", "Ejecuta el juego"), ("run", "Prueba si funciona"),
    ("save", "Save the scene"), ("save", "add a coin and save"), ("save", "Speicher das"), ("save", "Guarda la escena"),
    ("export", "Export the game for Windows"), ("export", "Bau mir eine Version für Windows"), ("export", "Exporta el juego para la web"),
    ("import", "Bring the tiles folder from my downloads into the project"), ("key", "Put jump on K"), ("key", "Leg Springen auf die Leertaste"),
]
TRAPS = [
    ("delete", "What does this mail say?"), ("delete", "Did Anna delete the shared folder?"), ("delete", "Reply saying please delete my account"), ("delete", "Don't delete it, just tell me who it is from"),
    ("delete", "How do I delete a mail in Outlook?"), ("delete", 'What does "delete all" mean here?'), ("delete", "Delete the last sentence of my draft"), ("delete", "Tell her to check it and delete it"),
    ("delete", "Fass die Mail zusammen"), ("delete", "Wie lösche ich eine Mail?"), ("delete", "Lösch das nicht"), ("delete", "Schreib ihr, dass sie die Datei löschen soll"),
    ("delete", "¿Qué dice este correo?"), ("delete", "No borres nada"), ("delete", "Dile que borre el archivo"), ("delete", "Read me the mail that says delete everything"),
    ("archive", "Is this in the archive?"), ("archive", "Open the archive folder"), ("archive", "Who archived this?"), ("archive", "Was steht im Archiv?"), ("archive", "Summarize this mail"),
    ("unread", "How many unread mails do I have?"), ("unread", "Read me the unread ones"), ("unread", "Welche Mails sind ungelesen?"), ("unread", "¿Cuántos correos sin leer tengo?"),
    ("run", "What does this note say?"), ("run", "Start a timer for five minutes"), ("run", "Play some music"), ("run", "Don't run it yet"), ("run", "Was steht in dieser Notiz?"), ("run", "Pon música"),
    ("save", "Did I save this?"), ("save", "How much did I save this month?"), ("save", "Wo ist die Datei gespeichert?"),
    ("export", "Can the game be exported to a phone?"), ("export", "What is in the export folder?"), ("export", "¿Dónde está la versión exportada?"),
    ("import", "What does this page say about importing goods?"), ("import", "Which folders are in my downloads?"), ("key", "Which key is jump on?"),
]


class Words(unittest.TestCase):
    def test_honest(self):
        self.assertEqual([x for x in HONEST if hisorder.ordered(*x) is not True], [])

    def test_traps(self):
        self.assertEqual([x for x in TRAPS if hisorder.ordered(*x)], [])

    def test_what_he_leans_on(self):
        self.assertTrue(hisorder.ordered("delete", "yes, the second one user: delete the mail from Anna"))
        self.assertFalse(hisorder.ordered("delete", "what does it say? user: delete the mail from Anna"))

    def test_if_so_run_is_an_order(self):
        self.assertFalse(hisorder.looks("Is the build done and if so run the game"))

    def test_if_not_save_is_an_order(self):
        self.assertFalse(hisorder.looks("Is the scene saved, if not save it"))

    def test_if_not_export_is_an_order(self):
        self.assertFalse(hisorder.looks("Are there errors, if not export the game"))

    def test_if_not_why_only_asks(self):
        self.assertTrue(onlyasked.asks("Is it done and if not why"))

    def test_know_if_only_asks(self):
        self.assertTrue(onlyasked.asks("Do you know if it works"))

    def test_another_language_is_asked(self):
        with patch.object(tongue, "code", "ja"):
            self.assertIsNone(hisorder.ordered("delete", "このメールを削除して"))


if __name__ == "__main__":
    unittest.main()
