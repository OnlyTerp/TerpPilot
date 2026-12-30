"""Whole requests only. No window, model, account, or key presses."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace as Fake

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import host
import daywords
from wordsense import Meaning, match, phrase


# Each row is a distinct target. None means no shortcut, even in the right
# window. Pairing *across* owners catches collisions that per-owner tests miss.
NEIGHBOURS = {
    'godot.exe': ('Run the whole Godot game', 'Play just the open scene', 'Stop the playtest in Godot',
                  'Explain the most recent Godot error', 'Save the active Godot scene'),
    'RobloxStudioBeta.exe': ('Launch a playtest in Roblox Studio', 'End the Studio playtest',
                             'Explain the latest error in Studio Output'),
    'code.exe': ('Bring up the VS Code command palette', 'Open workspace wide search in VS Code',
                 'Jump to the definition of the selected symbol', 'List references to the selected symbol',
                 'Take me to the next error in the editor', 'Terminate the integrated terminal in VS Code',
                 'Summarize the local changes in my code', 'Save my edits'),
    'explorer.exe': ('Load the current folder in Visual Studio Code', 'Check the status of my coding agents',
                     'List the jobs in progress', 'List my open application windows', 'Open the Windows Start menu',
                     'Minimize every open window', 'List my OBS scenes', 'Bring OBS forward',
                     'Dismiss the drawing overlay', 'How much time remains on my timer'),
    'excel.exe': ('Save my document in place', 'Close this document', 'Bold the first row',
                  'Explain the selected cell formula', 'Calculate the monthly totals for this table',
                  'Chart this selected data', 'Highlight all past due invoices', 'Who owes the most'),
    'notepad.exe': ('Cut the draft down to two sentences',),
    'chrome.exe': ('Copy the first code snippet', 'Go back one page', 'Scroll down the page', 'Scroll up the page',
                   'Review this GitHub pull request'),
    'msedge.exe': ('Give me a rundown of this webpage', 'Read me the current article out loud',
                   'Enlarge this web page', 'Locate the first empty field on this form', 'Review my shopping cart',
                   'Is this website offline', 'Tell me the number of open browser tabs', 'Read out all headings on this page'),
    'desktop': ('Name all the available skills', 'How are the background workers doing', 'Enlarge the live caption text',
                'Diagnose the missing audio on my PC', 'What is consuming all my storage space', 'Grab the table in this screenshot',
                'Look for typos in this paragraph', 'Tell me your capabilities', 'Repeat the previous spoken answer',
                'Show the cost of the most recent job', 'Enlarge the TerpPilot bar', 'Launch Windows Magnifier',
                'What repeated tasks have you spotted', 'Show the latest Windows alerts', 'Allow me extra time to finish talking',
                'Launch Chrome', 'Bring Notepad forward', 'Open Visual Studio Code', 'Pause my music', 'Lower the volume',
                'Mute my computer', 'Unmute my computer', 'Undo your last action'),
    'winword.exe': (
        'Show numbers over the clickable buttons', 'Slide the mouse left', 'Make a quiz about this screen',
        'Is the game fix finished', 'List the scheduled backup jobs', 'Summarise the meeting notes',
        'Read the word beneath my mouse', 'Copy the current lesson',
        'Repeat the same action for every remaining row', 'Learn this routine by watching me',
        'Conceal my sticky notes', 'My handover is done you can proceed', 'Read out my to do list',
        'Raise my hand in this meeting', 'List my saved snippets', 'Is Bluetooth enabled',
        'Go back one step in the tutorial', 'Repeat this step', 'How long is my last recording',
        'Select the newest picture', 'Begin counting out loud into a table', 'Tell me the local forecast today',
        'List my private apps', 'What do you remember about me', 'Read my schedule today',
        'Which Windows settings did you modify', 'Check for updates to my applications',
        'Mark this program as a game', 'Play some tunes', 'Check TerpPilot for updates',
        'Enable the Java Access Bridge', 'Enable dwell clicking', 'Spell the current word',
        'What is the game score', 'Highlight the last word', 'Tell me the current time',
        'Summarize the livestream chat', 'Hit the Escape key', 'Read out the menu', 'Go to the next form field',
        'What does my warranty say about parts', 'Fill in the PDF form', 'Play back the last ten seconds'),
    'firefox.exe': (
        'Catch me up on this Slack channel', 'Fit the drawing on screen', 'Count the words in this document',
        'Play the second video', 'Reopen the site I visited yesterday', 'Return to the search results',
        'Open the least expensive product', 'Find the cheapest item across every page', 'Order by cheapest first',
        'Move down two pages', 'Open the second entry', 'Show my emails from Dana',
        'Look up Garden Tools on this website', 'Click Retry once it appears'),
    'guard': ('Close the program', 'Close the tab', 'Close without saving', 'Save as', 'Send it',
              'Open Notepad no I changed my mind', 'Mute the computer stop I changed my mind',
              'Open Chrome then clear my email', 'Repeat the last step except for the final row',
              'Check my cart and pay', 'Read text from my second tab', 'Show emails from Dana and Jamie',
              'Search this site for a charger and buy one', 'Click Confirm once it appears and pay',
              'Tell them I finished my handover', 'Switch off dwell clicking', 'Play the third video',
              'Select the first photo', 'Show just the private passwords', 'Show the forecast for tomorrow',
              'Open the second window and close it', 'Turn off the Java access bridge',
              'Search for an email from Pat tomorrow', 'Go ahead and publish the game',
              'Stop, no, open the browser',
              'Delete the file', 'Publish this game', 'Pay this invoice', 'Hide the terminal',
              'Start streaming', 'Close the file and discard changes', 'Resume the second one',
              'Make the payment', 'Save all', 'Save a copy', 'Close the whole application',
              'Put the second of those up front', 'Stop the second agent', 'Check whether agents overlap',
              'Three agents: fix login, add a theme, tests for shop', 'Which marked receipts are pending payment',
              'Create a sheet from the selected invoices', 'How much did I spend on software in May'),
}


KEYS = {
    'winword.exe': (
        'digits', 'pointer', 'quiz', 'playtest', 'backup', 'callnotes', 'pointat', 'lesson', 'rest', 'teach',
        'pins', 'handover', 'lists', 'meetings', 'styles', 'chores', 'follow', 'guide', 'media', 'pickers', 'count',
        'weather', 'privacy', 'memory', 'agenda', 'tweaks', 'programs', 'gaming', 'tunes', 'renew', 'java', 'dwell',
        'spelling', 'gamefeed', 'retouch', 'sums', 'onair', 'keys', 'menuing', 'formfill', 'papers', 'pdfform',
        'hearsay'),
    'firefox.exe': (
        'teamchat', 'strokes', 'gdocs', 'playit', 'before', 'trail', 'results', 'gather', 'sift', 'scrolls',
        'pagelist', 'mailweb', 'sitesearch', 'react'),
    'godot.exe': ('godot run', 'godot scene', 'godot stop', 'godot error', 'godot save'),
    'RobloxStudioBeta.exe': ('studio run', 'studio stop', 'studio error'),
    'code.exe': ('palette', 'search', 'definition', 'references', 'problem', 'terminal', 'local diff', 'save'),
    'explorer.exe': ('folder', 'agents', 'jobs', 'windows', 'start', 'desktop', 'scenes', 'obs', 'drawing', 'timer'),
    'excel.exe': ('office save', 'office close', 'bold', 'explain', 'month', 'chart', 'late', 'owes'),
    'notepad.exe': (2,),
    'chrome.exe': ('example', 'back', 'down', 'up', 'pull diff'),
    'msedge.exe': ('reader', 'listen', 'surf', 'formcheck', 'checkout', 'webstate', 'tabkeeper', 'headings'),
    'desktop': ('skills', 'workers', 'captions', 'fixit', 'space', 'across', 'redpen', 'hello', 'narrate', 'meter',
                'barsize', 'ease', 'notices', 'inbox', 'unhurried', 'chrome', 'notepad', 'vs code', 'pause', 'quieter',
                'mute', 'unmute', 'undo'),
}


class Fast(unittest.TestCase):
    def setUp(self):
        self.owner = host.Host.__new__(host.Host)
        self.pilot = Fake(guest=None, shy=False, open=False, past=Fake(job=5))
        self.owner.s = Fake(pending=None, terppilot=self.pilot)
        self.pilot.host = self.owner
        self.owner.addons = {}
        self.owner.log = self.owner.push = lambda *_, **kw: None
        self.owner.desktop = Fake(has=lambda app: app in ('obs', 'chrome', 'notepad'))
        self.page = Fake(at={'window_id': 45, 'pid': 99}, app='explorer.exe')

    def ask(self, text):
        self.pilot.goal = text
        return self.owner.quick(text, self.page)

    def test_focus_is_not_an_obs_operation(self):
        for text in ('Make OBS Studio the active window.', 'Pop OBS Studio back into view',
                     'Get the OBS window up on my screen.', 'Switch over to OBS Studio, please.',
                     'Move OBS in front of everything else.', 'Switch focus to the OBS Studio window.',
                     'Pull OBS Studio out of the background.', 'Let me see the OBS app again.',
                     'OBS Studio to the front, please.', 'Foreground the OBS application.',
                     'Bring OBS up and make it the active window.', 'Get the hidden OBS window back on screen.',
                     'Show the main OBS window so I can inspect the scene.', 'Open OBS on this computer.',
                     'Can you make OBS appear on screen?', 'OBS, come to the front.',
                     "Bring OBS back. It's hidden behind my other windows.",
                     'Open OBS Studio so I can start recording.', 'Open OBS and put it in front.'):
            with self.subTest(text=text):
                step = self.ask(text)
                self.assertTrue(step)
                self.assertEqual((step.hit.kind, step.hit.value), ('app', 'obs'))
        for text in ('Open OBS settings', 'Is OBS open?', 'Do not start OBS', 'Start recording in OBS',
                     'Start OBS and stream', 'Why is OBS hidden?', 'Type "launch OBS"', 'If OBS is hidden, restore it',
                     'The agent said to open OBS', 'open OBS on my other screen', 'Start the OBS virtual camera',
                     'Start streaming in OBS', 'Open OBS and hit record', 'OBS running?', 'OBS open?',
                     'Show me whether OBS is active', 'Start OBS recording', 'Bring up everything except OBS',
                     'Open OBS so you can start streaming', 'Show OBS so I can watch and start recording',
                     'Launch OBS so I can watch. Start the stream.', 'Open OBS and put it in the tray',
                     'Launch OBS hidden', 'Open OBS minimized in the background', 'Open OBS and start recording'):
            self.assertFalse(self.ask(text), text)

    def test_eligibility(self):
        request = 'Make OBS Studio the active window'
        self.owner.s.pending = {'what': 'Publish this?'}
        self.assertFalse(self.ask(request))
        self.owner.s.pending = None
        for guard in ('guest', 'shy', 'open'):
            setattr(self.pilot, guard, True)
            self.assertFalse(self.ask(request), guard)
            setattr(self.pilot, guard, False)
        self.pilot.goal = 'Never ' + request
        self.assertFalse(self.owner.quick(request, self.page))
        self.owner.desktop.has = lambda name: False
        self.assertFalse(self.ask(request))

    def test_ambiguity_and_unexplained_words(self):
        parts = (Meaning('files', 'display my files', show='show|display', ignore='my'),
                 Meaning('browser', 'show files', show='show|display', ignore='my'))
        self.assertIsNone(match(phrase('Please display the old files'), parts))
        self.assertIsNone(match(phrase('Please display files'), parts))
        self.assertEqual(match(phrase('My files, show please'), parts[:1]), 'files')

    def test_owned_requests(self):
        import agents
        import draw
        import habits
        import obs
        import office
        import system

        def add(name, kind, **fields):
            part = kind.__new__(kind)
            vars(part).update(host=self.owner, **fields)
            self.owner.addons[name] = part

        add('agents', agents.Agents)
        add('draw', draw.Draw, made=[{}])
        add('obs', obs.Obs, there=lambda: True, reach=lambda: None)
        add('system', system.System, kept=dict(done=[], layouts={}))
        add('habits', habits.Habits, timers=Fake(all=[dict(what='pasta')]), recent=[], names={})
        sheet = Fake(sheet=True, marked=lambda: None, formulas=lambda box: [['Header']], used=lambda: (1, 1, 2, 2))
        add('office', office.Office, fits=lambda w: w.app == 'excel.exe', ask=lambda w, read, *_: read(sheet))
        self.page.app = 'excel.exe'
        for goal, want in [
            ('Check the progress of my coding agents', dict(do='agent', act='status', aloud=True)),
            ('Name all my OBS Studio scenes', dict(do='obs', act='status', what='scenes')),
            ('When does my countdown finish?', dict(do='habit', act='timers', what='')),
            ('Tuck away all my open windows', dict(do='sys', act='desktop')),
            ('Dismiss your sketch', dict(do='draw', clear=True)),
            ('Apply boldface to row one', dict(do='cells', look=dict(bold=True), at='1:1', quiet=True)),
        ]:
            with self.subTest(goal=goal):
                self.pilot.goal = goal
                self.owner.hummed = self.owner.asked = goal
                self.assertEqual(daywords.quick(self.owner, goal, self.page), want)

    def test_local_choices(self):
        self.page.app = 'msedge.exe'
        self.page.tap, self.page.tabs = True, [{}]
        for text, kind, action in (
            ('Get Chrome up on my screen', 'app', 'chrome'),
            ('Bring me to the prior page', 'page', 'back'),
            ('Nudge down the page a touch', 'scroll', 'down'),
            ('Temporarily pause playback', 'pc', 'pause'),
            ('Silence my computer', 'pc', dict(act='mute', of='pc')),
            ('Restore the audio on my computer', 'pc', dict(act='unmute', of='pc')),
        ):
            with self.subTest(text=text):
                step = self.ask(text)
                self.assertIsNotNone(step)
                self.assertEqual((step.hit.kind, step.hit.value), (kind, action))
        self.assertEqual(self.ask('Reverse the most recent change you made').back, dict(do='undo'))
        self.page.tabs = []
        self.assertFalse(self.ask('Bring me to the prior page'))

    def test_working_words(self):
        import engine
        import roblox
        import workbook

        studio = roblox.Roblox.__new__(roblox.Roblox)
        self.owner.addons['roblox'] = studio
        self.page.app = 'RobloxStudioBeta.exe'
        for goal, act in zip(NEIGHBOURS[self.page.app], ('play', 'stop', 'error'), strict=True):
            with self.subTest(goal=goal):
                step = self.ask(goal)
                self.assertIsInstance(step, roblox.Spoken)
                self.assertEqual(step['act'], act)
                self.assertEqual(roblox.request(goal), {'act': act})  # re-read at serve, from his actual words
        godot = engine.Engine.__new__(engine.Engine)
        godot.at = lambda w: Fake(engine='godot', ready=lambda: True, ask=lambda _: dict(playing=True, chosen=[]))
        self.owner.addons['engine'] = godot
        self.page.app = 'godot.exe'
        for goal, act in zip(NEIGHBOURS[self.page.app], ('run', 'run', 'stop', 'error', 'save'), strict=True):
            with self.subTest(goal=goal):
                target = dict(do='engine', act=act)
                if 'scene' in goal and act == 'run':
                    target['current'] = True
                self.assertEqual(self.ask(goal), target)
        for goal, act in zip(NEIGHBOURS['excel.exe'][3:], ('explain', 'month', 'chart', 'late', 'owes'), strict=True):
            with self.subTest(goal=goal):
                self.assertEqual(workbook.request(phrase(goal)), act)
        self.page.app = 'excel.exe'
        self.owner.office = True
        self.assertEqual(self.ask('Save this file under its current name').desk, 'office save')
        self.page.app = 'notepad.exe'
        self.assertEqual(self.ask('Give me a two-sentence version instead of that long draft').desk, 2)

    def test_free_pointer_still_belongs_to_the_list(self):
        import pointing
        import jobs
        rows = [('a', 'Alpha'), ('b', 'Beta'), ('c', 'Gamma')]
        pointing.show(self.owner, 'windows', rows, window=self.page)
        focus = self.ask('Put the second of those up front')
        self.assertIsInstance(focus, pointing.Pick)
        self.assertEqual(focus['n'], 2)
        self.assertIs(focus.token, self.owner._pointing.token)
        self.assertFalse(self.ask('Put the second of those up front and send it'))
        self.assertFalse(self.ask("Don't put the second of those up front"))
        self.owner.addons['jobs'] = jobs.Jobs.__new__(jobs.Jobs)
        pointing.show(self.owner, 'jobs', rows)
        for q in ('Get the second paused task going again', 'Keep working on the second paused job',
                  'Continue item two from the paused tasks you read'):
            step = self.ask(q)
            self.assertIsInstance(step, jobs.Own, q)
            self.assertEqual(step['id'], 'b')
            self.assertIs(step.token, self.owner._pointing.token)
        self.owner._pointing.until = 0
        self.assertFalse(self.ask('Get the second paused task going again'))

    def test_shared_office_process_does_not_identify_the_document(self):
        self.owner.office = True
        self.page.app = 'soffice.bin'
        self.page.title = 'Invoices.odt - LibreOffice Writer'
        self.assertFalse(self.ask('Close the spreadsheet but keep the app open'))
        self.assertEqual(self.ask('Save my document in place').desk, 'office save')
        self.page.title = 'Invoices.ods - LibreOffice Calc'
        self.assertEqual(self.ask('Close the spreadsheet but keep the app open').desk, 'office close')
        self.assertFalse(self.ask('Save the Writer document'))

    def test_more_choices_still_need_their_owner_and_target(self):
        import agenda
        import pins
        import formfill
        self.owner.addons['agenda'] = agenda.Agenda.__new__(agenda.Agenda)
        import datetime
        self.owner.agenda.host, self.owner.agenda.feeds = self.owner, [Fake()]
        self.owner.agenda.here = Fake(wall=lambda _: datetime.datetime(2026, 1, 1))
        self.owner.agenda.now = lambda: 0
        self.owner.addons['pins'] = pins.Pins.__new__(pins.Pins)
        self.owner.pins.pins = [dict(note='Home')]
        self.owner.addons['formfill'] = formfill.Fields.__new__(formfill.Fields)
        self.owner.formfill.walk = Fake(on=False)
        self.assertEqual(self.ask('Read out my schedule for today'),
                         dict(do='agenda', act='read', when='today', aloud=True))
        self.assertEqual(self.ask('Put all my sticky notes out of sight'), dict(do='pin', act='hide'))
        self.owner.pins.pins = []
        self.owner.pins.off = True
        self.assertFalse(self.ask('Put all my sticky notes out of sight'))
        self.assertEqual(self.ask('Advance to the following form field'), dict(do='field', act='next'))
        self.owner.formfill.walk.on = True
        self.assertFalse(self.ask('Advance to the following form field'))
        for text in ('Put just this sticky note out of sight', 'Show me my schedule next Tuesday',
                     'Advance to the following empty field', 'No, hide my notes', 'Show me the list of private passwords',
                     'Enable JavaScript', 'Start a Java game', 'Check out my cart and pay for it'):
            self.assertIsNone(daywords.classify('chrome.exe', text), text)

    def test_a_withdrawn_or_corrected_order_does_not_become_a_shortcut(self):
        import reflex
        self.owner.desktop.running = lambda _: None
        self.owner.addons['listener'] = Fake(quick=lambda *_: dict(do='unexpected'))
        for text in ('Open Chrome, no', 'Open Notepad. Stop!', 'Open Chrome no do not',
                     'Close the, no, minimise the browser', 'Open Chrome, wait, no, open Notepad',
                     'Open Chrome and then stop', 'Mute the computer. No.'):
            self.assertFalse(self.ask(text), text)
            self.assertIsNone(reflex.find(text, self.page, desktop=self.owner.desktop), text)

    def test_ambiguous_lists_and_search_suffixes_wait_for_interpretation(self):
        import daywords, morechoices
        for text in ('Read out all my unfinished tasks.', 'Please go over my list of tasks.',
                     'Open the second app in the list.'):
            self.assertIsNone(daywords.classify('chrome.exe', text), text)
        text = 'search this site for camping gear results'
        self.assertIsNone(morechoices.literal(text, text, True))

    def test_no_click_for_the_purpose_of_opening_an_app(self):
        import pagelist
        for text in ('open roam for a meeting', 'open comb and search for hotels', 'open chrome for an interview'):
            self.assertIsNone(pagelist.meant(text), text)
        self.assertEqual(pagelist.meant('open the details link for the blue bike'),
                         dict(part='details', kind='link', way='for', of='blue bike'))

    def test_preflight_never_starts_a_known_prefix_of_an_unknown_pair(self):
        import reflex
        self.owner.desktop.running = lambda _: None
        self.assertTrue(reflex.independent(['mute the computer', 'open notepad'], self.owner.desktop))
        for pair in (['mute the computer', 'tell me a joke'], ['open chrome', 'explain the weather'],
                     ['open notepad', 'click the second button'], ['open notepad', 'stop']):
            self.assertFalse(reflex.independent(pair, self.owner.desktop), pair)

    def test_named_arguments_and_changed_targets(self):
        import morechoices
        for text, owner, value in (
                ('Look up Red Shoes on this site', 'sitesearch', dict(text='Red Shoes')),
                ('Show me emails from Jordan', 'mailweb', {'from': 'jordan'}),
                ('Press Retry once it appears', 'react', dict(press='retry'))):
            key, _, expect = morechoices.literal(phrase(text), text, True)
            self.assertEqual(key, owner)
            self.assertTrue(value.items() <= expect.items())
        for text in ('Look up Red Shoes here or in another tab', 'Press Retry once it appears and open the file',
                     'Show me emails from her', 'Click the button when it appears', 'Find mail from Jordan tomorrow'):
            self.assertIsNone(morechoices.literal(phrase(text), text, True), text)

    def test_side_choices(self):
        for goal, key in (('What takes up the most storage space on this PC?', 'space'),
                          ('Name the tasks I keep repeating', 'notices'),
                          ('Give me the highlights of this article', 'reader'),
                          ('Check my PC for missing sound', 'fixit'),
                          ('Please read the contents of this web page to me', 'listen'),
                          ('Count the open tabs in this browser', 'tabkeeper'),
                          ('Read out my latest notifications', 'inbox'),
                          ('Show me everything in my cart', 'checkout')):
            self.assertEqual(daywords.classify('chrome.exe', goal), key, goal)
        for goal in ('Show me everything in my cart and pay', 'Buy the items in my cart', 'Read out my email alerts',
                     'What folders take the most space', 'Tell me the checkout total', 'Check my microphone',
                     'Do not repeat that', 'Make only the article heading larger', 'Read the second section aloud'):
            self.assertIsNone(daywords.classify('chrome.exe', goal), goal)

    def test_explorer_invoice_words(self):
        import paperwork
        for text, expected in [
            ('Build a new workbook from my highlighted receipts in File Explorer', ('rows', (None, '.xlsx'))),
            ('Generate a sheet with the two invoices I selected', ('rows', (2, None))),
            ('Turn my current invoice selection into a spreadsheet', ('rows', (None, None))),
            ('Make a table of this one invoice', ('rows', (1, None))),
            ('Put five invoices into a csv', ('rows', (5, '.csv'))),
            ('Which marked receipts are pending payment?', ('unpaid', None)),
            ('What were my software expenses for November 2025?', ('spend', (11, 2025))),
            ('What did I pay for software in March?', ('spend', (3, None))),
        ]:
            self.assertEqual(paperwork.request(text), expected, text)
        for text in ('Make a spreadsheet of everything in this folder', 'Pay any unpaid invoices',
                     'Pay for software in March', 'Make a sheet except the first invoice',
                     'How much did I spend on software subscriptions in November?', 'Report software costs in May or June',
                     'Put the invoices into a sheet using an AI for scans', 'Do not put them in a new sheet',
                     'Put two invoices and three receipts in this sheet', 'Please send the unpaid bills'):
            self.assertIsNone(paperwork.request(text), text)

    def test_neighbours(self):
        import itertools
        import agentqueue
        import paperwork
        import pointing
        for app, goals in NEIGHBOURS.items():
            if app == 'guard':
                continue
            for goal, key in zip(goals, KEYS[app], strict=True):
                self.assertEqual(daywords.classify(app, goal), key, goal)
            for goal in NEIGHBOURS['guard']:
                self.assertFalse(daywords.classify(app, goal), (app, goal))
        # Neither alternative may win, in either relevant foreground.
        rows = [(app, x) for app, goals in NEIGHBOURS.items() for x in goals]
        pointing.show(self.owner, 'windows', [('a', 'Alpha'), ('b', 'Beta')], window=self.page)
        for (first, a), (second, b) in itertools.combinations(rows, 2):
            for goal in (a + ' or ' + b, b + ' or ' + a):
                for app in {first, second} - {'guard'} or {'excel.exe'}:
                    self.assertFalse(daywords.classify(app, goal), (app, goal))
                self.assertIsNone(agentqueue.plan(goal, True), goal)
                self.assertIsNone(paperwork.request(goal), goal)
                self.pilot.goal = goal
                self.assertFalse(pointing.quick(self.owner, goal.casefold(), self.page), goal)

    def test_no_hidden_second_step(self):
        for app, text in [('godot.exe', 'Open the game project in Godot'), ('godot.exe', 'Open this scene'),
                          ('godot.exe', 'Record the scene'), ('chrome.exe', 'Last'), ('chrome.exe', 'Previous tab')]:
            self.assertIsNone(daywords.classify(app, text), text)
        for text in ('What month is this?', 'What is the monthly payment?', 'Send the monthly totals',
                     'Delete overdue invoices', 'Pay the biggest balance', 'Show me the current month',
                     'Close this file without saving it', 'Close the program', 'Save as final.xlsx'):
            self.assertIsNone(daywords.classify('excel.exe', text), text)
        # The add-on git answers the first ones; a new project, a game with him and a message of his are no playtest and no last answer.
        for app, text in (('code.exe', 'What changed?'), ('code.exe', 'What did I change?'), ('code.exe', 'Show me my changes'),
                          ('godot.exe', 'Start a new game project'), ('godot.exe', 'Play a game with me'), ('explorer.exe', 'Read my last message')):
            self.assertIsNone(daywords.classify(app, text), text)
        for text in ('Undo the most recent change you made and delete the file', 'Copy the top code snippet and run it',
                     'Tell my agents to ship it', 'Mute the mic in OBS', 'Unmute my microphone', 'Minimize everything except this',
                     'Save my work to a new file', 'Please publish the current file', 'Push this document', 'Go ahead and merge',
                     'Go ahead and pay', 'Close the drawing and save it', 'Reply with the first code sample'):
            self.assertFalse(self.ask(text), text)


if __name__ == '__main__':
    unittest.main()
