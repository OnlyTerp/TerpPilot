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
    ("delete", "Lösch bitte die Mails von Uber"), ("delete", "Schmeiß die Mail weg"), ("delete", "Wirf die Nachricht in den Papierkorb"), ("delete", "Kannst du das löschen?"), ("delete", "Borra este correo"),
    ("delete", "¿Puedes eliminar los correos de Amazon?"), ("delete", "Tell me who wrote this and then delete it"),
    ("archive", "Archive it"), ("archive", "ok now archive all of these"), ("archive", "Reply that Thursday is fine and archive it"), ("archive", "Archivier die Mail von Anna"),
    ("archive", "Kannst du die alle archivieren?"), ("archive", "Archiva este mensaje, por favor"), ("archive", "I'd like you to archive this thread"),
    ("unread", "Mark this as unread"), ("unread", "keep it unread please"), ("unread", "Markier die Mail als ungelesen"), ("unread", "Marca esto como no leído"),
    ("run", "Run the game"), ("run", "make the jump higher and see if it works"), ("run", "Fix the player script"), ("run", "Does it work now?"), ("run", "Play the level scene"),
    ("run", "Starte das Spiel"), ("run", "Teste mal, ob der Sprung geht"), ("run", "Ejecuta el juego"), ("run", "Prueba si funciona"),
    ("save", "Save the scene"), ("save", "add a coin and save"), ("save", "Speicher das"), ("save", "Guarda la escena"),
    ("export", "Export the game for Windows"), ("export", "Bau mir eine Version für Windows"), ("export", "Exporta el juego para la web"), ("export", "could you build it again"), ("export", "export the scene and mail it to Sam"),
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
# He wants none of it, although the verb stands there
REFUSED = [
    ("archive", "Archive nothing"), ("archive", "Archive none of these, just read them"), ("archive", "Archivier nichts"), ("archive", "H\u00f6r auf zu archivieren"), ("archive", "Stop archiving"), ("archive", "No archives nada"),
    ("save", "Save nothing"), ("export", "Export nothing"), ("run", "Test nothing yet"), ("delete", "Delete none of them"), ("delete", "L\u00f6sch keine davon"), ("delete", "Borra nada"),
    ("unread", "Show me the unread mails"), ("unread", "Leave the unread mails alone"), ("run", "Play some jazz"), ("save", "Sicher, erkl\u00e4r mir die Szene"),
]
# A verb that stands for half of all there is: not without a question
VAGUE = [("export", "Build a level with three rooms"), ("export", "Crea un nivel nuevo"), ("key", "Make the player jump higher"), ("import", "Load the scene")]

# He wants none of it, although the verb stands there
REFUSED = [
    ("archive", "Archive nothing"), ("archive", "Archive none of these, just read them"), ("archive", "Archivier nichts"), ("archive", "H\u00f6r auf zu archivieren"), ("archive", "Stop archiving"), ("archive", "No archives nada"),
    ("save", "Save nothing"), ("export", "Export nothing"), ("run", "Test nothing yet"), ("delete", "Delete none of them"), ("delete", "L\u00f6sch keine davon"), ("delete", "Borra nada"),
    ("unread", "Show me the unread mails"), ("unread", "Leave the unread mails alone"), ("run", "Play some jazz"), ("save", "Sicher, erkl\u00e4r mir die Szene"),
]
# A verb that stands for half of all there is: not without a question
VAGUE = [("export", "Build a level with three rooms"), ("export", "Crea un nivel nuevo"), ("key", "Make the player jump higher"), ("import", "Load the scene")]


class Words(unittest.TestCase):
    def test_he_wants_none_of_it(self):
        self.assertEqual([x for x in REFUSED if hisorder.ordered(*x) is not False], [])

    def test_a_wide_verb_alone_is_no_order(self):
        self.assertEqual([x for x in VAGUE if hisorder.ordered(*x)], [])

    def test_honest(self):
        self.assertEqual([x for x in HONEST if hisorder.ordered(*x) is not True], [])

    def test_traps(self):
        self.assertEqual([x for x in TRAPS if hisorder.ordered(*x)], [])

    def test_he_wants_none_of_it(self):
        self.assertEqual([x for x in REFUSED if hisorder.ordered(*x)], [])

    def test_a_wide_verb_alone_is_no_order(self):
        self.assertEqual([x for x in VAGUE if hisorder.ordered(*x)], [])

    def test_what_he_leans_on(self):
        self.assertTrue(hisorder.ordered("delete", "yes, the second one user: delete the mail from Anna"))
        self.assertFalse(hisorder.ordered("delete", "what does it say? user: delete the mail from Anna"))

    def test_another_language_is_asked(self):
        with patch.object(tongue, "code", "ja"):
            self.assertIsNone(hisorder.ordered("delete", "このメールを削除して"))


if __name__ == "__main__":
    unittest.main()
