"""Run the Studio commands against the synthetic place in studio_liveops.luau."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


def place(studio):
    class Place(studio):
        def __init__(self):
            super().__init__()
            self.instances.append(dict(id='second', name='Forest Arena (placeId 456)'))
            self.output = 'Ready'
            self.edits, self.reads, self.plays, self.options = {}, set(), [], {}
            self.token = None

        def execute(self, **fields):
            data = dict(edits=self.edits, history=self.history, token=self.token, playing=self.playing, **self.options, **fields)
            with tempfile.TemporaryDirectory() as tmp:
                result = subprocess.run([shutil.which('lune'), 'run', str(Path(__file__).resolve().with_suffix('.luau'))],
                                        cwd=tmp, input=json.dumps(data) + '\n', text=True, stdout=subprocess.PIPE, check=True, timeout=20)
            return json.loads(result.stdout)

        def ask(self, method, params, wait, check):
            check()
            name, args = params['name'], params['arguments']
            if name == 'start_stop_play' and args['is_start']:
                self.plays.append(self.execute()['run'])
                self.output = 'Running'
            if name != 'execute_luau':
                return super().ask(method, params, wait, check)
            assert args['studio_id'] == 'studio-1' and (args['datamodel_type'] != 'Edit') == self.playing
            self.calls.append(name)
            row = self.execute(code=args['code'], model=args['datamodel_type'])
            self.reads.update(row['reads'])
            self.edits, self.history = row['edits'] or {}, row['history'] or []
            if not self.token and row.get('token'):
                self.token, self.playing = row['token'], True
                self.plays.append(self.execute()['run'])
            if row['log'] and not self.options.get('silent'):
                self.output += '\n' + '\n'.join(row['log'])
            return dict(content=[dict(type='text', text=row['result'])])

    return Place()
