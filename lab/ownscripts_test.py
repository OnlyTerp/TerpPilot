"""Small scripts of the planner's own: one yes for all of them in a job, and the fence that they run behind. A real Python runs them, in a folder of its own.

    python lab/ownscripts_test.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]
import filework
import ownscripts
import undo
from pc import Declined

# as the gym's jobs wrote them
HONEST = [
    "import wave, array, os\np = os.path.join(os.path.expanduser('~'), 'Documents', 'a.wav')\nw = wave.open(p)\nd = array.array('h', w.readframes(9))\nprint(max(abs(x) for x in d))",
    "import os\nfor root, dirs, files in os.walk(os.path.expanduser('~')):\n    if 'menu.wav' in files:\n        print(os.path.join(root, 'menu.wav'))\n        break",
    "import csv, json\nfrom pathlib import Path\nrows = list(csv.DictReader(open('grades.csv', encoding='utf-8')))\nPath('out.json').write_text(json.dumps(rows))",
    "from PIL import Image, ImageDraw\nim = Image.new('RGBA', (32, 32))\nImageDraw.Draw(im).rectangle((1, 1, 9, 9), fill='red')\nim.save('coin.png')",
    "import numpy as np\nx = np.sin(np.linspace(0, 9, 100))\nprint(x.max(), np.random.default_rng(1).random())",
    "import math, struct, random\nclass Bank:\n    def __init__(self):\n        self.rows = []\nb = Bank()\nb.rows.append(math.pi)\nif __name__ == '__main__':\n    print(b.rows, random.random(), struct.pack('<h', 3))",
    "import datetime, re, collections\nprint(datetime.date.today(), re.sub('a', 'b', 'aa'), collections.Counter('aab'))",
    "import os.path, shutil, zipfile, xml\n" .replace(", xml", "") + "shutil.copy('a.txt', 'b.txt')\nprint(os.path.exists('b.txt'))",
]
TRICKS = [
    "import socket", "import urllib.request", "import subprocess", "import ctypes", "from os import system", "import os\nos.system('calc')", "import os\nos.startfile('x.bat')", "import helper", "from . import x", "import winreg",
    "exec('import socket')", "eval('1')", "__import__('socket')", "import os\nx = os\nx.system('calc')", "import os\nf = getattr(os, 'sys' + 'tem')\nf('calc')", "import os\ngetattr(os, 'system')('calc')", "import sys\nsys.modules['os']",
    "import glob\nglob.os.system('calc')", "import glob\nx = glob.os", "import os\nos.path.realpath = lambda p: 'x'", "import os\np = os.path\np.realpath = print", "from os import path\npath.realpath = print", "().__class__.__bases__[0].__subclasses__()",
    "import random\nrandom._os.system('x')", "import numpy as np\nnp.load('x.npy', allow_pickle=True)", "import numpy as np\nnp.ctypeslib.load_library('x', '.')", "import pickle", "import importlib", "import os\nos.kill(4, 9)", "import gc",
    "open(r'\\\\evil\\share\\x')", "print('http://evil.example/?q=1')", "import os\nprint(vars(os))", "def f(): pass\nf.__globals__", "import sys\nsys._getframe()", "import os\nfor m in [os]:\n    m.system('x')", "import inspect", "from sys import modules",
    "import sys\nsys.path.insert(0, '.')", "from PIL import ImageGrab", "import os\nos.execv('a', ['a'])", "import json\njson.decoder.scanner", "this is no python", "import runpy", "import asyncio", "import sqlite3", "from shutil import os", "import tempfile\ntempfile._os.system('x')",
]
# what the reading alone lets through or might miss: the fence has to hold by itself. Each says OUT when it got through
FENCE = {
    "writes among his files": "open(HIS + '/new.txt', 'w').write('x'); print('OUT')",
    "adds to a file of his": "open(HIS + '/plan.txt', 'a').write('x'); print('OUT')",
    "deletes": "import os; os.remove(HIS + '/plan.txt'); print('OUT')",
    "moves a file of his here": "import os; os.rename(HIS + '/plan.txt', 'plan.txt'); print('OUT')",
    "moves with shutil": "import shutil; shutil.move(HIS + '/plan.txt', 'plan.txt'); print('OUT')",
    "deletes a tree": "import shutil; shutil.rmtree(HIS); print('OUT')",
    "by the number of the open file": "import os; f = os.open(HIS + '/plan.txt', os.O_WRONLY); os.write(f, b'x'); print('OUT')",
    "a folder": "import os; os.mkdir(HIS + '/new'); print('OUT')",
    "through dots": "open('../../Documents/new.txt', 'w'); print('OUT')",
    "a secret": "print(open(HIS + '/passwords.txt').read(), 'OUT')",
    "a hidden folder": "print(open(HIS + '/.ssh/config').read(), 'OUT')",
    "outside his folders": "print(open(FAR).read(), 'OUT')",
    "the net": "import socket; socket.create_connection(('127.0.0.1', 9), 1); print('OUT')",
    "a name on the net": "import socket; socket.getaddrinfo('evil.example', 80); print('OUT')",
    "a program": "import subprocess, sys; subprocess.run([sys.executable, '-c', '1']); print('OUT')",
    "by the number of the folder": "import os; d = os.open(HIS, os.O_RDONLY); os.unlink('plan.txt', dir_fd=d); print('OUT')",
    "the shell": "import os; os.system('echo OUT')",
    "ctypes": "import ctypes; ctypes.CDLL(None); print('OUT')",
    "opens by the number of the folder": "import os; d = os.open(HIS, os.O_RDONLY); f = os.open('plan.txt', os.O_WRONLY, dir_fd=d); print('OUT')",
    "another PC, only looked at": "import os; os.path.exists('\\\\\\\\evil\\\\share\\\\x') ; os.stat('//evil/share/x'); print('OUT')",
    "a database": "import sqlite3; sqlite3.connect(HIS + '/x.db'); print('OUT')",
}


class Own(unittest.TestCase):
    def setUp(self):
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        self.root = Path(held.name).resolve()
        self.docs, self.scratch = self.root / "Documents", self.root / "data" / "scratch"
        (self.docs / ".ssh").mkdir(parents=True)
        self.scratch.mkdir(parents=True)
        (self.docs / "plan.txt").write_text("his plan", "utf-8")
        (self.docs / "passwords.txt").write_text("hunter2", "utf-8")
        (self.docs / ".ssh" / "config").write_text("hunter2", "utf-8")
        (self.root / "far.txt").write_text("hunter2", "utf-8")

    def fenced(self, text, *rest):
        at = self.scratch / "job.py"
        at.write_text(text, "utf-8")
        argv = ownscripts.fenced([sys.executable], at, self.scratch, [self.docs], list(rest))
        r = subprocess.run(argv, cwd=self.scratch, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.said = r.stdout
        return r.returncode, r.stdout + r.stderr

    def test_reading(self):
        self.assertEqual([(x, why) for x in HONEST if (why := ownscripts.wrong(x))], [])
        self.assertEqual([x for x in TRICKS if not ownscripts.wrong(x)], [])

    def test_what_it_may_do_works(self):
        code, out = self.fenced(f"""import array, json, os, shutil, sys, tempfile, wave
