"""What was changed in the window counts until the settings say the same. After that they count, whoever changes them."""
import sys
from pathlib import Path
import queue
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.ui import Ui  # noqa: E402


def window(settings, save):
    """The part behind the window, without a desktop: what belongs on the main thread waits in `main`."""
    ui = Ui.__new__(Ui)
    ui.settings, ui.on_setting, ui.on_require_manual = settings, save, lambda saving: None
    ui._mine, ui._jobs, main = {}, queue.SimpleQueue(), queue.Queue()
    ui._soon = lambda f, *a: main.put((f, a))
    threading.Thread(target=ui._work, daemon=True).start()
    return ui, main


def settle(ui, main):
    done = threading.Event()
    ui.call(done.set)
    assert done.wait(5)
    time.sleep(.05)
    while not main.empty():
        f, a = main.get()
        f(*a)


def test_a_later_change_from_elsewhere_is_shown():
    settings = {"voice_level": 60}
    ui, main = window(settings, settings.__setitem__)
    ui.setting("voice_level", 100)
    assert ui.get("voice_level") == 100
    settle(ui, main)
    assert settings["voice_level"] == ui.get("voice_level") == 100
    settings["voice_level"] = 40                        # the sound check lowered it
    assert ui.get("voice_level") == 40


def test_what_is_not_saved_yet_stays():
    settings, go = {"speaks": True}, threading.Event()

    def save(key, value):
        go.wait(5)
        settings[key] = value
    ui, main = window(settings, save)
    ui.setting("speaks", False)
    assert ui.get("speaks") is False
    go.set()
    settle(ui, main)
    assert ui.get("speaks") is False and settings["speaks"] is False


def test_back_and_forth_shows_the_last_one_all_the_time():
    settings, saved, go = {"speaks": False}, threading.Semaphore(0), threading.Semaphore(0)

    def save(key, value):
        settings[key] = value
        saved.release()
        go.acquire(timeout=5)
    ui, main = window(settings, save)
    for on in (True, False, True):
        ui.setting("speaks", on)
    for _ in range(3):
        assert saved.acquire(timeout=5)
        while not main.empty():
            f, a = main.get()
            f(*a)
        assert ui.get("speaks") is True
        go.release()
    settle(ui, main)
    assert ui.get("speaks") is True and settings["speaks"] is True


def test_a_download_and_a_failed_change_stay():
    settings = {"voice_name": "old", "hotkey": "a"}
    ui, main = window(settings, lambda key, value: None)
    ui.setting("voice_name", "download:new")
    ui.setting("hotkey", "b")
    settle(ui, main)
    assert ui.get("voice_name") == "download:new" and ui.get("hotkey") == "b"
