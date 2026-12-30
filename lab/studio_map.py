"""A persistent Lune edit session. Only synthetic Studio commands, no user assets."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading


def place(studio, **fixture):
    class Place(studio):
        def __init__(self):
            super().__init__()
            self.instances.append(dict(id='other', name='Rush (placeId 456)'))
            self.folder = tempfile.TemporaryDirectory()
            self.proc = subprocess.Popen([shutil.which('lune'), 'run', str(Path(__file__).with_suffix('.luau').resolve())],
                                         cwd=self.folder.name, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            self.limit = threading.Timer(40, self.proc.kill)
            self.limit.start()
            self.stats = []
            self.send(fixture)

        def close(self):
            self.limit.cancel()
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
            self.proc.stdout.close()
            self.folder.cleanup()

        def send(self, data):
            self.proc.stdin.write(json.dumps(data) + '\n')
            self.proc.stdin.flush()
            row = json.loads(self.proc.stdout.readline())
            self.history = row['history'] or []
            if 'stats' in row:
                self.stats.append(row['stats'])
            return row.get('result')

        def state(self):
            return self.send(dict(state=True))

        def ask(self, method, params, wait, check):
            if params['name'] != 'execute_luau':
                return super().ask(method, params, wait, check)
            check()
            args = params['arguments']
            assert args['studio_id'] == 'studio-1' and args['datamodel_type'] == 'Edit'
            self.calls.append('execute_luau')
            text = self.send(dict(code=args['code']))
            if text.startswith('ERROR '):
                raise RuntimeError(text)
            return dict(content=[dict(type='text', text=text)])

    return Place()
