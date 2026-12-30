"""No approval for an overwrite, new destination, or a draft that isn't ours."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import deskwork


class Desk(unittest.TestCase):
    def test_format(self):
        warning = 'Non-standard file format. This document may contain formatting or content that cannot be saved in the currently selected file format “Excel 2007 (*.xlsx)”.'
        buttons = ['Close', 'Use ODF Format', 'Use Excel 2007 Format']
        self.assertEqual(deskwork.keep(warning, buttons, '.xlsx'), 2)
        self.assertEqual(deskwork.keep('This workbook may lose some features in the current format.', ['Keep Current Format', 'Save As'], '.xls'), 0)
        self.assertIsNone(deskwork.keep(warning, buttons, '.docx'))
        self.assertIsNone(deskwork.keep(warning, buttons + buttons, '.xlsx'))
        for text in ['Overwrite this file?', 'Save changes?', 'This format is not safe. Enable macros?', 'Replace this file in the current format?']:
            self.assertIsNone(deskwork.keep(text, ['Keep Current Format', 'Save As'], '.docx'))
            self.assertIsNone(deskwork.keep(text, ['Yes', 'No'], '.docx'))

    def test_explicit_target(self):
        for text in ('Open VS Code here', 'Open up the current directory with Visual Studio Code', 'Load this folder in VS Code please'):
            self.assertEqual(deskwork.intent('explorer.exe', text), 'folder')
            self.assertIsNone(deskwork.intent('code.exe', text))
        for text in ('Copy the top code snippet', 'Copy code example number one', 'Put the first block of code on the clipboard'):
            self.assertEqual(deskwork.intent('browser', text), 'example')
        for text in ('Shut down my integrated terminal', 'Close the terminal in VS Code', 'End the current terminal session'):
            self.assertEqual(deskwork.intent('code.exe', text), 'terminal')
        for text in ('Save my changes', 'Please save the current workbook in place', 'Save this in its current format'):
            self.assertEqual(deskwork.intent('excel.exe', text), 'office save')
        for text in ('Save this as a copy', 'Close all files', 'Show the terminal', 'Close VS Code', 'Open another folder in VS Code',
                     'Do not copy the first code sample', 'Copy the first two code examples', 'Save and quit', 'Close this without saving'):
            for app in ('code.exe', 'explorer.exe', 'browser', 'winword.exe', 'notepad.exe'):
                self.assertIsNone(deskwork.intent(app, text), (app, text))

    def test_word_order_and_scope(self):
        for app, text, result in [
                ('browser', 'Copy onto my clipboard the first block of code from this tutorial.', 'example'),
                ('browser', 'From this documentation page, copy the very first sample.', 'example'),
                ('code.exe', 'In VS Code, terminate the terminal I have open', 'terminal'),
                ('code.exe', 'Save my edits to the file in front of me', 'save'),
                ('soffice.bin', 'Save this spreadsheet without changing the format.', 'office save'),
                ('winword.exe', 'Close the document I have open right now.', 'office close'),
                ('explorer.exe', "Start Visual Studio Code in the directory I'm looking at.", 'folder'),
                ('notepad.exe', 'Condense what you just wrote into a two-sentence version.', 2),
                ('notepad.exe', 'I only need two sentences instead of that long version.', 2),
                ('browser', 'Copy the first example then paste it', None),
                ('code.exe', 'Save changes to a different file', None),
                ('code.exe', 'Hide the terminal window', None),
                ('explorer.exe', 'Open the selected folder in VS Code', None),
                ('notepad.exe', 'Do not replace that with two sentences', None),
                ('notepad.exe', 'Read back the first two sentences', None),
                ('notepad.exe', 'Write two sentences and add them below mine', None)]:
            self.assertEqual(deskwork.intent(app, text), result, text)

    def test_restart(self):
        for s in ('Never mind. Just write two sentences.', 'Instead, shorten it to 2 sentences.', 'Make that three sentences instead'):
            self.assertIn(deskwork.restart(s), (2, 3))
        for s in ('Write two more sentences', 'Read two sentences', 'Keep this and add two sentences', 'Write two sentences on dogs and send it'):
            self.assertIsNone(deskwork.restart(s))
        self.assertEqual(deskwork.extract('The build is 1.2. It works! Next up, testing.', 2), 'The build is 1.2. It works!')
        self.assertFalse(deskwork.extract('Only a fragment', 2))


if __name__ == '__main__':
    unittest.main()