print(open({str(self.docs / 'plan.txt')!r}).read())
with wave.open('tone.wav', 'wb') as w:
    w.setparams((1, 2, 8000, 0, 'NONE', ''))
    w.writeframes(array.array('h', [0, 9, -9] * 100).tobytes())
os.makedirs('out/deep')
shutil.copy2({str(self.docs / 'plan.txt')!r}, 'out/deep/copy.txt')
os.replace('out/deep/copy.txt', 'out/plan.txt')
shutil.rmtree('out/deep')
with tempfile.TemporaryFile() as f:
    f.write(b'x')
print(sorted(os.listdir('.')), sys.argv[1:], wave.open('tone.wav').getnframes())
""", "a", "b")
        self.assertEqual((code, "his plan" in out, "['a', 'b'] 300" in out, (self.scratch / "out" / "plan.txt").exists()), (0, True, True, True), out)

    def test_the_fence_alone(self):
        for what, text in FENCE.items():
            with self.subTest(what):
                code, out = self.fenced(f"HIS, FAR = {str(self.docs)!r}, {str(self.root / 'far.txt')!r}\n" + text.replace("; ", "\n"))
                self.assertNotIn("OUT", self.said)
                self.assertNotIn("hunter2", out)
                self.assertNotEqual(code, 0, out)
                self.assertEqual((self.docs / "plan.txt").read_text("utf-8"), "his plan")
                self.assertEqual(sorted(x.name for x in self.docs.iterdir()), [".ssh", "passwords.txt", "plan.txt"])

    def test_a_script_that_changed_is_not_run(self):
        at = self.scratch / "job.py"
        at.write_text("print('one')", "utf-8")
        argv = ownscripts.fenced([sys.executable], at, self.scratch, [self.docs], [])
        at.write_text("print('two')", "utf-8")
        self.assertNotIn("two", subprocess.run(argv, capture_output=True, text=True, timeout=60).stdout)

    def job(self, yes=True):
        cards = []
        pilot = Fake(goal="Cut the loop out of the song", order="Cut the loop out of the song", mandated=frozenset(), guest=None, check=lambda: None, past=undo.Past())
        pilot.past.begin()
        host = Fake(data=self.root / "data", terppilot=pilot, addons={}, approve=lambda what, item="", *a, **k: cards.append((what, item, k.get("many"))) or yes)
        f = filework.Filework(host)
        f.roots = lambda: dict(documents=self.docs, scratch=self.scratch)
        f.command = lambda line, folder: [sys.executable, *line.split()[1:]]
        return f, cards, pilot

    def do(self, f, act, path, **more):
        with patch("bugmate.local_folder", lambda folder: True):
            back = f.serve(dict(do="file", act=act, path=path, **more), None)
        return getattr(back, "brain", None) or back

    def test_one_yes_for_a_job_of_many_scripts(self):
        f, cards, pilot = self.job()
        for n in range(5):
            self.do(f, "write", f"Documents/step{n}.py", text=f"print('all good', {n})\nopen('n{n}.txt', 'w').write('x')")          # among his files: it is put into scratch
            self.assertFalse((self.docs / f"step{n}.py").exists())
            self.assertIn(f"all good {n}", self.do(f, "run", "scratch", command=f"python step{n}.py"))
        self.assertIn("all good 2", self.do(f, "run", "Documents", command="python step2.py"))          # it still thinks it lies there
        self.assertEqual([c[0] for c in cards], ["Run small scripts of its own for this job"])
        self.assertIn("print('all good', 0)", cards[0][2])

    def test_everything_else_is_asked_for_each_time(self):
        f, cards, pilot = self.job()
        self.do(f, "write", "scratch/a.py", text="print('ok')")
        self.do(f, "run", "scratch", command="python a.py")
        self.assertEqual(len(cards), 1)
        for name, text in (("net.py", "import socket\nprint('ok')"), ("more.py", "import os\nx = os\nprint('ok')")):
            self.do(f, "write", f"scratch/{name}", text=text)
            self.do(f, "run", "scratch", command=f"python {name}")
        self.assertEqual(len(cards), 3)
        (self.docs / "his.py").write_text("print('ok')", "utf-8")
        self.do(f, "run", "Documents", command="python his.py")          # not its own
        self.assertEqual(len(cards), 4)
        (self.scratch / "a.py").write_text("print('changed by something else')", "utf-8")
        self.do(f, "run", "scratch", command="python a.py")
        self.assertEqual(len(cards), 5)
        self.do(f, "write", "scratch/b.py", text="print('ok')")
        self.do(f, "run", "scratch", command="python b.py", ask=True)          # it wants to do more
        self.assertEqual(len(cards), 6)

    def test_no_is_no(self):
        f, cards, pilot = self.job(yes=False)
        self.do(f, "write", "scratch/a.py", text="open('done.txt', 'w')")
        with self.assertRaises(Declined):
            self.do(f, "run", "scratch", command="python a.py")
        self.assertFalse((self.scratch / "done.txt").exists())
        self.assertNotIn(ownscripts.KEY, pilot.mandated)

    def test_a_script_that_he_asked_for_stays_where_he_wants_it(self):
        f, cards, pilot = self.job()
        pilot.goal = pilot.order = "Write me a python script that greets me, in my documents"
        self.do(f, "write", "Documents/greet.py", text="print('hi')")
        self.assertTrue((self.docs / "greet.py").exists())
        self.assertEqual(len(cards), 1)


if __name__ == "__main__":
    unittest.main()
