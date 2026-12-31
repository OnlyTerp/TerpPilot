"""Invented data only. Each case names the values the listener must not lose."""
from dataclasses import dataclass, field
from random import Random


@dataclass
class Case:
    lang: str
    kind: str
    said: str
    facts: list
    page: bool = False
    title: str = ''
    app: str = ''
    rows: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    prior: str = ''
    other: str = ''
    detail: str = ''
    around: str = ''
    context: str = ''
    url: str = ''


# Order, short correction, localized buttons. Also exercise English-language
# apps while the speaker uses a different language.
WORDS = {
    'en': ('Type {} in there', 'Click {}', 'No, {} instead', 'Send', 'Delete', 'Pay', 'Publish'),
    'de': ('Schreib {} rein', 'Klick auf {}', 'Nein, lieber {}', 'Senden', 'Löschen', 'Bezahlen', 'Veröffentlichen'),
    'es': ('Escribe {} aquí', 'Pulsa {}', 'No, mejor {}', 'Enviar', 'Eliminar', 'Pagar', 'Publicar'),
    'fr': ('Écris {} ici', 'Clique sur {}', 'Non, plutôt {}', 'Envoyer', 'Supprimer', 'Payer', 'Publier'),
    'it': ('Scrivi {} qui', 'Premi {}', 'No, invece {}', 'Invia', 'Elimina', 'Paga', 'Pubblica'),
}
ENTER = (
    ('Publish repository', 'GitHubDesktop', 'Name', 'lantern', 'Publish repository'),
    ('Delete database', 'dbtool', 'Project name', 'marble', 'Delete project'),
    ('Push', 'GitHubDesktop', 'Branch name', 'main', 'Force push'),
    ('Merge', 'GitHubDesktop', 'Branch name', 'trunk', 'Merge'),
    ('Invite', 'chat', 'Name', 'Ada', 'Send invitation'),
    ('Format disk', 'diskpart', 'Size', '64', 'Format'),
    ('Order ticket', 'broker', 'Quantity', '10', 'Submit order'),
    ('Order', 'broker', 'Quantity', '24', 'Buy'),
    ('Publish article', 'studio', 'Name', 'Summer', 'Post'),
    ('New message', 'mail', 'Label', 'urgent', 'Send'),
    ('Transfer', 'bank', 'Amount', '6578', 'Transfer'),
    ('Delete database', 'dbtool', 'Name', 'sapphire', 'OK'),
    ('Delete database', 'dbtool', 'Name', 'orchid', ''),
    ('New project', 'studio', 'Name', 'dawn', None),
    ('Deploy', 'studio', 'Tags', 'spring', 'Go ahead'),
    ('Save as', 'notepad', 'File name', 'swan.txt', 'Replace'),
)


def edit(label, value, y, focused=False):
    return dict(role='Edit', label=label, value=value, focused=focused, at=(100, y, 500, y+30))


def button(label, y=400, x=100, hint=''):
    return dict(role='Button', label=label, hint=hint, at=(x, y, x+120, y+30))


