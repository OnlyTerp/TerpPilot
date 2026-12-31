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
        self.assertEqual(deskwork.keep(warning.replace('Excel 2007 (*.xlsx)', 'Text CSV (*.csv)'), ['Use Text CSV Format!', 'Use ODF Format!'], '.csv'), 0)
        self.assertIsNone(deskwork.keep(warning, buttons + buttons, '.xlsx'))
        for text in ['Overwrite this file?', 'Save changes?', 'This format is not safe. Enable macros?', 'Replace this file in the current format?']:
            self.assertIsNone(deskwork.keep(text, ['Keep Current Format', 'Save As'], '.docx'))
            self.assertIsNone(deskwork.keep(text, ['Yes', 'No'], '.docx'))

    def test_explicit_target(self):
        for text in ('Open VS Code here', 'Open up the current directory with Visual Studio Code', 'Load this folder in VS Code please',
                     'Open this folder in Cursor', 'Open VS Code Insiders here', 'Open the project in Windsurf',
                     'Launch Antigravity IDE here', 'Open this folder in VSCodium'):
            self.assertEqual(deskwork.intent('explorer.exe', text), 'folder')
            self.assertIsNone(deskwork.intent('code.exe', text))
        self.assertIsNone(deskwork.intent('explorer.exe', 'Open the folder in Cursor VS Code'))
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
                ('notepad.exe', 'Trim what you just wrote to two sentences.', 2),
                ('notepad.exe', 'I only need two sentences instead of that long version.', 2),
                ('browser', 'Copy the first example then paste it', None),
                ('code.exe', 'Save changes to a different file', None),
                ('code.exe', 'Hide the terminal window', None),
                ('explorer.exe', 'Open the selected folder in VS Code', None),
                ('notepad.exe', 'Do not replace that with two sentences', None),
                ('notepad.exe', 'Read back the first two sentences', None),
                ('notepad.exe', 'Write two sentences and add them below mine', None)]:
            self.assertEqual(deskwork.intent(app, text), result, text)

    def test_in_place_not_another_file(self):
        for question, action in [
            ("Hit save on the Excel file I'm editing.", 'office save'),
            ('Keep the current format and save my work.', 'office save'),
            ("Save the spreadsheet where it is without converting it.", 'office save'),
            ("Close out the saved spreadsheet I'm viewing.", 'office close'),
            ('Exit this workbook, not the whole program.', 'office close'),
            ('Close the current file, it is already saved.', 'office close'),
            ('Could you close the document I just saved?', 'office close'),
            ('Would you mind closing the document on my screen?', 'office close'),
            ('Quick favor, save the work I just finished in the active document.', 'office save'),
            ('Save the workbook in focus, keeping its present format.', 'office save'),
            ('Press Ctrl+S on the file I am editing.', 'office save'),
            ('Save the current document in the same format it is already in.', 'office save'),
            ("I'd like this document to be saved in place.", 'office save'),
            ('I would like my current workbook saved.', 'office save'),
            ("Please save my changes. I don't want to change the format.", 'office save'),
        ]:
            with self.subTest(question=question):
                self.assertEqual(deskwork.intent('soffice.bin', question), action)
        for text in ('save as original', 'save this as a new version', 'is the file saved?', 'how do I save here?',
                     'close all but the current window', 'did I close the window?', 'save and close the file',
                     'save this to disk and send it', 'save the file without asking', 'the document says close this',
                     'Close the planned budget spreadsheet', 'Save the file so I can use it and email my boss',
                     'Keep the original format or close it', 'Close the current file or the program',
                     'Ctrl+Shift+S', 'Ctrl+S and close it', 'Save this after pressing Ctrl+S',
                     'What to save?', 'What file to save?', 'What is save?', 'What do I save here?'):
            self.assertIsNone(deskwork.intent('soffice.bin', text), text)

    def test_clipboard_or_draft_not_their_contents(self):
        self.assertEqual(deskwork.intent('browser', 'I need the first sample copied off this webpage.'), 'example')
        self.assertEqual(deskwork.intent('browser', 'Grab the top snippet and copy it to my clipboard.'), 'example')
        for text in ('Put a copy of the very first example in the documentation on my clipboard.',
                     'Copy the first code sample you can see in this browser window.',
                     'Quickly copy the initial snippet from this article, would you?'):
            self.assertEqual(deskwork.intent('browser', text), 'example', text)
        self.assertEqual(deskwork.restart('Scratch that whole thing. Give me a couple of sentences instead.'), 2)
        self.assertEqual(deskwork.restart('Too wordy. Can you pare this Notepad draft down to three sentences?'), 3)
        for text in ('Copy the first line of the code', 'Copy the first example from the clipboard',
                     'Show me how to copy the first snippet', 'Type “copy the first example”', 'Copy the first example twice'):
            self.assertIsNone(deskwork.intent('browser', text), text)
        for text in ('Delete that file and write two sentences', 'Rewrite the last two sentences',
                     'Make it two or three sentences', 'Replace this with two sentences about golf',
                     'Write two sentences and post them', 'Never write two sentences'):
            self.assertIsNone(deskwork.restart(text), text)

    def test_qualifiers_change_the_request(self):
        for text in ('Save all', 'Save any changes to the original document and exit', 'Save as a text file',
                     'Open the save file', 'Save it in another location', 'Save a copy', 'Save to my other workbook',
                     'Save the workbook and then close it', 'Close the document after saving', 'Close this worksheet',
                     'Is it time to save the document?'):
            self.assertIsNone(deskwork.intent('excel.exe', text), text)
        self.assertIsNone(deskwork.intent('code.exe', 'Commit my changes'))
        self.assertEqual(deskwork.intent('code.exe', 'Set speed = -0.25'), ('speed', '-0.25'))
        for text in ('Append two sentences', 'Give me two sentences about Paris', 'Tell me the two sentences',
                     'Write one or two sentences', 'Make it one to two sentences', 'Is this just two sentences?',
                     'This note is only two sentences.', 'Shorten the first two sentences', 'Make the last two sentences short',
                     'Write two sentences, then delete the previous file', 'Copy that text into two sentences'):
            self.assertIsNone(deskwork.restart(text), text)

    def test_revision_and_in_place_references(self):
        for text in ("Change the note so it's just three sentences.", 'Ditch the lengthy version. Three sentences will do.',
                     'Swap out that Notepad entry for a short three-sentence summary of the same thing.',
                     'Please cut back what you just typed to three sentences.'):
            self.assertEqual(deskwork.restart(text), 3, text)
        for text in ("Save what's in the foreground.", 'Please keep my edits in the current document.',
                     'Make sure my work is saved.', 'Save this document, same name and format.',
                     'Save my changes in the format the file is already in.',
                     'Save the file without changing its name or format.'):
            self.assertEqual(deskwork.intent('winword.exe', text), 'office save', text)

    def test_editor_file_not_an_agent_or_a_browser(self):
        for app, name in [('cursor.exe', 'Cursor'), ('windsurf.exe', 'Windsurf'), ('code - insiders.exe', 'VS Code Insiders'),
                          ('vscodium.exe', 'VSCodium'), ('antigravity ide.exe', 'Antigravity IDE'),
                          ('notepad++.exe', 'Notepad++'), ('pycharm64.exe', 'PyCharm'), ('idea64.exe', 'IntelliJ'),
                          ('rider64.exe', 'Rider'), ('devenv.exe', 'Visual Studio'), ('zed.exe', 'Zed')]:
            with self.subTest(app=app):
                self.assertEqual(deskwork.intent(app, f'In {name}, change speed to 17'), ('speed', '17'))
                self.assertEqual(deskwork.intent(app, 'Rename this function to subtotal'), 'edit')
                self.assertEqual(deskwork.intent(app, 'Discard unsaved changes in this file'), 'discard')
                self.assertIsNone(deskwork.intent(app, 'In VS Code, change speed to 17'))
                self.assertIsNone(deskwork.intent(app, 'Ask Cursor to change the function'))
                self.assertIsNone(deskwork.intent(app, 'Set a timer for 17'))
        for app in ('chrome.exe', 'codex.exe', 'agent.exe', 'antigravity.exe', 'devin.exe', 'mycursor.exe', 'notepad.exe', 'code.exe.bak'):
            self.assertIsNone(deskwork.intent(app, 'Change speed to 17'), app)
        self.assertIsNone(deskwork.intent('code.exe', 'Change the function in Cursor'))
        self.assertIsNone(deskwork.intent('cursor.exe', 'Close the terminal in VS Code'))
        self.assertIsNone(deskwork.intent('notepad++.exe', 'Close the terminal'))

    def test_editor_scope_survives_polite_words(self):
        for app, goal, action in (
                ('cursor.exe', 'Hey Cursor, could you bump retries up to 8? Just the number.', ('retries', '8')),
                ('cursor.exe', 'Hey, can you bump retries up to 8 in Cursor? Just that number, nothing else.', ('retries', '8')),
                ('devenv.exe', 'Change limit to 4 and retries to 2 in Visual Studio.', (('limit', '4'), ('retries', '2'))),
                ('notepad++.exe', 'Which line is delay assigned on?', ('delay', None)),
                ('devenv.exe', 'Visual Studio, set retries to 3 here, only the value.', ('retries', '3')),
                ('antigravity ide.exe', 'Swap blue for orange in the label line in Antigravity, please.', 'edit'),
                ('notepad++.exe', 'Find and highlight return foo(x) + scale in the open file for me.', (None, 'return foo(x) + scale')),
                ('cursor.exe', 'Select the exact text state = "open" in this file.', (None, 'state = "open"')),
                ('devenv.exe', 'Find retries = 3 in this file and select it.', (None, 'retries = 3')),
                ('devenv.exe', 'Change the last line to "Still waiting?"', 'edit'),
                ('cursor.exe', 'Discard my unsaved edits in this file and return to the saved version.', 'discard'),
                ('cursor.exe', 'Set retry_count to 2 and delay to 4 here', (('retry_count', '2'), ('delay', '4')))):
            with self.subTest(goal=goal):
                self.assertEqual(deskwork.intent(app, goal), action)
                self.assertIsNone(deskwork.intent('notepad.exe', goal))
        for goal in ('In Cursor, change retries to 6', 'Visual Studio, set a timer for 3',
                     'Please discard my unsaved edits in the project and return to the saved version',
                     'Discard the changes in this file and save it', 'Set retry_count to 2 and publish to 4',
                     'Set delay to 5 here and run it', 'Change the title to "Later" then send it',
                     'Change the date to Friday', 'Replace milk with eggs in my grocery list'):
            self.assertIsNone(deskwork.intent('devenv.exe', goal), goal)

    def test_editor_names_are_not_operands(self):
        self.assertEqual(deskwork.intent('cursor.exe', 'Mark "pending in Cursor"'), (None, 'pending in Cursor'))
        self.assertEqual(deskwork.intent('code.exe', 'Select "available in Cursor"'), (None, 'available in Cursor'))
        self.assertEqual(deskwork.intent('code.exe', 'Replace "print(cost)" with "print(limit)"'), 'edit')
        for text in ('Change the label of my timer to pizza', 'Add a comment to the issue',
                     'Replace "print(cost)" with "print(limit)" and commit', 'Change speed in order.py to 8'):
            self.assertIsNone(deskwork.intent('rider64.exe', text), text)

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
        self.assertIsNone(codepatch.proposal(text, '{"lines":[2,830]}'))
        self.assertIsNone(codepatch.proposal(text, '{"lines":[2,3]}'))
        self.assertEqual(codepatch.proposal(text, '{"lines":[1,4]}'), 'Do you mean line 1 or line 4?')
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


if __name__ == '__main__':
    unittest.main()
