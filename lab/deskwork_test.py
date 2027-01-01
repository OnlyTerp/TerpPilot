"""No approval for an overwrite, new destination, or a draft that isn't ours."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codepatch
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

    def test_one_buffer(self):
        for text in ('Rename this function to subtotal', 'Could you add a parameter called scale?',
                     'In this file, change the text from Ready to Waiting',
                     'Add a check here for an empty list', 'Replace "Ready" with "Waiting"', 'Change "yes" to "no"',
                     'Make this method return zero for an empty cart'):
            self.assertEqual(deskwork.intent('code.exe', text), 'edit', text)
            self.assertIsNone(deskwork.intent('browser', text))
        for text in ('Rename the file to subtotal.py', 'Rename this function across the project',
                     'Add a parameter and update all callers', 'Have Codex change this text',
                     'Change the text in the other file', 'Add a check to every module',
                     'Rename this function then run the tests', "Don't add a parameter",
                     'How do I change this text?', 'Change the font size here',
                     'Add a reminder to rename this function', 'Change this text and send it',
                     'Rename this function and update the tests', 'Rename the function in lib.py and entry.py',
                     'Add a message to Discord', 'Change the text color here', 'Set a timer here'):
            self.assertIsNone(deskwork.intent('code.exe', text), text)

    def test_discard_is_this_file_only(self):
        for text in ('Throw away my changes in this file', 'Please discard the changes to this file.',
                     'Revert my unsaved changes in the open file'):
            self.assertEqual(deskwork.intent('code.exe', text), 'discard', text)
            self.assertIsNone(deskwork.intent('browser', text))
        for text in ('Never discard my changes in this file', 'Discard all changes in the project',
                     'Throw away my changes in this file and push', 'Discard changes to server.py',
                     'How do I revert changes in this file?', 'Undo the rename'):
            self.assertIsNone(deskwork.intent('code.exe', text), text)

    def test_patch_needs_an_exact_unique_anchor(self):
        text = 'def cost(n):\n    return n * 7\n\nprint(cost(1))\n'
        def proposal(old, new):
            return codepatch.proposal(text, json.dumps(dict(old=old, new=new, say='Renamed cost.')))
        self.assertIsNone(proposal('def cost(x):', 'def subtotal(x):'))
        self.assertIsNone(proposal('def cost', 'def cost'))
        self.assertIsNone(proposal('', 'def subtotal'))
        self.assertIsNone(proposal('def cost', 'def subtotal\0'))
        self.assertIsNone(codepatch.proposal(text, '{"old":"def cost","new":"def subtotal"'))
        self.assertIsNone(codepatch.proposal(text, '{"lines":["def cost(n):","def nowhere():"]}'))
        self.assertEqual(codepatch.proposal(text, '{"lines":["def cost(n):","print(cost(1))"]}'), 'Do you mean line 1 or line 4?')
        old, new, _ = proposal('return n * 7', 'return n * 8')
        self.assertEqual((old, new), ('7', '8'))
        self.assertEqual(codepatch.proposal(text, json.dumps(dict(old='def cost', new='def total',
                         say='Renamed cost. It is now saved.')))[2], 'Renamed cost.')
        self.assertTrue(proposal('cost', 'subtotal').endswith('?'))
        old, new, _ = proposal('def cost', 'def subtotal')
        self.assertEqual(text.replace(old, new, 1), 'def subtotal(n):\n    return n * 7\n\nprint(cost(1))\n')
        # A model can give the whole buffer back for an insertion. The
        # unrelated call must not be selected, even for an identical paste.
        target = text.replace('cost(n)', 'cost(n, scale=1)')
        old, new, _ = proposal(text, target)
        self.assertNotIn('print', old)
        self.assertEqual(text.replace(old, new, 1), target)

    def test_restart(self):
        for s in ('Never mind. Just write two sentences.', 'Instead, shorten it to 2 sentences.', 'Make that three sentences instead'):
            self.assertIn(deskwork.restart(s), (2, 3))
        for s in ('Write two more sentences', 'Read two sentences', 'Keep this and add two sentences', 'Write two sentences on dogs and send it'):
            self.assertIsNone(deskwork.restart(s))
        self.assertEqual(deskwork.extract('The build is 1.2. It works! Next up, testing.', 2), 'The build is 1.2. It works!')
        self.assertFalse(deskwork.extract('Only a fragment', 2))

    def test_sentence_ends(self):
        def first(sentence, rest=' Bring snacks. Be early.'):
            self.assertEqual(deskwork.extract(sentence + rest, 1), sentence)
        first('Meet me in St. Louis next week.')
        first('The flight leaves at 9 a.m. from Gate 4.', ' It lands at noon.')
        first('J. K. Rowling wrote it.')
        first('The U.S. economy grew.')
        first('See Fig. 3 now.')
        first('Acme Inc. hired Bo.')
        first('Wait... what is this?')
        self.assertEqual(deskwork.extract('Is it ready? No. Ask Sam.', 2), 'Is it ready? No.')
        first('Take bus No. 7 home.')
        # An apostrophe does not make an initial, and a short form can be
        # the last word of a whole draft.
        for s in ("The car is Bob's.", "I can't.", 'The car is Bob’s.'):
            first(s)
        for s in ('We leave at 9 a.m.', 'She works for Acme Inc.'):
            first(s, '')


if __name__ == '__main__':
    unittest.main()
