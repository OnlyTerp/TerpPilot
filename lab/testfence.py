"""One disposable profile per lab test, including its Python children.

The outside boundary is the disposable machine (testpc). Python's audit
hook catches mistakes inside it; it is not a sandbox for untrusted code.
"""
import atexit
import os
from pathlib import Path
import re
import sys
import tempfile

LAB = Path(__file__).resolve().parent
TOP = LAB.parent
ACTIVE = False
ORIGINAL = ()
# Do not pass through arbitrary variables: even apparently harmless names can
# hold a proxy URL with a password, a login socket, or another app's profile.
KEEP = set("""PATH PATHEXT COMSPEC SYSTEMROOT WINDIR SYSTEMDRIVE PROGRAMDATA PROGRAMFILES PROGRAMFILES(X86) PROGRAMW6432
COMMONPROGRAMFILES COMMONPROGRAMFILES(X86) COMMONPROGRAMW6432 ALLUSERSPROFILE PUBLIC COMPUTERNAME NUMBER_OF_PROCESSORS
PROCESSOR_ARCHITECTURE PROCESSOR_IDENTIFIER PROCESSOR_LEVEL PROCESSOR_REVISION OS LANG LC_ALL TZ TERM CI GITHUB_ACTIONS ACT
RUNNER_ENVIRONMENT RUNNER_OS GITHUB_SHA GITHUB_WORKSPACE PYTHONUTF8 PYTHONIOENCODING PYTHONUNBUFFERED PYTHONDONTWRITEBYTECODE
LAB_STUCK TERPPILOT_HERE TERPPILOT_BROWSER TERPPILOT_GUEST_INK ELSEWHERE_HOME ELSEWHERE_SAID""".split())
PRIVATE = "HOME USERPROFILE APPDATA LOCALAPPDATA ONEDRIVE ONEDRIVECOMMERCIAL ONEDRIVECONSUMER TERPPILOT_DATA TERPPILOT_SETUP XDG_CONFIG_HOME XDG_DATA_HOME CODEX_HOME CLAUDE_CONFIG_DIR AGY_HOME HERMES_HOME T3CODE_HOME AWS_SHARED_CREDENTIALS_FILE GOOGLE_APPLICATION_CREDENTIALS AZURE_CONFIG_DIR SSH_AUTH_SOCK".split()


def normal(path):
    return os.path.normcase(os.path.abspath(os.fsdecode(path))).removeprefix('\\\\?\\')


def private():
    paths = {normal(TOP / 'data'), normal(Path.home()), *ORIGINAL}
    if os.name == 'nt':
        # A test may be started with HOME overridden without changing the
        # Windows account's actual profile or Known Folder settings.
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 40, None, 0, buf) == 0 and buf.value:
            paths.add(normal(buf.value))
    paths.update(normal(os.environ[k]) for k in PRIVATE if os.environ.get(k) and os.path.isabs(os.environ[k]))
    return tuple(sorted(paths))


def inside(path, roots):
    return any(path == root or path.startswith(root + os.sep) for root in roots)


