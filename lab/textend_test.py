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
        for tail in (', would you?', ', please.', ', thanks a lot.', ', if you can.', ', okay?', ', cheers.', ', when you get a chance.', '. That would be perfect.', ', I think that sounds right for the intro.',
                     ', because it reads better.', ', my boss likes it short.', ', please and thanks.', ", that's it.", ', instead.', ", don't touch the rest."):
            for text in ('Good to see you', 'Here we go'):
                goal = f'Change the hint so it says {text}{tail}'
                self.one(goal, text + tail.rstrip('.'), text)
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
        self.assertEqual(len(ways('Make the button say Look and save', 'Look and save')), 2)

    def test_his_answer(self):
        names = ['Come in', 'Come in please']
        for said, which in (('Come in', 0), ('Just come in.', 0), ('Come in please', 1), ('It should say come in, please', 1), ('the first one', 0), ('the second', 1), ('without', 0), ('with the please', 1),
                            ('What time is it?', None), ('never mind', None)):
            self.assertEqual(textend.choice(said, names), which, said)


if __name__ == '__main__':
    unittest.main()
