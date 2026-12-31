"""From a wish to an app: what is taken for a wish, one card before anything is written, and no "ready" that was not seen. No window, no browser, no model: both are stand-ins here."""
from here import LAB, ROOT
import sys
sys.path[:0] = [ROOT, LAB]
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

import apptour
import newapp
import wholeproof
from PIL import Image

PLAN = json.dumps(dict(name='Reading Log', kind='page', idea='a list', layout='one column', type='plain', paper='#ffffff', ink='#999999', accent='#7c3aed', must=['add a book'], sample='three books', ask=''))
PAGE = '''<file name="index.html"><!doctype html><html lang="en"><title>Reading Log</title><link rel="stylesheet" href="style.css"><h1>Books</h1><button>Add</button><script src="app.js"></script></html></file>
<file name="style.css">h1 { color: #111111; text-transform: uppercase; }</file><file name="app.js">let books = []</file>
<check name="add a book">click "Add"
see "Dune"</check><done>You can write down books.</done><left>the three books are examples</left>'''
LOOKS = dict(controls=['Add'], button=dict(height=44, width=90, text=16, colour='rgb(20, 90, 60)'), buttons=dict(Add=[90, 44, 16]), lines=dict(Books=32), head='rgb(17, 17, 17)', paper='rgb(255, 255, 255)', ink='rgb(20, 20, 20)', text=16, title='Books')


def seen(broken=(), checks=None, looks=(), **traits):
    png = io.BytesIO()
    Image.new('RGB', (4, 4), 'white').save(png, 'PNG')
    return apptour.Tour(broken=list(broken), looks=list(looks), checks=checks if checks is not None else {'add a book': ''}, traits={**LOOKS, **traits},
                        pictures=dict.fromkeys(('desktop', 'tablet', 'phone'), png.getvalue()), words='Books Add')


def part(words, name, line, test=''):
    return (f'<part><says>{words}</says><kind>change</kind><file>{name}</file><line>{line}</line>'
            + (f'<test>{newapp.CHECKS}</test><test_line>{test}</test_line>' if test else '') + '</part>')


BOOKS = part('make me a reading log app', 'index.html', PAGE.split('<file name="index.html">')[1].split('</file>')[0])


class Brain:
    def __init__(self, said, proof):
        self.said, self.asked, self.proof = list(said), [], proof

    def ask(self, text, prepare=None, before=None, **_):
        text, _ = prepare(Fake(sees=False)) if prepare else (text, None)
        self.asked.append(text)
        if text.startswith(wholeproof.PROVE):
            return dict(final=self.proof)
        return dict(final=self.said.pop(0))


