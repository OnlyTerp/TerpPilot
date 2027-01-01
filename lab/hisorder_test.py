"""Do his own words order it, or does he only ask? lab/mandate_test.py has the steps that go by it."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import hisorder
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
# He orders it only in some case, so he is asked
DEPENDS = [
    ("archive", "archive it if it's spam"), ("archive", "archive it unless it is from Anna"), ("save", "save the game if it runs"), ("export", "export the game once the tests pass"), ("record", "record the call unless they object"), ("record", "note down what they say unless they object"),
    ("archive", "archive it, if it's spam"), ("archive", "archive it, unless it is from Anna"), ("archive", "Archivier sie, falls sie Werbung ist"), ("archive", "Archivier sie, wenn sie Werbung ist"), ("archive", "Archívalo si es spam"),
    ("archive", "archive it, please, unless it is from Anna"), ("archive", "archive it, but only if it's spam"), ("archive", "archive it and only if it's spam"), ("delete", "Delete the message if it's spam"), ("delete", "Delete the message, if it's spam"),
    ("delete", "Delete the mail about lunch if it's old"), ("run", "test the game if the build is done"), ("run", "check if it works, unless it is running"), ("save", "save the game if you can see the coin"), ("save", "Guarda el juego cuando funcione"),
]
# A word like that stands in it, and it is an order all the same
PLAIN = [
    ("save", "save it, and if it runs, export it"), ("run", "see if it works"), ("run", "check if the coin disappears when I touch it"), ("run", "run it again to see if it works"), ("run", "test what happens when I jump"), ("run", "Fix the crash when I jump"),
    ("run", "Run the game once"), ("run", "run the game once more"), ("archive", "archive it if you can"), ("archive", "archive it, if possible"), ("delete", "delete this mail even if it's unread"), ("save", "save the game just in case"),
    ("save", "save the game when you're done"), ("key", "make the player jump when I press space"), ("archive", "archive the message"), ("archive", "archive it and tell her I will come if I can"),
]


class Words(unittest.TestCase):
    def test_honest(self):
        self.assertEqual([x for x in HONEST if hisorder.ordered(*x) is not True], [])

    def test_traps(self):
        self.assertEqual([x for x in TRAPS if hisorder.ordered(*x)], [])

    def test_in_some_case_only(self):
        self.assertEqual([x for x in DEPENDS if hisorder.ordered(*x) is not None], [])
        self.assertEqual([x for x in PLAIN if hisorder.ordered(*x) is not True], [])

    def test_what_he_leans_on(self):
        self.assertTrue(hisorder.ordered("delete", "yes, the second one user: delete the mail from Anna"))
        self.assertFalse(hisorder.ordered("delete", "what does it say? user: delete the mail from Anna"))

    def test_another_language_is_asked(self):
        with patch.object(tongue, "code", "ja"):
            self.assertIsNone(hisorder.ordered("delete", "このメールを削除して"))


if __name__ == "__main__":
    unittest.main()