def environment(own, test, timeout=None):
    """Called before imports for a file, before Popen for check.py."""
    previous = private()
    env = {k: v for k, v in os.environ.items() if k.upper() in KEEP}
    home = own / 'home'
    shared = own / 'public'
    (shared / 'Desktop').mkdir(parents=True)
    roaming, local = home / 'AppData/Roaming', home / 'AppData/Local'
    for p in (roaming, local, *(home / n for n in ('Desktop', 'Documents', 'Downloads', 'Pictures', 'Videos', 'Music'))):
        p.mkdir(parents=True, exist_ok=True)
    env.update(HOME=str(home), USERPROFILE=str(home), HOMEDRIVE=home.drive, HOMEPATH=str(home)[len(home.drive):], USER='tester', USERNAME='tester',
               APPDATA=str(roaming), LOCALAPPDATA=str(local), PUBLIC=str(shared), TEMP=str(own), TMP=str(own), TMPDIR=str(own), RUNNER_TEMP=str(own),
               XDG_CONFIG_HOME=str(home / '.config'), XDG_DATA_HOME=str(home / '.local/share'), XDG_CACHE_HOME=str(home / '.cache'),
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=str(home / '.gitconfig'), GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never',
               PYTHONNOUSERSITE='1', PYTHON_KEYRING_BACKEND='keyring.backends.fail.Keyring',
               TERPPILOT_SETUP=str(own / 'none.toml'), TERPPILOT_DATA=str(own / 'data'), TERPPILOT_LAB=own.name)
    # A test that may work a window needs the driver. Only on a marked test machine, and for a file started by itself:
    # check.py's quiet tests never have it, and program() below still refuses it to all others.
    driver = Path(os.environ.get('LOCALAPPDATA') or 'none') / 'Programs/Cua'
    import testpc
    if os.name == 'nt' and not timeout and testpc.marked() and driver.is_dir():
        import _winapi
        (local / 'Programs').mkdir()
        _winapi.CreateJunction(str(driver), str(local / 'Programs/Cua'))
    # The same tests may hear: the speech model is files that anybody can fetch. Only that folder, for a token lies beside it, and nothing is fetched here.
    hub = os.environ.get('HF_HUB_CACHE') or os.environ.get('HF_HOME') and os.path.join(os.environ['HF_HOME'], 'hub')
    if hub and not timeout and testpc.marked() and not inside(normal(hub), previous):
        env.update(HF_HUB_CACHE=hub, HF_HUB_OFFLINE='1')
    env['PATH'] = os.pathsep.join(p for p in os.get_exec_path() if p and not inside(normal(p), previous))
    late = own / 'late'
    late.mkdir()
    stand = f'import sys\nsys.path.insert(0, {str(LAB / "elsewhere")!r})\nimport windows\n' if 'ELSEWHERE_HOME' in os.environ else ''          # lab/elsewhere.py: this file takes the place of its own, so it brings the stand-in along
    startup = (stand + f'import sys, os\nsys.path.insert(0, {str(LAB)!r})\ntry:\n    import testfence\n    sys.path.pop(0)\n'
               f'    testfence.install({str(own)!r}, {previous!r}, {test!r})\n'
               f'except BaseException as error:\n    print("FAIL {test}: could not install the test fence:", error, file=sys.stderr, flush=True)\n    os._exit(86)\n')
    if timeout:
        startup += f'import faulthandler\nfaulthandler.dump_traceback_later({max(timeout - 5, 1)})\n'
    (late / 'sitecustomize.py').write_text(startup, 'utf-8')
    env['PYTHONPATH'] = str(late)
    return env


def standalone():
    if ACTIVE:
        return
    run = tempfile.TemporaryDirectory(prefix='.check-', dir=TOP, ignore_cleanup_errors=True)
    atexit.register(run.cleanup)
    own, test, previous = Path(run.name), Path(sys.argv[0]).name, private()
    env = environment(own, test)
    os.environ.clear()
    os.environ.update(env)
    # A file may have been started from the caller's home. Relative names,
    # and the empty entry on a Python child's import path, must not use it.
    os.chdir(TOP)
    tempfile.tempdir = run.name
    install(run.name, previous, test)


# Offline cases exercise the application's actual connection failure paths.
# These particular lookups must fail *without* even sending a DNS packet.
OFFLINE = {
    'api.anthropic.com': {'pc_low', 'pc_net', 'first', 'oddpcs', 'pc_admin', 'soak', 'app'},
    'chatgpt.com': {'app', 'pc_low', 'meter', 'oddpcs', 'pc_admin'},
    'www.youtube.com': {'listen'}, 'example.com': {'settingsdeep'},
    'tower': {'doctor'}, 'bad': {'key'}, 'no-such-pc.invalid': {'nearby'},
    'nowhere.invalid': {'soak'}, '192.0.2.1': {'soak', 'phones', 'pc_net'}, '2001:db8::1': {'soak'},
}
AGENTS = re.compile(r'(?i)(?:^|[\\/\s"\'])(codex(?:-app-server)?|claude(?:-code)?|agy|antigravity|hermes|omp|tern|t3|t3code|agent-connect|robloxstudio(?:beta)?|obs(?:32|64)?|thunderbird|outlook|ssh|gcloud|aws|az|cmdkey)(?:\.(?:exe|cmd|com|ps1|bat|js))?(?=$|[\s"\'])')
FILES = {'open', 'os.listdir', 'os.scandir', 'os.remove', 'os.rmdir', 'os.mkdir', 'os.chdir', 'os.chmod', 'os.truncate', 'os.utime', 'sqlite3.connect'}
PAIRS = {'os.rename', 'os.link', 'os.symlink', 'shutil.copyfile', 'shutil.move'}


