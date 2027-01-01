"""A local preview, with only the browser transport and the agent replaced."""
from here import ROOT
import asyncio
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Row
from unittest.mock import patch

sys.path.insert(0, ROOT)
import pc
import playtest
import webspot


class WebspotURLs(unittest.TestCase):
    def log_error(self, text, url):
        entry = {'level': 'error', 'text': text, 'url': url}
        return webspot.error({'method': 'Log.entryAdded', 'params': {'entry': entry}})

    def test_null_log_url(self):
        self.assertEqual(self.log_error('boom', None), 'boom ')

    def test_malformed_log_url(self):
        self.assertEqual(self.log_error('boom', 'http://[::1'), 'boom ')

    def test_log_url_keeps_path(self):
        self.assertEqual(self.log_error('404', 'http://127.0.0.1:3000/app.js'), '404 /app.js')

    def test_malformed_script_url(self):
        item = {'stack': 'at f (http://[::1:10:5)', 'file': ''}
        self.assertIsNone(asyncio.run(webspot.dev_location(None, item, 'http://127.0.0.1:3000/')))

    def test_malformed_page_url(self):
        item = {'stack': 'at f (http://127.0.0.1:3000/app.js:10:5)', 'file': ''}
        self.assertIsNone(asyncio.run(webspot.dev_location(None, item, 'http://[::1')))


