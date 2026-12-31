"""Where a dictated text ends and his own sentence goes on. No window, model or network."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import textend

OLD = 'hint = "Find the keys"'


def ways(goal, text, old=OLD, new='hint = "{}"'):
    return [body for _, body in textend.settle(goal, old, new.format(text))]


class Ends(unittest.TestCase):
    def one(self, goal, text, right, old=OLD):
        self.assertEqual(ways(goal, text, old), [f'hint = "{right}"'], goal)

    def test_the_end_of_his_sentence_stays_out(self):
        for tail, sure in ((', would you?', 1), (', please.', 1), (', thanks a lot.', 1), (', if you can.', 1), (', cheers.', 1), (', please and thanks.', 1), (', okay?', 0), (', when you get a chance.', 0), ('. That would be perfect.', 0),
                           (', I think that sounds right for the intro.', 0), (', because it reads better.', 0), (', my boss likes it short.', 0), (", that's it.", 0), (', instead.', 0), (", don't touch the rest.", 0)):
            for text in ('Good to see you', 'Here we go'):
                goal = f'Change the hint so it says {text}{tail}'
                self.one(goal, text, text)      # the model has left it out as well
                if sure:
                    self.one(goal, text + tail.rstrip('.'), text)
                else:                           # it has not, and that is a voice for it
                    self.assertEqual(ways(goal, text + tail.rstrip('.')), [f'hint = "{text}"', f'hint = "{text}{tail.rstrip(".")}"'], goal)

    def test_a_whole_text_is_never_cut_without_a_question(self):
        for text in ('Hello, everyone who plays this', 'Danger, do not touch', "Watch out, don't touch the wire", 'Shop closed, everyone is on holiday', 'Sorry, I think we are lost', 'Careful, that looks hot', 'Yes, I would like news',
                     'Eat, sleep, code, and done', 'Well done, that was great', 'Run, because the bridge falls', "Go away, I'm busy", 'Try again, if you want', 'Pick a name and save it', 'Loading, please wait', 'Hurry up, my friend is here'):
            for goal in (f'Make the hint say {text}', f'Change the hint to {text}.'):
                self.assertIn(f'hint = "{text}"', ways(textend.saves(goal)[0] if textend.saves(goal)[1] is True else goal, text), goal)

    def test_of_two_quotes_the_one_that_comes_in(self):
        for a, b in (('Save', 'Save changes'), ('Save changes', 'Save'), ('Look', 'Look around'), ('Log in now', 'Log in'), ('Hello', 'Hello, world'), ('Yes, delete', 'Yes')):
            for goal in ('Change "{}" to "{}"', 'Replace “{}” with “{}”', "Change '{}' to '{}', please", 'It says "{}", make it "{}" please'):
                self.one(goal.format(a, b), b, b, f'hint = "{a}"')
        for a, b in (('Save', 'Save!'), ('Save!', 'Save'), ('Save', 'save'), ('OK', 'Ok'), ('Name', 'Name:'), ('Name:', 'Name'), ('Wait...', 'Wait'), ('10 %', '10%'), ('^x', '^x$'), ('a-b', 'a_b'), ('v1.2', 'v1.2.3')):
            for goal in ('Change "{}" to "{}"', 'Replace “{}” with “{}”', 'It says "{}", make it "{}" please'):
                self.one(goal.format(a, b), b, b, f'hint = "{a}"')
        for goal, text in (('Make it say Look around, the same as "Look" in the other file', 'Look around'), ('Make it say Exit now, like the button "Exit"', 'Exit now'), ('Under the heading "Saved games" the text should be Saved', 'Saved'),
                           ('In "Settings" the title should be Settings for sound', 'Settings for sound'), ('Make the title below "Help" say Help!', 'Help!'), ("Don't touch 'Save', but make the hint say Save it here", 'Save it here'),
                           ('The button next to "Save" should say "Save all"', 'Save all'), ('In the menu "Game" call the first entry "Game settings"', 'Game settings'), ("Set the text under 'Sound' to 'Sound volume'", 'Sound volume')):
            self.one(goal, text, text)

    def test_what_he_quotes_goes_in_exactly(self):
        for goal in ('Set the hint to "{}", please.', 'The hint should say “{}” if you can', "Make the hint say '{}' thanks", 'Make it say quote {} unquote, would you?'):
            for text in ('Look around, would you?', 'Come in, please', 'Relax, it works', 'Really?', 'Wait...', 'Yes, please.'):
                for given in (text, text.split(',')[0].rstrip('.?'), text + ', please'):
                    self.one(goal.format(text), given, text)
        self.assertEqual(len(ways('Make it say "Come in," please', 'Come in')), 2)          # whose comma is that?

    def test_he_is_asked_where_both_make_sense(self):
        for goal, text, names in (('Make the hint say Come in please', 'Come in', ['Come in', 'Come in please']), ('Make the hint say Come in please', 'Come in please', ['Come in', 'Come in please']),
                                  ('Make the hint Yes, please.', 'Yes', ['Yes', 'Yes, please']), ('Change the hint to Stay with us, it works.', 'Stay with us, it works.', ['Stay with us', 'Stay with us, it works']),
                                  ('Could the hint say Where are the keys?', 'Where are the keys?', ['Where are the keys', 'Where are the keys?']),
                                  ('The hint should say Hello, traveler.', 'Hello', ['Hello', 'Hello, traveler'])):
            with self.subTest(goal=goal):
                got = textend.settle(goal, OLD, f'hint = "{text}"')
                self.assertEqual([name for name, _ in got], names)
                self.assertIn(names[0], textend.question(names))

    def test_texts_that_only_look_like_it(self):
        for text in ('No thanks', 'Thank you', 'Save and close', 'Please wait', 'Can you hear me?', 'Look around!', 'Mind the gap', 'Thanks, everyone', 'If you can dream it', 'Hello, traveler', 'Hold on...', 'teal', 'Sorry, we are closed', 'Relax, it works', 'Come in, we are open'):
            self.one(f'The hint should say {text}' + ('' if text[-1] in '?!.' else '.'), text, text)

    def test_marks(self):
        self.one('So um, the hint, could it just say Look around? Perfect.', 'Look around?', 'Look around')
        self.one('The hint should say Are you sure?', 'Are you sure?', 'Are you sure?')
        self.one('Could the hint say Really? Thanks.', 'Really?', 'Really?', 'hint = "Sure?"')
        self.one('So the hint says New Town Shop now.', 'New Town Shop', 'New Town Shop')
        self.one('The hint should say Buy it now.', 'Buy it now', 'Buy it now')
        for text in ('See you tomorrow?', 'See you tomorrow'):
            self.one('The hint should say See you tomorrow? Thanks a lot', text, 'See you tomorrow?')
            self.one('Could the hint say See you tomorrow? Thanks a lot', text, 'See you tomorrow')
        self.one('The hint should be Look around.', 'Look around.', 'Look around.', 'hint = "Look."')
        goal = 'Reword only the comment above c = TextCalendar() to say Legacy module interface.'
        for old, right in (('# Support for old module', '# Legacy module interface'), ('# Support.', '# Legacy module interface.')):
            self.assertEqual(ways(goal, 'Legacy module interface.', old, '# {}'), [right])

    def test_a_code_edit_that_he_did_not_dictate_is_left_alone(self):
        new = 'if not name:\n    raise ValueError("A name is needed, please.")'
        self.assertEqual([body for _, body in textend.settle('Raise an error when the name is empty, please', 'pass', new)], [new])

    def test_and_save_it(self):
        for goal, rest in (('Set the speed to 4 and save it.', 'Set the speed to 4.'), ('Change the title to Night Shift, then save the file please', 'Change the title to Night Shift.'), ('Set the speed to 4, and save', 'Set the speed to 4.')):
            self.assertEqual(textend.saves(goal), (rest, True))
        for goal in ('Make the button say Check and save', 'Set the hint to "Look and save it"', 'Save the file name in a variable'):
            self.assertEqual(textend.saves(goal), (goal, False))
        for goal in ('The step should be Download the picture and save it', 'Change the hint to Mind the step and save it please'):
            rest, store = textend.saves(goal)
            self.assertEqual(store, textend.PERHAPS)
            short = rest.rstrip('.').split(' be ')[-1].split(' to ')[-1]
            self.assertEqual([name for name, _ in textend.settle(goal, OLD, f'hint = "{short}"')], [short, short + ' and save it' + ' please' * goal.endswith('please')])
        self.assertEqual(len(ways('Make the button say Look and save', 'Look and save')), 2)

    def test_his_answer(self):
        names, again = ['Come in', 'Come in please'], textend.AGAIN
        for said, which in (('Come in', 0), ('Just come in.', 0), ('Come in please', 1), ('It should say come in, please', 1), ('the first one', 0), ('the second', 1), ('without', 0), ('with the please', 1),
                            ('What time is it?', None), ('never mind', None), ('Come in but with please', 1), ('The text come in please', 1), ('Not come in please, just come in', 0), ('Not the first one', 1), ('not the second', 0),
                            ('the first one, not the second', 0), ('the first one please', 0), ('the long one', 1), ('without please', 0), ('no please', 0), ('no, without', 0), ('no, with', 1), ('Come in without the please at the end', 0),
                            ('Come in with the please at the end', 1), ('leave the please out', 0), ('leave please in', 1), ('Come in and nothing more', 0), ('I was only being polite, come in', 0), ('please', 1), ('the whole thing', 1),
                            ('Come in please, no wait, just come in', again), ('Come in here and change the color of the button to teal', None), ('Set the speed to 4 with a red border', None), ('Which one is on line 4?', None),
                            ('do not leave the please out', again), ('nothing with please', 0), ('please say come in', 0), ('please, come in', again), ("don't leave please out", again), ('leave it out', 0)):
            self.assertEqual(textend.choice(said, names), which, said)
        for said, which in (('closed', again), ('with the question mark', 1), ('without the question mark', 0), ('with', 1), ('no question mark', 0), ('closed with a question mark', 1), ('Closed without a question mark', 0), ('What time is it?', None)):
            self.assertEqual(textend.choice(said, ['Closed', 'Closed?']), which, said)
        for said, which in (('line 9', 1), ('not line 9', 0), ('9', 1), ('the first one', 0), ('not 4, 9', 1), ('4 and 9', again), ('not in line 4', 1), ('What time is it?', None), ('the second', 1)):
            self.assertEqual(textend.line(said, [4, 9]), which, said)
        self.assertEqual(textend.line('not line 9', [4, 7, 9]), again)


if __name__ == '__main__':
    unittest.main()