def install(folder, previous, test):
    global ACTIVE, ORIGINAL
    if ACTIVE:
        return
    ACTIVE = True
    ORIGINAL = previous
    quiet = os.environ.get('TERPPILOT_LAB', '').startswith('check-')
    own, root, data = normal(folder), normal(TOP), normal(TOP / 'data')
    name = Path(test.split()[0]).stem.removesuffix('_test')
    permitted = tuple(map(normal, (sys.prefix, sys.base_prefix)))
    protected = tuple(p + os.sep for p in previous)
    nested = tuple(p for p in previous if p.startswith(root + os.sep))
    exit_process = os._exit
    violation = Path(folder) / 'violation.txt'

    def stop(target):
        message = f'FAIL {test}: the test tried to use {target} outside its disposable profile.'
        try:
            print(message, file=sys.stderr, flush=True)
            violation.write_text(message, 'utf-8')
        finally:
            exit_process(86)         # also in a worker thread or beneath an except BaseException

    def path(value):
        if value is None or isinstance(value, int):
            return
        if os.name != 'nt' and os.fsdecode(value) == 'data':          # Linux' rmtree opens the parts of a folder by their bare names
            return
        p = normal(value)
        if os.fsdecode(value).lower().replace('/', '\\').startswith(('\\\\.\\pipe\\', '\\\\?\\pipe\\')) or p == data or p.startswith(data + os.sep):
            stop(value)
        if p.startswith(own + os.sep) or p == own:
            return
        if (p == root or p.startswith(root + os.sep)) and not inside(p, nested):
            return
        if (p.startswith(protected) or p in previous) and not inside(p, permitted):
            stop(value)

    def metadata(func):
        # os.stat and several fast paths of ntpath do not raise audit events.
        def inspect(value, *args, **kwargs):
            if not isinstance(value, int):
                text = os.fsdecode(value)
                # Linux' realpath looks at each part of a path. That the tree has a data folder is no secret.
                if text.startswith((rf'\\.\pipe\python-pipe-{os.getpid()}-', rf'\\.\pipe\pyc-{os.getpid()}-')):          # Python 3.11 looks whether the name for a pair of its own is free
                    return func(value, *args, **kwargs)
                if os.name != 'nt' and root.startswith(normal(text) + os.sep):          # the same look at the folders this tree lies in: a runner keeps it in his home. Only whether they are there, never what is in them
                    return func(value, *args, **kwargs)
                if ('..' in text or text.startswith('\\\\') or os.path.normcase(text).startswith(previous)) and normal(text) != data:
                    path(text)
            return func(value, *args, **kwargs)
        return inspect

    def network(event, args):
        if event == 'socket.getnameinfo':
            address, port = args[0][:2]
        elif event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr'):
            address = args[0]
            port = None
        else:
            if not isinstance(args[1], tuple):
                return path(args[1])
            address, port = args[1][:2]
        host = os.fsdecode(address or '').lower().rstrip('.')
        if host in ('', 'localhost', '::1') or re.fullmatch(r'(?:::ffff:)?127(?:\.\d{1,3}){3}', host):
            if port in (4455, 9222, 9223):
                stop(f'{host}:{port}')
            return
        if name in OFFLINE.get(host, ()):
            import socket
            if event == 'socket.getaddrinfo':
                raise socket.gaierror(socket.EAI_NONAME, 'No such host')
            raise ConnectionRefusedError('offline test: ' + host)
        if event == 'socket.getaddrinfo' and (':' in host or re.fullmatch(r'[0-9.]+', host)):
            import ipaddress
            try:
                ipaddress.ip_address(host)
                return                    # numeric only: no DNS, checked again before connect
            except ValueError:
                pass
        stop(host)

    def program(executable, args):
        line = args if isinstance(args, str) else ' '.join(map(os.fsdecode, args))
        exe = os.fsdecode(executable or (line.split('"', 2)[1] if line.startswith('"') else line.split()[0]))
        path(exe)
        basename = Path(exe).stem.lower()
        wrapper = basename in {'cmd', 'powershell', 'pwsh', 'bash', 'sh', 'node', 'npx', 'npm', 'wsl', 'start'}
        # For Node the program is its script, not text inside a JS expression.
        command = re.sub(r'^(?:"[^"]+"|\S+)\s+', '', line, count=1) if basename == 'node' else line
        if basename == 'node':
            command = command.split('"', 2)[1] if command.startswith('"') else command.split(' ', 1)[0]
        agent = AGENTS.search(exe) or (wrapper and AGENTS.search(command))
        server = re.search(r'^(?:"[^"]+"|\S+)\s+app-server(?:\s|$)', line, re.I)
        if (agent or server) and not inside(normal(os.path.realpath(exe)), (own,)):
            stop(exe + (' ' + agent[1] if wrapper and agent else '') + (' app-server' if server else ''))
        if basename in {'chrome', 'msedge', 'brave', 'firefox'} and '--version' not in line:
            profile = re.search(r'(?:--user-data-dir=|-profile\s+)"?([^" ]+)', line)
            if not profile or not inside(normal(profile[1]), (own,)):
                stop(exe)
        shows = (basename in {'notepad', 'explorer', 'mspaint', 'calc', 'wt', 'electron', 'soffice'} or
                 basename == 'cua-driver' and not inside(normal(os.path.realpath(exe)), (own,)) or
                 basename in {'chrome', 'msedge', 'brave', 'firefox'} and 'headless' not in line and '--version' not in line or
                 wrapper and re.search(r'(?i)Windows\.Forms|PresentationFramework|Start-Process|SpeechSynthesizer', line))
        if shows and not desktop():
            stop(exe)

    def desktop():
        # Never promote a check.py case just because the same file also has
        # a mode listed by hidden.py. These are separate entry points.
        if quiet:
            return False
        if 'hidden' not in sys.modules:
            sys.path.insert(0, str(LAB))
            try:
                __import__('hidden')
            finally:
                sys.path.pop(0)
        hidden = sys.modules['hidden']
        return name in hidden.THERE or name in hidden.GUEST or name in {'real', 'sent', 'deaf', 'habits', 'system', 'privacy', 'obs', 'listen', 'popups'}

    def audit(event, args):
        if event in FILES:
            if args:
                path(args[0])
        elif event in PAIRS:
            path(args[0]); path(args[1])
        elif event == 'subprocess.Popen':
            program(*args[:2])
        elif event == 'os.startfile':
            if name == 'yours_real' and args[0] == 'windowsdefender://threatsettings' and desktop():
                return                    # what it is about, and it is pressed on a Windows that is thrown away
            if not desktop() or not inside(normal(os.path.realpath(args[0])), (own,)):
                stop(args[0])
        elif event in ('os.system', 'webbrowser.open', 'os.exec', 'os.spawn'):
            stop(args[0])
        elif event in ('socket.connect', 'socket.sendto', 'socket.sendmsg', 'socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr', 'socket.getnameinfo'):
            network(event, args)
        elif event == 'ctypes.dlsym' and str(args[1]).startswith(('CredRead', 'CredWrite', 'CredEnumerate', 'CredDelete', 'VaultGetItem')):
            stop(args[1])

    sys.addaudithook(audit)
    os.stat, os.lstat = metadata(os.stat), metadata(os.lstat)
    if os.name == 'nt':
        for key in ('exists', 'isfile', 'isdir', 'lexists'):
            func = getattr(os.path, key)
            if getattr(func, '__module__', '') == 'nt':
                setattr(os.path, key, metadata(func))
        windows(path, stop, desktop)
    fixtures(path, stop, desktop)


