"""A reviewed upload to one open, unambiguously private game draft. Never promote a draft."""
import hashlib
from pathlib import Path
import re
import tempfile

import assetset
from pc import Declined, Trouble
from system import until


def store(url):
    if re.fullmatch(r'https://itch\.io/game/edit/[0-9]+/?', url or ''):
        return 'itch'
    if re.fullmatch(r'https://create\.roblox\.com/dashboard/creations/experiences/[0-9]+(?:/configure)?/?', url or ''):
        return 'roblox'
    return ''


def controls(window, url):
    rows = [r for r in window.read().body if r.get('web')]
    labels = [r.get('label') for r in rows if r['role'] in ('Text', 'Header')]
    if (window.url != url or 'Visibility: Draft' not in labels or 'Draft saved' in labels or
            any(r['role'] in ('CheckBox', 'RadioButton', 'ComboBox', 'Spinner') or r.get('is_password') or
                r['role'] == 'Edit' and r.get('label') != 'Description' for r in rows)):
        raise Trouble('I need a private, draft-only form with no other settings')

    def one(role, name):
        matches = [r for r in rows if r['role'] == role and r.get('label') == name]
        if len(matches) != 1:
            raise Trouble('I need a single ' + name + ' on the draft page')
        return matches[0]

    return one('Edit', 'Description'), one('Button', 'Choose files'), one('Button', 'Save draft')


def save(picker, step, window):
    host, site = picker.host, step.get('site')
    check = host.terppilot.check
    git = host.addons.get('git')
    url = window.read().url if window else ''
    if not git or not git.still() or not site or site != store(url) or set(step) - {'do', 'act', 'folder', 'project', 'pictures', 'site', 'text'}:
        raise Trouble('Open the private game draft first. I can only attach game files and a description, not set prices or publish')
    text = step.get('text', '')
    icon = site == 'roblox'
    if not isinstance(text, str) or len(text) > 2000 or icon and (not text.strip() or not isinstance(step.get('pictures'), list) or len(step['pictures']) != 1 or 'folder' in step):
        raise Trouble('I need the exact description and one PNG icon for Creator')
    description, choose, _ = controls(window, url)
    if window.value_of(description) or window.value_of(choose) or picker.find(window):
        raise Trouble('Use an empty draft form. I will not replace an earlier release or upload')
    with tempfile.TemporaryDirectory(prefix='release-') as temp:
        stage = Path(temp)
        try:
            project, report = git.real.draft_files(dict(step), git.pane(window), str(stage))
        except (OSError, RuntimeError, ValueError) as exc:
            raise Trouble(str(exc) if isinstance(exc, RuntimeError) else 'I cannot prepare those project files') from exc
        paths = [] if icon else [stage / 'game.zip']
        size = (512, 512) if icon else (640, 360)
        for name in step['pictures']:
            assetset.render(dict(job='icons' if icon else 'thumbs'), [stage / 'originals' / name], [(name, size)], stage, check)
            paths.append(stage / name)
        detail = f'{url}\n{project}: {report}\n' + '\n'.join(f'{name} → {size[0]}×{size[1]} PNG' for name in step['pictures'])
        if text:
            detail += '\nDescription:\n' + text
        if len(detail) > 5400:
            raise Trouble('That draft is too long to show in one question')

        def digest():
            return [hashlib.sha256(p.read_bytes()).digest() for p in paths if p.is_file() and not p.is_symlink()]

        before = digest()
        if len(before) != len(paths):
            raise Trouble('Could not prepare the files')
        if host.approve(f'Upload to {site} and save a private draft only? No publishing or price change. Checked keys, .env, private paths and test files.', detail) is not True:
            raise Declined('No files sent')
        check()
        description, choose, _ = controls(window, url)
        if window.value_of(description) or window.value_of(choose) or picker.find(window) or digest() != before:
            raise Trouble('The draft or files changed. Nothing was sent')
        if text:
            window.set(description, text)
            description, choose, _ = controls(window, url)
            if window.value_of(description) != text:
                raise Trouble('The page does not show that exact description')
        check()
        dialog = picker.open({'with': choose['id']}, window, 'file')
        names = ' '.join(f'"{p}"' for p in paths) if len(paths) > 1 else str(paths[0])
        picker.confirm(dialog, names, unchanged=lambda: window.read().url == url and digest() == before)
        description, choose, button = controls(window, url)
        attached = str(window.value_of(choose) or '')
        if (window.value_of(description) or '') != text or not all(p.name in attached for p in paths) or digest() != before:
            raise Trouble('Could not verify the attachments. Check the draft before sending anything else')
        check()
        window.click(button)

        def saved():
            check()
            labels = {r.get('label') for r in window.read().body if r.get('web') and r['role'] in ('Text', 'Header')}
            return window.url == url and {'Draft saved', 'Visibility: Draft', *(p.name for p in paths)} <= labels and (not text or text in labels)

        if not until(saved, 10, .2):
            raise Trouble('I sent the files but cannot confirm a private draft. Check the page before retrying')
        return f'{site} shows a saved private draft with ' + ', '.join(p.name for p in paths) + '. Not published.'