class Apps(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.cards, self.yes, self.deeds, self.opened = [], True, [], []
        self.enterContext(patch.object(Path, 'home', return_value=self.home))
        self.enterContext(patch.object(newapp.projectrun, 'Preview', Preview))
        self.enterContext(patch.object(newapp.playtest, 'listens', return_value=None))
        self.host = Fake(addons={}, forget=lambda *a, **k: None, log=lambda *a, **k: None, desktop=Fake(go=self.go), approve=self.approve, brain=lambda *a, **k: self.brain)
        self.actor = Fake(host=self.host, check=lambda: None, halted=False, gone=lambda: False, guest=None, steps=[], window=None, talk=(), past=Fake(add=lambda kind, said, back=None: self.deeds.append((said, back))))

    def go(self, url, current=None):
        self.opened.append(url)
        return Fake(url=url, at=dict(window_id=5), app='chrome.exe')

    def approve(self, what, item='', who='', many=(), **_):
        self.cards.append((what, '\n'.join(many)))
        return self.yes

    def say(self, words, brain, tours, proof=BOOKS):
        self.brain = Brain(brain, proof)
        tours = list(tours)
        with patch.object(newapp.apptour, 'tour', side_effect=lambda *a, **k: tours.pop(0) if len(tours) > 1 else tours[0]):
            return newapp.handle(self.actor, words, 0, None, lambda: None)

    def made(self):
        got = self.say('make me a reading log app', [PLAN, PAGE], [seen()])
        self.assertEqual(got['status'], 'done', got)
        self.actor.window = Fake(url=self.opened[-1], app='chrome.exe')
        return newapp.memory(self.host).last

    def test_one_card_before_anything_is_there(self):
        self.yes = False
        got = self.say('make me a reading log app', [PLAN], [seen()])
        self.assertEqual(got['status'], 'declined')
        self.assertEqual(len(self.cards), 1)
        self.assertFalse((self.home / 'Projects').exists())

    def test_a_table_is_never_sent_to_the_planner_or_guessed_from_an_export(self):
        import workers
        folder = self.home / 'Downloads'
        folder.mkdir()
        source = folder / 'reading.csv'
        source.write_text('Book,Author\nPrivate Title,Private Author\n')
        self.yes = False
        with patch.object(workers, 'place', side_effect=lambda name: self.home / name):
            for extra in ('with CSV export', 'from missing.csv', 'that exports to reading.csv', 'from my reading.csv'):
                with self.subTest(extra=extra):
                    got = self.say('make me a reading log app ' + extra, [PLAN], [seen()])
                    self.assertEqual(got['status'], 'declined')
                    self.assertNotIn('Private Title', '\n'.join(self.brain.asked))
                    self.assertEqual(str(source) in self.cards[-1][1], extra == 'from my reading.csv')
            self.yes = True
            self.say('make me a reading log app that reads reading.csv in Downloads', [PLAN, PAGE], [seen()])
            self.assertNotIn('Private Title', self.brain.asked[0])
            self.assertIn('Private Title', self.brain.asked[1])
            self.assertIn('Private Title', (newapp.memory(self.host).last.folder / 'data.js').read_text())

    def test_one_proved_feature_is_not_the_whole_wish(self):
        got = self.say('make me a reading log app with a timer', [PLAN, PAGE], [seen()])
        self.assertEqual(got['status'], 'unproven')

    def test_it_is_written_tried_and_opened(self):
        app = self.made()
        self.assertEqual(len(self.cards), 1)
        self.assertIn(str(app.folder), self.cards[0][1])
        css = (app.folder / 'style.css').read_text()
        self.assertNotIn('uppercase', css)
        self.assertEqual(self.opened, [app.url])
        self.assertGreater(newapp.contrast(newapp.rgb(app.about['colours']['ink']), (1, 1, 1)), 7)
        self.assertNotIn('7c3aed', app.about['colours']['accent'])
        same = newapp.port_for(app.folder)
        self.assertEqual(same, app.about['port'])           # what he put in lies in the browser under this address

    def test_an_agent_that_only_read_at_first_is_not_quoted_with_that(self):
        turns = []

        def alone(work):
            turns.append(work)
            work.answer = 'Nothing has changed yet, I have only read the files.'
            if len(turns) > 1:
                folder = Path(work.root)
                for name, text in dict(newapp.re.findall(r'(?s)<file name="([^"]+)">(.*?)</file>', PAGE)).items():
                    (folder / name).write_text(text)
                (folder / newapp.CHECKS).parent.mkdir(exist_ok=True)
                (folder / newapp.CHECKS).write_text('[add a book]\nclick "Add"\nsee "Dune"\n')
                work.answer = 'You can write down what you read.'
        self.host.addons['playtest'] = Fake(home=self.home / 'jobs', alone=alone, out=set(), ports={}, touch=lambda place: None)
        with patch.object(newapp, 'agent_for', return_value='codex'):
            got = self.say('make me a reading log app', [PLAN], [seen()])
        self.assertEqual(len(turns), 2)
        self.assertEqual(got['status'], 'done', got)
        self.assertNotIn('only read', got['say'])
        self.assertIn('write down what you read', got['say'])

    def test_never_ready_when_a_check_fails(self):
        bad = seen(checks={'add a book': 'step 2 (see Dune): "Dune" does not stand on the page'})
        got = self.say('make me a reading log app', [PLAN, PAGE, *['<edit file="app.js"><old>let books</old><new>let books</new></edit>'] * 5], [bad])
        self.assertEqual(got['status'], 'unproven')
        self.assertIn('add a book', got['say'])
        self.assertNotIn('ready', got['say'])

    def test_a_check_that_ran_before_the_request_is_not_proof_of_the_change(self):
        self.made()
        reply = '<edit file="app.js"><old>let books = []</old><new>let books = []; // export</new></edit><done>Export works now.</done>'
        got = self.say('add a button to export the list', [reply], [seen()], part('add a button to export the list', 'app.js', 'let books = []; // export', 'see "Dune"'))
        self.assertEqual(got['status'], 'unproven')
        self.assertNotIn('Export works', got['say'])

    def test_a_new_but_unrelated_check_cannot_prove_a_bogus_claim(self):
        self.made()
        reply = '<edit file="app.js"><old>let books = []</old><new>let books = ["Other"]</new></edit><check name="heading">see "Books"</check><done>Export works now.</done>'
        proof = part('add a button to export the list', 'app.js', 'exportBooks()', 'see "Books"')
        got = self.say('add a button to export the list', [reply], [seen(), seen(checks={'add a book': '', 'heading': ''})], proof)
        self.assertEqual(got['status'], 'unproven')
        self.assertFalse(got['proof'])
        self.assertNotIn('Export works', got['say'])

    def test_a_real_new_line_and_a_check_that_passed_without_it(self):
        self.made()
        reply = '<edit file="app.js"><old>let books = []</old><new>let books = []; function exportBooks() {}</new></edit><check name="heading">see "Books"</check><done>Export works now.</done>'
        proof = part('add a button to export the list', 'app.js', 'let books = []; function exportBooks() {}', 'see "Books"')
        got = self.say('add a button to export the list', [reply], [seen(), seen(checks={'add a book': '', 'heading': ''}), seen(checks={'heading': ''})], proof)
        self.assertEqual(got['status'], 'unproven', got)
        self.assertNotIn('Export works', got['say'])

    def test_a_change_seen_only_after_a_press(self):
        self.made()
        reply = '<edit file="app.js"><old>let books = []</old><new>let books = []; add.onclick = () => alertBox.textContent = "Saved"</new></edit><check name="receipt">click "Add"\nsee "Saved"</check>'
        proof = part('show Saved when I press Add', 'app.js', 'let books = []; add.onclick = () => alertBox.textContent = "Saved"', 'see "Saved"')
        got = self.say('show Saved when I press Add', [reply], [seen(), seen(checks={'add a book': '', 'receipt': ''}), seen(checks={'receipt': 'no Saved'})], proof)
        self.assertEqual(got['status'], 'done', got)

    def test_a_wrong_page_or_failed_tab_at_the_right_address_is_not_open(self):
        for path, failed in [('other.html', False), ('', True)]:
            with self.subTest(path=path, failed=failed):
                self.host.desktop.go = lambda url, **_: Fake(url=url + path, failed=failed)
                got = self.say('make me a reading log app', [PLAN, PAGE], [seen()])
                self.assertEqual(got['status'], 'unproven', got)

    def test_never_ready_if_the_browser_missed_a_size(self):
        tour = seen()
        del tour.pictures['tablet']
        got = self.say('make me a reading log app', [PLAN, PAGE], [tour])
        self.assertEqual(got['status'], 'unproven')
        self.assertNotIn('ready', got['say'])

    def test_a_dead_server_is_not_a_success_if_the_tab_never_opened(self):
        app = self.made()
        app.preview.close()
        self.host.desktop.go = lambda *a, **k: Fake(url='about:blank')
        got = self.say('why does it not work?', ['<done>The server was down.</done>'], [seen()])
        self.assertEqual(got['status'], 'unproven')
        self.assertNotIn('started it', got['say'])

    def test_a_change_between_the_check_and_opening_is_not_ready(self):
        def opened(url, **_):
            path = next((self.home / 'Projects').glob('*/app.js'))
            path.write_text('another change')
            return self.go(url)
        self.host.desktop.go = opened
        got = self.say('make me a reading log app', [PLAN, PAGE], [seen()])
        self.assertEqual(got['status'], 'unproven')
        self.assertNotIn('ready', got['say'])

    def test_a_change_that_breaks_it_is_not_left_there(self):
        app = self.made()
        was = newapp.listed(app.folder)
        bad = seen(checks={'add a book': 'step 1 (click Add): there is no control "Add"'})
        got = self.say('make the heading say Novels', ['<edit file="app.js"><old>let books = []</old><new>oops(</new></edit><done>Novels.</done>', *['nothing'] * 5], [seen(), bad])
        self.assertEqual(got['status'], 'fail')
        self.assertEqual(newapp.listed(app.folder), was)

    def test_the_old_colour_is_measured(self):
        app = self.made()
        blue = dict(paper='rgb(200, 220, 255)')
        got = self.say('make the background blue', ['<edit file="style.css"><old>#111111</old><new>#111112</new></edit><done>It is blue.</done>'], [seen(), seen(**blue)],
                       part('make the background blue', 'style.css', 'h1 { color: #111112;}'))
        self.assertEqual(got['status'], 'done')
        edits = '<edit file="style.css"><old>#111112</old><new>#111113</new></edit><done>It is as before.</done>'
        got = self.say('no, the old colour', [edits, *['nothing'] * 5], [seen(**blue)])       # it says so, and it is still blue
        self.assertEqual(got['status'], 'unproven')
        self.assertIn('old colours', got['say'])
        self.assertIn('rgb(255, 255, 255)', '\n'.join(self.brain.asked))
        self.assertEqual(app, newapp.memory(self.host).last)

    def test_changing_the_colour_back_should_not_enlarge_the_buttons_again(self):
        large = dict(buttons=dict(Add=[120, 60, 20]))
        blue = seen(paper='rgb(200, 220, 255)', **large).traits
        job = Fake(goal='Bring back the original background. Keep the bigger buttons.', added=[], then=blue, app=Fake(states=[LOOKS, blue]))
        self.assertEqual(newapp.unlike(job, seen(**large)), [])
        self.assertTrue(newapp.unlike(job, seen()))
        self.assertTrue(newapp.unlike(job, seen(**blue)))

    def test_what_is_noted_is_of_the_version_that_stays(self):
        self.made()
        pale, deep = dict(paper='rgb(230, 239, 247)'), dict(paper='rgb(180, 210, 250)')
        edit = '<edit file="style.css"><old>#11111%d</old><new>#11111%d</new></edit><done>It is blue.</done>'
        slip = ['"Books" is hard to read']
        got = self.say('make the background blue', [edit % (1, 2), edit % (2, 3), 'nothing', 'nothing'], [seen(), seen(looks=slip, **pale), seen(looks=slip * 3, **deep)],
                       part('make the background blue', 'style.css', 'h1 { color: #111112;}'))
        self.assertEqual(got['status'], 'done')
        app = newapp.memory(self.host).last
        self.assertEqual(app.states[-1]['paper'], pale['paper'])
        got = self.say('no, the old colour', [edit % (2, 4), *['nothing'] * 5], [seen(**pale), seen(**deep)])      # a deeper blue is not the old colour either
        self.assertEqual(got['status'], 'unproven', got['say'])

    def test_another_colour_that_he_did_not_ask_for(self):
        self.made()
        got = self.say('make the buttons bigger', ['<edit file="style.css"><old>#111111</old><new>#222222</new></edit><done>Bigger.</done>', *['nothing'] * 5], [seen(), seen(buttons=dict(Add=[120, 60, 20]), paper='rgb(0, 0, 0)')])
        self.assertEqual(got['status'], 'unproven')
        self.assertIn('did not ask', got['say'])

    def test_why_changes_nothing_without_a_yes(self):
        app = self.made()
        (app.folder / 'app.js').write_text('let books = [\n')
        was = newapp.listed(app.folder)
        self.yes = False
        fix = '<edit file="app.js"><old>let books = [</old><new>let books = []</new></edit><cause>The list in app.js was cut off.</cause><done>Mended.</done>'
        got = self.say('why does it not work?', [fix], [seen(broken=['SyntaxError (app.js line 1)'])])
        self.assertEqual(got['status'], 'answer')
        self.assertIn('cut off', got['say'])
        self.assertEqual(newapp.listed(app.folder), was)
        self.yes = True
        got = self.say('why does it not work?', [fix], [seen(broken=['SyntaxError (app.js line 1)']), seen()],
                       part('why does it not work?', 'app.js', 'let books = []', 'see "Dune"'))
        self.assertEqual(got['status'], 'done')
        self.assertIn('let books = []', (app.folder / 'app.js').read_text())

    def test_undo_puts_the_files_back_but_not_over_his_own_work(self):
        app = self.made()
        was = newapp.listed(app.folder)
        self.say('make the heading green', ['<edit file="style.css"><old>#111111</old><new>#006633</new></edit><done>Green.</done>'], [seen(), seen(head='rgb(0, 102, 51)')])
        _, back = self.deeds[-1]
        path = app.folder / 'app.js'
        original = path.read_bytes()
        path.write_text('his own')
        with self.assertRaises(newapp.undo.Left):
            back()
        self.assertEqual(path.read_text(), 'his own')
        path.write_bytes(original.replace(b'\n', b'\r\n'))
        with self.assertRaises(newapp.undo.Left):
            back()
        path.write_bytes(original)
        back()
        self.assertEqual(newapp.listed(app.folder), was)

    def test_concurrent_edits_survive_a_failed_check(self):
        app = self.made()
        source, personal = app.folder / 'app.js', app.folder / 'mine.js'
        self.brain = Brain(['<edit file="style.css"><old>#111111</old><new>#222222</new></edit>', *['nothing'] * 5], BOOKS)
        calls = []
        def look(*a, **k):
            calls.append(1)
            if len(calls) == 1:
                return seen()
            if len(calls) == 2:
                source.write_bytes(b'work in progress')
                personal.write_bytes(b'private')
            return seen(checks={'add a book': 'no Add button'})
        with patch.object(newapp.apptour, 'tour', side_effect=look):
            got = newapp.handle(self.actor, 'make the heading dark', 0, None, lambda: None)
        self.assertEqual(got['status'], 'fail')
        self.assertEqual(source.read_bytes(), b'work in progress')
        self.assertEqual(personal.read_bytes(), b'private')

    def test_a_file_the_reader_cannot_decode_is_not_free_to_overwrite(self):
        app = self.made()
        path = app.folder / 'mine.js'
        path.write_bytes('private'.encode('utf-16'))
        got = self.say('add a button', ['<file name="mine.js">document.body.append("hello")</file>'], [seen()])
        self.assertNotEqual(got['status'], 'done')
        self.assertEqual(path.read_bytes(), 'private'.encode('utf-16'))

    def test_undo_also_protects_the_check_file(self):
        app = self.made()
        self.say('make the heading green', ['<edit file="style.css"><old>#111111</old><new>#006633</new></edit>'], [seen(), seen(head='rgb(0, 102, 51)')])
        _, back = self.deeds[-1]
        path = app.folder / newapp.CHECKS
        path.write_bytes(b'my new check')
        with self.assertRaises(newapp.undo.Left):
            back()
        self.assertEqual(path.read_bytes(), b'my new check')
        self.assertIn('#006633', (app.folder / 'style.css').read_text())

    def test_a_declined_why_cannot_remove_or_replace_helpers(self):
        app = self.made()
        app.about['kind'] = 'local'
        files = {newapp.ABOUT: json.dumps(app.about), newapp.TEMPLATE: 'my server', newapp.HELP: 'my helpers'}
        newapp.write(app.folder, files)
        self.yes = False
        with patch.object(newapp.projectrun, 'own_python', return_value=sys.executable):
            self.say('why does it not work?', ['<edit file="style.css"><old>#111111</old><new>#006633</new></edit>', 'nothing', 'nothing'], [seen()])
        self.assertEqual({k: (app.folder / k).read_text() for k in files}, files)

    def test_an_engine_or_a_named_agent_is_not_for_here(self):
        projects = Fake(starter=lambda goal: ([], 'codex'))
        self.host.addons['agents'] = Fake(projects=projects)
        for goal, here in (('make me a landing page for my taco truck', True), ('start a little platformer in Godot', False), ('make me a landing page with Codex', False), ('just build me a landing page', False), ('make me a react app', False)):
            self.assertEqual(newapp.takes(self.host, goal, 'codex'), here, goal)
        self.assertTrue(newapp.takes(self.host, 'make me a react app', ''))
        self.assertFalse(newapp.takes(self.host, 'start a little platformer in Godot', ''))

    def test_stop_while_it_is_written(self):
        class Halt(RuntimeError):
            pass

        def check():
            if self.cards:
                raise Halt
        self.actor.check = check
        with self.assertRaises(Halt):
            self.say('make me a reading log app', [PLAN, PAGE], [seen()])
        self.assertFalse(self.opened)

    def test_one_question_and_then_it_goes_on(self):
        ask = json.dumps({**json.loads(PLAN), 'ask': 'For you alone or for the shop?'})
        self.actor.talk = ()
        got = self.say('make me a log app', [ask], [seen()])
        self.assertEqual((got['status'], got['say']), ('ask', 'For you alone or for the shop?'))
        got = self.say('for me alone', [ask, PAGE], [seen()], BOOKS.replace('reading log', 'log') + part('for me alone', 'app.js', 'let books = []', 'see "Dune"'))
        self.assertEqual(got['status'], 'done')


class Preview:
    def __init__(self, plan, alone=False):
        self.plan, self.port, self.running, self.up = plan, 0, None, False

    def start(self, stopped):
        self.up = True

    def ready(self):
        return self.up

    def close(self):
        self.up = False


class Words(unittest.TestCase):
    def test_wishes(self):
        for app, text in (('', 'can you make me a habit tracker'), ('chrome.exe', 'hey so I run a small bakery and I need a website with our opening hours'), ('', 'build me a little game where you catch falling stars'),
                          ('', 'I want a tool that renames my photos by date'), ('explorer.exe', "make me an app that shows my packing list"), ('Code.exe', 'make me a web app for splitting bills')):
            self.assertTrue(newapp.wish(text, Fake(app=app)), text)

    def test_a_description_before_the_order(self):
        front = Fake(app='chrome.exe')
        for words in ('I need a tool to revise with, could you make me a vocabulary trainer?',
                      'Build a sketching thing, like a pad where I can draw.',
                      "I'd like something simple on my laptop that counts down my rest breaks."):
            self.assertTrue(newapp.wish(words, front), words)
        for words in ('I need a tool to revise with, do not make me a vocabulary trainer.',
                      'Could you make me a dashboard in Excel?', 'Make a thing like this chair.',
                      'I want something nice from the shop that I can wear.'):
            self.assertFalse(newapp.wish(words, front), words)

    def test_no_wishes(self):
        for app, text in (('', 'make me a page in Notion about the trip'), ('EXCEL.EXE', 'make a dashboard'), ('', 'set a timer for ten minutes'), ('', 'write an email about the new app'), ('Godot.exe', 'make a game over screen'),
                          ('chrome.exe', 'open the game page'), ('Code.exe', 'make a new module script for shared utilities'), ('', 'how do I make an app'), ('', 'make this page bigger'), ('RobloxStudioBeta.exe', 'make a shop app for my phone'),
                          ('', "don't make a website"), ('', 'I need the app you made'), ('Figma.exe', 'create a landing page'), ('', 'make a list of things that we need'), ('', 'create a new folder called app')):
            self.assertFalse(newapp.wish(text, Fake(app=app)), text)
        self.assertFalse(newapp.wish('make me a landing page', Fake(app='chrome.exe', url='https://www.figma.com/file/1')))
        self.assertFalse(newapp.wish('I need a personal trainer', Fake(app='notepad.exe')))
        self.assertTrue(newapp.wish('Could you build me a little spelling trainer?', Fake(app='notepad.exe')))

    def test_what_is_about_the_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve() / 'log'
            (folder / newapp.OWN).mkdir(parents=True)
            about = dict(name='Reading Log', wish='x', kind='page', port=41234)
            (folder / newapp.ABOUT).write_text(json.dumps(about))
            host = Fake(addons={})
            mind = newapp.memory(host)
            app = mind.last = mind.apps['x'] = newapp.Made(folder, about)
            front, other = Fake(url='http://127.0.0.1:41234/', app='chrome.exe'), Fake(url='https://example.com', app='chrome.exe')
            for text in ('bigger buttons', 'no, the old colour', 'why does it not work', "why's it gone blank on me, did something break?", 'where did my notes go', 'keep it after a reload', 'can you make it darker', 'go back to the old colour'):
                self.assertIs(newapp.about_it(host, text, front), app, text)
                self.assertIsNone(newapp.about_it(host, text, other), text)
            for text in ('scroll down', 'open my mail', 'what time is it', 'thanks', 'click add', 'close this tab', 'play some music', 'ok great', 'send this to Anna'):
                self.assertIsNone(newapp.about_it(host, text, front), text)


class Text(unittest.TestCase):
    def test_edits(self):
        self.assertEqual(newapp.edited('a {\n  b\n}\n', 'a {\nb\n}', 'a {\n  c\n}'), 'a {\n  c\n}\n')
        for old in ('x', 'b'):
            with self.assertRaises(ValueError):
                newapp.edited('b\nb\n', old, 'c')

    def test_what_a_tool_may_not_do(self):
        for line in ('import subprocess', 'import shutil', 'os.replace(a, b)', 'import socket', 'from urllib import request', 'os.remove(p)', 'p.unlink()', 'shutil.rmtree(p)', 'eval(x)', 'os.environ', '__import__("os")', 'os.system("x")', 'x.__globals__', 'def f(:'):
            self.assertTrue(newapp.python_slips('import os\n' + line), line)
        self.assertEqual(newapp.python_slips('import json, os\nfrom pathlib import Path\nrows = []\nrows.remove(1)\nfrom pcfiles import move\nmove("a", "b".replace("b", "c"))'), [])

    def test_files_of_his_are_never_overwritten(self):
        import datetime
        with tempfile.TemporaryDirectory() as tmp:
            tools = {}
            exec(newapp.HELPERS, tools)
            a, b = Path(tmp, 'a.jpg'), Path(tmp, 'b.jpg')
            when = datetime.datetime(2030, 7, 3, 9, 12, 44)
            tools['photo'](a, when)
            b.write_text('his')
            self.assertEqual(tools['taken'](a), when)
            self.assertIsNone(tools['taken'](b))
            self.assertEqual(tools['move'](a, b).name, 'b-2.jpg')
            self.assertEqual(tools['copy'](b, b).name, 'b-3.jpg')
            self.assertEqual((b.read_text(), a.exists()), ('his', False))

    def test_keys_the_internet_and_other_names(self):
        job = Fake(kind='page', files={'index.html': '<script src="https://cdn.example/x.js"></script><script src="gone.js"></script>', 'app.js': 'const apiKey = "abcd1234efgh5678ijkl"'})
        told = '\n'.join(newapp.Job.slips(job))
        self.assertIn('cdn.example', told)
        self.assertIn('gone.js', told)
        self.assertIn('key', told)
        for name in ('../x.js', '.env', 'app.py', 'con.js', 'a/../../b.js', 'C:/x.js', 'package.json', 'x.exe', '.git/config', 'node_modules/a.js'):
            self.assertFalse(newapp.fits(name), name)

    def test_steps(self):
        self.assertEqual(apptour.steps('click "Delete" by "Read"\ntype "Day" = 2031-05-20\nhold ArrowRight 600')[1], ('type', 'Day', '', '2031-05-20', ''))
        for line in ('press "x"', 'click', 'type "x"'):
            with self.assertRaises(ValueError):
                apptour.steps(line)


class Server(unittest.TestCase):
    def test_only_the_page_of_this_app_may_ask(self):
        import http.client
        import subprocess
        import time
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'app.py').write_text(newapp.SERVER % 47811)
            (folder / 'tool.py').write_text('def api_hi(data):\n    return dict(got=data["a"])\n')
            (folder / 'index.html').write_text('hello')
            p = subprocess.Popen([sys.executable, 'app.py'], cwd=folder, stdout=subprocess.PIPE)
            try:
                p.stdout.readline()

                def ask(way, path, body=None, **heads):
                    c = http.client.HTTPConnection('127.0.0.1', 47811, timeout=5)
                    c.request(way, path, body, {'Content-Type': 'application/json', **heads})
                    r = c.getresponse()
                    return r.status, r.read().decode()
                for _ in range(40):
                    try:
                        self.assertEqual(ask('GET', '/'), (200, 'hello'))
                        break
                    except OSError:
                        time.sleep(.1)
                self.assertEqual(ask('POST', '/api/hi', '{"a": 1}'), (200, '{"got": 1}'))
                self.assertEqual(ask('POST', '/api/hi', '{"a": 1}', Origin='https://bad.example')[0], 404)
                self.assertEqual(ask('POST', '/api/hi', '{"a": 1}', Host='bad.example')[0], 404)
                self.assertEqual(ask('POST', '/api/hi', '{"a": 1}', **{'Content-Type': 'text/plain'})[0], 404)
                for path in ('/tool.py', '/../secret.html', '/.terppilot/app.json'):
                    self.assertEqual(ask('GET', path)[0], 404, path)
            finally:
                p.kill()
                p.wait()
                p.stdout.close()


if __name__ == '__main__':
    unittest.main()