def windows(path, stop, desktop):
    """Windows has paths and handles which never pass through Python's open()."""
    import _winapi
    import ctypes
    import winreg
    from contextlib import nullcontext
    opened, query = winreg.OpenKey, winreg.QueryValueEx
    folders, machine = object(), object()
    installed = os.environ['PATH']  # stripped of personal folders, before a test edits PATH

    def key(hive, subkey, *a, **kw):
        label = (subkey or '').lower()
        if hive == winreg.HKEY_CURRENT_USER and (label.endswith(('\\explorer\\user shell folders', '\\explorer\\shell folders')) or label == 'environment'):
            return nullcontext(folders)
        if hive == winreg.HKEY_LOCAL_MACHINE and label.endswith('\\session manager\\environment'):
            return nullcontext(machine)
        return opened(hive, subkey, *a, **kw)

    def value(handle, *a, **kw):
        if handle is machine and a and a[0].lower() == 'path':
            return installed, winreg.REG_SZ
        if handle is folders or handle is machine:
            raise FileNotFoundError('No redirected user folders in the test profile')
        return query(handle, *a, **kw)

    winreg.OpenKey, winreg.QueryValueEx = key, value
    lookup = ctypes.WinDLL.__getitem__

    class Checked:
        # Keep ctypes signatures, pointer widths and error handling on the original function.
        def __init__(self, fn, check):
            self.__dict__.update(fn=fn, check=check)

        def __getattr__(self, key):
            return getattr(self.fn, key)

        def __setattr__(self, key, value):
            setattr(self.fn, key, value)

        def __call__(self, *args):
            self.check(args)
            return self.fn(*args)

    def file(args):
        p = args[0]
        if isinstance(p, (ctypes.c_wchar_p, ctypes.c_char_p)):
            p = p.value
        if isinstance(p, (bytes, str)):
            path(p)

    # asyncio and multiprocessing implement anonymous pairs on Windows by
    # creating a named pipe and opening its other end in this very process.
    # Match the successful creation, not just a plausible-looking pipe name.
    create_pipe, open_file = _winapi.CreateNamedPipe, _winapi.CreateFile
    pairs = set()

    def create(name, *args):
        handle = create_pipe(name, *args)
        if name.startswith((rf'\\.\pipe\python-pipe-{os.getpid()}-', rf'\\.\pipe\pyc-{os.getpid()}-')):
            pairs.add(name)
        return handle

    def connect(name, *args):
        if name in pairs:
            pairs.remove(name)
        else:
            path(name)
        return open_file(name, *args)

    _winapi.CreateNamedPipe, _winapi.CreateFile = create, connect

    def visible(args):
        if int(getattr(args[3], 'value', args[3])) & 0x10000000 and not desktop():
            stop('CreateWindowEx')

    def function(dll, name):
        fn = lookup(dll, name)
        if name in ('CreateFileW', 'CreateFileA', 'WaitNamedPipeW', 'WaitNamedPipeA'):
            return Checked(fn, file)
        if name in ('CreateWindowExW', 'CreateWindowExA'):
            return Checked(fn, visible)
        if name in ('SendInput', 'keybd_event', 'mouse_event', 'SetCursorPos', 'PlaySoundW', 'PlaySoundA', 'ShellExecuteW', 'ShellExecuteA', 'MessageBoxW', 'MessageBoxA'):
            return Checked(fn, lambda args: desktop() or stop(name))
        return fn

    ctypes.WinDLL.__getitem__ = function