class Preview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'project'
        self.root.mkdir()
        self.file = self.root / 'Pass.jsx'
        self.file.write_bytes(b'export default function Pass(){\r\n  return <button className="join">Join now</button>\r\n}\r\n')
        (self.root / 'Other.vue').write_text('<template><button class="plain">Join now</button></template>')
        self.page = Row(app='chrome.exe', title='Pass', at={'window_id': 7}, url='http://localhost:3000/', text='Join now')
        self.page.read = lambda: self.page
        self.cards = []
        self.host = Row(data=Path(tmp.name), order='This button should say Start free.', addons={},
                        desktop=Row(shy=lambda hwnd: False, known=lambda hwnd: self.page),
                        approve=lambda *a, **kw: self.cards.append(kw['many']) or False)
        self.loop = playtest.Playtest(self.host)
        self.loop.find = lambda w, h, t, url: playtest.Place(str(self.root), 'web', h, url=url) if playtest.LOCAL.match(url) else None
        self.loop.terminals = lambda: []
        self.loop.choose = lambda j, s: setattr(j, 'who', 'codex')
        self.item = dict(tag='button', classes=['join'], text='Join now', id='', component='Pass', file='', selector='button.join',
                         styles={'fontSize': '16px'}, rect=[8, 8, 120, 48], errors=['404 /stock'], viewport=[390, 844])
        env = patch.dict(os.environ, TERPPILOT_PREVIEW_PORT='9222')
        env.start()
        self.addCleanup(env.stop)

    def test_routes(self):
        for text in ('this button should say start free', 'move that below the picture', 'this looks ugly on a phone'):
            self.assertEqual((self.loop.quick(text, self.page) or {}).get('act'), 'fix', text)
        for text in ('why is this list empty', 'which component renders this button'):
            self.assertEqual((self.loop.quick(text, self.page) or {}).get('act'), 'inspect')
        for text in ('turn that up', 'move this to the left monitor', 'put this window on the right', 'make this text message shorter', 'give this link to Sam', 'add this title to my watch list', 'move the card game to Friday',
                     'put the lamp to the right of the couch', 'I need that in red for the party', 'rename that photo to beach', 'where is that link I sent you', 'why is that card declined', 'that looks ugly on you', 'put the card under the vase', 'fix this mess'):
            self.assertIsNone(self.loop.quick(text, self.page), text)
        self.page.url = 'https://example.org/'
        self.assertIsNone(self.loop.quick('move that below the picture', self.page))
        self.assertIsNone(self.loop.quick('back', self.page))

    def test_refusal(self):
        import pointfix
        with patch.object(pointfix, 'capture', return_value=self.item):
            with self.assertRaises(pc.Declined):
                self.loop.mend({}, self.page)
        self.assertEqual(len(self.cards), 1)
        self.assertIn('Pass.jsx:2', str(self.cards))
        self.assertIn('404 /stock', str(self.cards))
        self.assertIn('Join now', self.file.read_text())
        self.assertIsNone(self.loop.job)
        self.assertFalse(list(self.loop.home.glob('job-*')))

    def test_ambiguous(self):
        import pointfix
        self.item.update(file='../../outside.jsx', component='')
        (self.root / 'Other.jsx').write_bytes(self.file.read_bytes())
        self.assertRaises(pc.Trouble, pointfix.source, self.root, self.item)

    def test_order_is_not_a_model_suggestion(self):
        import pointfix
        self.host.order = ''
        with patch.object(pointfix, 'capture', return_value=self.item):
            self.assertRaises(pc.Trouble, self.loop.mend, {'text': 'make this button bigger'}, self.page)
        self.assertFalse(self.cards)

    def test_hosted_preview_is_explicit(self):
        import pointfix
        with patch.dict(os.environ, TERPPILOT_PREVIEW_ORIGIN='https://demo.example', TERPPILOT_PREVIEW_FOLDER=str(self.root)):
            with patch.object(playtest, 'away', return_value=False):
                (self.root / 'index.html').write_text('<main>Hi</main>')
                self.assertEqual(pointfix.preview('https://demo.example/path'), str(self.root))
                self.assertFalse(pointfix.preview('https://demo.example.evil/path'))
                self.assertFalse(pointfix.preview('http://demo.example/path'))

    def test_source_map_breaks_tie(self):
        import pointfix
        from webspot import mapped
        self.file.write_text('<button className="join">Join now</button>\n<button className="join">Join now</button>')
        self.assertRaises(pc.Trouble, pointfix.source, self.root, self.item)
        file, line = mapped(dict(sources=['Pass.jsx'], mappings='AAAA;AAAA,KACA'), 2, 6)
        self.item.update(file=file, line=line)
        self.assertEqual(pointfix.source(self.root, self.item), ('Pass.jsx', 2))

    def poll_change(self, png, interrupt=None):
        import pointfix
        job = playtest.Job(self.loop.home, self.loop.front(self.page), self.host.order)
        job.own.mkdir(parents=True, exist_ok=True)
        job.pic, job.after = job.own / 'before.png', job.own / 'old.png'
        job.pic.write_bytes(b'before')
        job.after.write_bytes(b'old')
        job.point = dict(self.item, tab='preview')
        changed = dict(job.point, text='Start free')
        polls = iter(((job.point, b'A'), (changed, png)))

        def capture(*args, picture, **kwargs):
            item, image = next(polls)
            if image:
                picture.write_bytes(image)
            if item is changed and interrupt:
                interrupt(job)
            return item

        with patch.object(pointfix, 'capture', capture), patch.object(job.gone, 'wait', return_value=False):
            return job, pointfix.changed(self.loop, job)

    def test_no_picture_of_the_change(self):
        job, said = self.poll_change(None)
        self.assertIsNone(job.after)
        self.assertFalse((job.own / 'after.png').exists())
        self.assertIn('Join now → Start free', said)
        self.assertIn('Say back to undo', said)
        self.assertNotIn('before and after', said)

    def test_after_is_from_the_changed_poll(self):
        job, said = self.poll_change(b'B')
        self.assertEqual(job.after.read_bytes(), b'B')
        self.assertIn('before and after', said)

    def test_cancel_during_capture(self):
        job, said = self.poll_change(b'B', lambda job: job.gone.set())
        self.assertIsNone(job.after)
        self.assertFalse((job.own / 'after.png').exists())
        self.assertNotIn('before and after', said)

    def test_timeout_during_capture(self):
        import pointfix
        with patch.object(pointfix, 'time') as clock:
            clock.monotonic.return_value = 0
            def expire(job):
                clock.monotonic.return_value = 6
            job, said = self.poll_change(b'B', expire)
        self.assertIsNone(job.after)
        self.assertFalse((job.own / 'after.png').exists())
        self.assertNotIn('before and after', said)

    def test_comparison_preserves_size_change(self):
        from PIL import Image
        place = self.loop.front(self.page)
        job = playtest.Job(self.loop.home, place, 'make this button bigger')
        job.own.mkdir(parents=True, exist_ok=True)
        job.pic, job.after, job.point = job.own / 'a.png', job.own / 'b.png', self.item
        Image.new('RGB', (120, 40), 'red').save(job.pic)
        Image.new('RGB', (240, 80), 'red').save(job.after)
        self.loop.job, self.loop.jobs = job, [job]
        shown = []
        self.loop.show = shown.append
        self.loop.pictures()
        with Image.open(shown[0]) as pair:
            self.assertEqual(sum(n for n, rgb in pair.getcolors(1000) if rgb == (255, 0, 0)), 120*40 + 240*80)

    def test_back(self):
        place = self.loop.front(self.page)
        job = playtest.Job(self.loop.home, place, 'make this button bigger')
        job.state, job.ended, job.point = 'done', time.time(), self.item
        job.before = Row(left={'Pass.jsx': 'changed'}, undone=False)
        self.loop.job, self.loop.jobs = job, [job]
        self.assertEqual((self.loop.quick('back', self.page) or {}).get('act'), 'back')
        self.page.url += 'other'
        self.assertIsNone(self.loop.quick('back', self.page))
        self.page.url = place.url
        self.loop.noted('scroll down', {})
        self.assertIsNone(self.loop.quick('back', self.page))
        job.point_back = True
        job.ended -= 300
        self.assertIsNone(self.loop.quick('back', self.page))


if __name__ == '__main__':
    unittest.main()