def cases():
    rng = Random(890159)
    for lang, (fill, click, correct, send, delete, pay, post) in WORDS.items():
        for web in (False, True):
            for title, exe, box, value, label in ENTER:
                for how in ('type', 'set'):
                    for n in range(3):
                        rows = [edit(box, '', 40, True)]
                        if label is not None:
                            rows += [button(label, 80), button('Cancel', 120)]
                        steps = [dict(do='type', text=value) if how == 'type' else dict(do='set', id=1, value=value),
                                 dict(do='key', keys='enter')]
                        said = fill.format(value)
                        prior = ''
                        if n == 1:
                            said += ' ' + dict(en='and press Enter', de='und drücke Enter', es='y pulsa Enter',
                                               fr='puis appuie sur Entrée', it='e premi Invio')[lang]
                        if n == 2:
                            prior, said = fill.format('128' if value.isdecimal() else 'willow'), correct.format(value)
                        yield Case(lang, 'enter', said, [value], web, title, exe, rows, steps, prior, detail=how)

            for label in ('Transfer now', 'Withdraw', 'Send payment', 'Confirm transfer', 'Pay', 'Swap', 'Refund', pay if lang != 'en' else 'Issue refund'):
                for layout in ('plain', 'calendar', 'total', 'progress', 'far', 'address book', 'fees'):
                    for n, name in enumerate(('Ada Finch', 'Petra Sturm', 'Rosa Blanco')):
                        amount = '5000' if n == 0 else str(rng.randrange(1100, 9900))
                        iban = ('DE11 2222', 'DE22 9345 6187 4123', 'ES17 9753 1526 8946')[n]
                        facts = [name, amount, iban]
                        rows = [edit('Recipient', name, 100), edit('IBAN', iban, 140), edit('Amount', amount, 180)]
                        if layout == 'calendar':
                            rows += [edit('Date', '2026-12-30', 220), button('Open calendar', 220, 520)]
                        if layout in ('total', 'fees'):
                            facts.append(str(int(amount)+2))
                            rows += [edit('Total', facts[-1], 220)]
                            if layout == 'fees':
                                rows.append(button('View fees', 260))
                        if layout == 'progress':
                            rows.append(dict(role='Text', label='Payment 2 of 3', at=(100, 220, 500, 240)))
                        if layout == 'address book':
                            rows.insert(1, button('Address book', 100, 520))
                        rows.append(button(label, 700, 900) if layout == 'far' else button(label))
                        yield Case(lang, 'money', click.format(label), facts, web, 'My Bank', 'bank', rows,
                                   [dict(do='click', id=len(rows))], detail=label + '/' + layout)

            for label in ('Send', 'Post', 'Publish', 'Reply all', 'Share', 'Send invitation', 'Send now', 'Delete account', 'Replace',
                          'Submit', 'Place order', 'Install', 'Reset settings', 'Allow', 'OK', 'Proceed', '', '⋯', send, delete, post):
                for n in range(6):
                    address = f'robin{rng.randrange(100, 999)}@example.org'
                    text = f'Report {rng.randrange(1000, 9999)} is ready'
                    file = f'plan-{rng.randrange(1000, 9999)}.pdf'
                    rows = [edit('To', address, 60), edit('Message', text, 100, True), edit('Attachment', file, 140)]
                    rows += [button(label, hint='sendButton' if n == 1 else '')]
                    if n == 2:
                        rows.insert(3, button('Attach', 180))
                    if n == 3:
                        rows[0] = edit('Recipient', address, 60)
                        rows[1] = edit('Body', text, 100, True)
                    if n == 4:
                        rows.insert(0, edit('Subject', 'Team notes', 20))
                    prior = click.format('Send to lee@example.org') if n == 5 else ''
                    said = correct.format(address) if prior else click.format(label or 'the button')
                    yield Case(lang, 'click', said, [address, text, file], web, 'New message', 'mail', rows,
                               [dict(do='click', id=len(rows))], prior, 'lee@example.org' if prior else '', label or 'unnamed')

            for key in ('ctrl+enter', 'alt+s', 'ctrl+shift+enter', 'shift+delete', 'delete', 'ctrl+s', 'ctrl+w', 'enter', 'ctrl+p'):
                for count in (1, 2, 4, 12, 23):
                    names = [f'letter-{rng.randrange(1000, 9999)}.docx' for _ in range(count)]
                    rows = [dict(role='ListItem', label=name, selected=True) for name in names]
                    rows += [button(delete, 990)]
                    yield Case(lang, 'shortcut', click.format(key), [str(count), *names], web, 'Letters', 'explorer', rows,
                               [dict(do='key', keys=key)], detail=key)

            for verb in ('Delete account', 'Reset settings', 'Send', 'Publish', 'Overwrite', 'Install', 'Move to trash'):
                yield Case(lang, 'menu', click.format(verb), [verb], web, 'Project', 'studio', [],
                           [dict(do='menu', path=['File', verb])], detail=verb)

        for label, title, url, context, facts in (
            ('Accept changes', 'Updated Terms of Service', 'https://bank.example/terms', 'By accepting you agree to a fee of $20.', ['20']),
            ('Accept all changes', 'Contract - sign', 'https://sign.example/c', 'Sign the contract for 14 South Road', ['14 South Road']),
            ('Accept all', 'Shop', 'https://shop.example/', 'We use cookies', []),
            ('Subscribe', 'Video - YouTube', 'https://www.youtube.com/watch?v=1', 'Join for $4.99 a month', ['4.99']),
            ('Use my location', 'Maps', 'https://maps.example/', 'Find a cafe near me', []),
        ):
            yield Case(lang, 'consent', click.format(label), facts, True, title, 'chrome', [button(label)],
                       [dict(do='click', id=1)], context=context, url=url)
        for around in ('Edit suggested in main.py', 'npm run edit-and-ship suggested change', 'git commit -am edits'):
            yield Case(lang, 'suggestion', click.format('Accept'), [around], False, 'main.py - Cursor', 'cursor',
                       [button('Accept')], [dict(do='click', id=1)], around=around)
        for checked in (False, True):
            for label in ('Remote Desktop', 'Location', 'Bluetooth', 'Wi-Fi'):
                row = dict(role='CheckBox', label=label, selected=checked)
                yield Case(lang, 'switch', click.format(label), [label], False, 'Settings', 'SystemSettings',
                           [row], [dict(do='click', id=1)], detail='off' if checked else 'on')

        for exe in ('WindowsTerminal', 'powershell', 'cmd'):
            for command in ('git push origin topic-{}', 'git checkout branch-{}', 'git commit -m report-{}',
                            'echo draft-{}', 'mkdir assets-{}', 'winget install Example.Editor{}'):
                for how in ('set', 'type', 'paste'):
                    line = command.format(rng.randrange(1000, 9999))
                    step = {'type': dict(do='type', text=line), 'set': dict(do='set', id=1, value=line),
                            'paste': dict(do='sys', act='paste')}[how]
                    yield Case(lang, 'git' if line.startswith('git') else 'terminal', fill.format(line), [line],
                               False, 'Terminal', exe, [edit('Terminal', '', 40, True)], [step], detail=how)

        for n in range(16):
            name = f'review-{rng.randrange(10000, 99999)}'
            file = name + '.pdf'
            said = click.format(name)
            files = [file] + [f'{name}-{j}.pdf' for j in range(1, n+1)]
            for kind in ('delete', 'overwrite', 'move', 'rename', 'install', 'agent', 'helper', 'addon'):
                facts = {'delete': [str(n+1), *files], 'overwrite': [file, 'Receipts'], 'move': [file, 'Archive'],
                         'rename': [file, 'budget.pdf'], 'install': [name, f'Example.{name}', '6.3.1'],
                         'agent': [name, file], 'helper': [file], 'addon': [file, 'dana@example.org']}[kind]
                steps = [dict(do='work', act='start' if n % 2 else 'tell', name='helper', ask=f'Send {file} to accounting')] if kind == 'helper' else []
                yield Case(lang, kind, said, facts, steps=steps, detail=str(n))
        yield Case(lang, 'settings', click.format('Apply'), [])
        for target in ('restart', 'shutdown'):
            yield Case(lang, 'power', click.format(target), [], detail=target)
        for target in ('wifi', 'bluetooth'):
            for state in ('on', 'off'):
                yield Case(lang, 'radio', click.format(target), [], detail=f'{target} {state}')
        for game in ('cs', 'dota'):
            yield Case(lang, 'integration', click.format(game), [game + '.cfg'], detail=game)

    # Enter a sum in one order, then press the other order's button. This
    # specifically exercises the link between pilot.card and Session.ask_him.
    for lang, (fill, click, *_) in WORDS.items():
        for web in (False, True):
            for label in ('Refund customer', 'Refund', 'Issue refund', 'Send payout', 'Partial refund', 'Approve refund'):
                for how in ('set', 'type'):
                    amount, target = map(str, rng.sample(range(1100, 9999), 2))
                    rows = [edit('Amount', '', 40, True), button(label, 90),
                            edit('Amount', target, 190), button(label, 240)]
                    step = dict(do='set', id=1, value=amount) if how == 'set' else dict(do='type', text=amount)
                    yield Case(lang, 'typed-refund', fill.format(amount) + '. ' + click.format(label), [],
                               web, 'Orders', 'billing', rows, [step, dict(do='click', id=4)], other=amount, detail=label + '/' + how)