def fixtures(path, stop, desktop):
    """Fit stand-ins when first imported, not by loading the app or COM at startup."""
    from importlib.machinery import PathFinder

    def fit(module):
        name = module.__name__
        if name == 'speech':
            module.VOICES = Path(os.environ['TERPPILOT_DATA']) / 'voices'
        elif name == 'extras':
            module.PLACES = (module.PLACES[0], Path(os.environ['TERPPILOT_DATA']) / 'addons')
        elif name == 'habits' and hasattr(module, 'Habits'):
            module.Habits.downloads = staticmethod(lambda: Path.home() / 'Downloads')
        elif name in ('win32file', 'win32pipe'):
            def checked(fn):
                def call(value, *args, **kw):
                    path(value)
                    return fn(value, *args, **kw)
                return call
            for key in ('CreateFile', 'WaitNamedPipe'):
                if hasattr(module, key):
                    setattr(module, key, checked(getattr(module, key)))
        elif name == 'agent_connect.hub':
            # Only implicit discovery. Explicit adapters, prompts, refusals,
            # delivery and receipt checks still go through the actual Hub.
            class Disconnected(module.Adapter):
                def __init__(self, name):
                    self.name = name

                def bind(self, data):
                    self.data = data

                def available(self):
                    return False

                def list(self, limit=20):
                    return []

                def doctor(self):
                    return {'ok': False, 'why': 'not connected'}

            module.get_adapter = Disconnected
        elif name == 'win32com.shell.shell':
            from win32com.shell import shellcon
            folders = {str(getattr(shellcon, 'FOLDERID_' + key)): key for key in ('Desktop', 'Documents', 'Downloads', 'Pictures', 'Videos', 'Music')}
            folders['{C4AA340D-F20F-4863-AFEF-F87EF2E6BA25}'] = 'Desktop'
            known = module.SHGetKnownFolderPath

            def redirected(guid, *args):
                folder = folders.get(str(guid))
                return str(Path.home() / folder) if folder else known(guid, *args)

            module.SHGetKnownFolderPath = redirected
        elif name in ('comtypes.client', 'win32com.client'):
            class Voice:
                # speech.Engine renders into memory; a new voice without that
                # assignment would instead speak through the default device.
                def __init__(self, raw):
                    self.__dict__.update(raw=raw, redirected=False)

                def __getattr__(self, key):
                    if key.lower().startswith('speak') and not self.redirected and not desktop():
                        stop('SAPI.SpVoice.' + key)
                    return getattr(self.raw, key)

                def __setattr__(self, key, value):
                    setattr(self.raw, key, value)
                    if key == 'AudioOutputStream':
                        self.__dict__['redirected'] = hasattr(value, 'GetData')

            def protect(func):
                def called(progid, *args, **kwargs):
                    kind = progid.lower() if isinstance(progid, str) else ''
                    if kind.startswith('outlook.'):
                        stop(progid)
                    obj = func(progid, *args, **kwargs)
                    return Voice(obj) if kind.startswith('sapi.spvoice') else obj
                return called
            for key in ('GetActiveObject', 'CreateObject', 'Dispatch', 'DispatchEx'):
                if hasattr(module, key):
                    setattr(module, key, protect(getattr(module, key)))
        elif name == 'win32cred':
            for key in ('CredRead', 'CredWrite', 'CredDelete', 'CredEnumerate'):
                setattr(module, key, lambda *a, _key=key, **kw: stop(_key))
        elif not desktop():
            for key in ('PlaySound', 'Beep', 'MessageBeep', 'keybd_event', 'mouse_event', 'SetCursorPos', 'MessageBox', 'play', 'rec', 'playrec', 'OutputStream', 'RawOutputStream', 'Stream', 'RawStream', 'Tk', 'Toplevel'):
                if hasattr(module, key):
                    setattr(module, key, lambda *a, _key=key, **kw: stop(_key))

    class Fixtures:
        @staticmethod
        def find_spec(fullname, path, target=None):
            if fullname not in {'extras', 'speech', 'habits', 'agent_connect.hub', 'win32com.shell.shell', 'comtypes.client', 'win32com.client',
                                'win32cred', 'win32file', 'win32pipe', 'winsound', 'sounddevice', 'win32api', 'tkinter'}:
                return None
            spec = PathFinder.find_spec(fullname, path, target)
            if spec and spec.loader:
                execute = spec.loader.exec_module

                def load(module):
                    execute(module)
                    fit(module)

                spec.loader.exec_module = load
            return spec

    sys.meta_path.insert(0, Fixtures)
