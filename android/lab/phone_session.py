"""Prepared 30-minute session for a real Android phone (such as Galaxy S26 Ultra on Samsung Remote Test Lab).

Requires explicit --serial and --real-phone for every device command. Never runs debug test receivers,
never injects input, never writes Android settings, and never puts requests or screen text on adb.
Run with python -B lab/phone_session.py plan (offline) or preflight/install/shot/check/cleanup.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from phone import APP, PRACTICE, ROOT, RealPhone, accessibility_state, build, options, require

SESSION_MINUTES = 30
LABEL_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")


@dataclass(frozen=True)
class StepSpec:
    start: int
    end: int
    name: str
    title: str
    measures: tuple[str, ...]
    photos: tuple[str, ...]
    actions: tuple[str, ...]


PRE_SESSION = (
    "Build APKs locally before starting the 30-minute timer: python -B lab/phone_session.py build",
    "Verify adb is on PATH (adb version) and pick an empty local --out folder.",
    "Sign in to Samsung Remote Test Lab yourself, reserve Galaxy S26 Ultra at the nearest hub for 30 minutes (2 credits), and open the web client.",
)

STEPS = (
    StepSpec(
        0, 3, "rdb", "Connect Remote Debug Bridge (rdb.exe on Windows)",
        ("rdb connect success", "adb devices serial format"),
        (),
        (
            "In the RTL web client, open Remote Debug Bridge -> Connect (download/run rdb.exe on first use; keep its console open).",
            "Accept the on-screen Allow USB debugging RSA prompt in the browser.",
            "Run adb devices locally and copy the exact serial for --serial.",
        ),
    ),
    StepSpec(
        3, 5, "preflight", "Device baseline, intent handlers and Auto Blocker check",
        ("model, Android, SDK, One UI/SEP props", "physical and override wm size/density",
         "intent handlers and speech recognition services", "Wi-Fi validated flag and clean package baseline"),
        ("01-home-before.png", "02-auto-blocker.png"),
        (
            "Run: python -B lab/phone_session.py preflight --serial SERIAL --real-phone --out DIR",
            "Open Settings -> Security and privacy -> Auto Blocker visually (note On/Off; do not set a screen lock).",
            "Run: python -B lab/phone_session.py shot --serial SERIAL --real-phone --out DIR --name 02-auto-blocker",
        ),
    ),
    StepSpec(
        5, 9, "install", "Install pre-built APKs and enable Accessibility manually",
        ("APK install time (ms)", "Accessibility connect time (ms)", "Restricted Settings behavior", "initial PSS memory (KB)"),
        ("03-accessibility-prompt.png", "04-terppilot-connected.png"),
        (
            "Run: python -B lab/phone_session.py install --serial SERIAL --real-phone --out DIR --no-build",
            "In Settings -> Accessibility -> Installed apps -> TerpPilot, toggle on manually (note any Restricted setting wording; never set a PIN/pattern).",
            "Complete TerpPilot Welcome with No brain for now and Answer out loud off.",
        ),
    ),
    StepSpec(
        9, 13, "overlay", "Bubble vs Edge panel handle, camera cutout, rotation and multi-window",
        ("wm size/density", "foreground package", "accessibility bound state", "PSS memory (KB)"),
        ("05-bubble-edge-panel.png", "06-bubble-menu.png", "07-bubble-landscape.png", "08-split-screen.png"),
        (
            "Check bubble placement on right and left edges against the Edge panel handle, camera cutout and navigation gestures.",
            "Drag bubble, long-press to inspect its menu, rotate to landscape and back, and test split-screen or pop-up window.",
            "Capture each view with shot --name <label> (streams directly to host via exec-out).",
        ),
    ),
    StepSpec(
        13, 18, "local", "Typed built-in requests and One UI panels (no model, no accounts)",
        ("pass/fail and timing per local command", "One UI split notification vs quick panel behavior", "PSS memory after interaction"),
        ("09-local-result.png", "10-show-numbers.png", "11-quick-panel.png", "12-clock-timer.png"),
        (
            "Hold the bubble -> Type (keep No brain for now): 'What time is it?', '17 * 23', 'Check my battery', 'Set volume to 30', 'Undo'.",
            "Try 'Open My Files', 'Open Clock', 'Open Calculator', 'Open notifications', 'Open quick settings', 'Scroll down', 'Show numbers'.",
            "Try 'Set a timer for 2 minutes', verify Clock behavior, then cancel the timer in Clock.",
        ),
    ),
    StepSpec(
        18, 22, "practice", "Practice safety checks, QHD+/FHD+ check and Voice settings inspection",
        ("private-list block on Practice", "QHD+ vs FHD+ wm size/density", "on-device speech recognizer availability", "PSS memory (KB)"),
        ("13-practice-private.png", "14-qhd-bubble.png", "15-voice-settings.png"),
        (
            "In Practice (synthetic data only): inspect password screen, add Practice under TerpPilot Settings -> Asking first -> Private apps, confirm it is blocked, then remove it again.",
            "Inspect Settings -> Display -> Screen resolution (if briefly switched to QHD+ for 14-qhd-bubble, switch back to default FHD+ right after).",
            "Open TerpPilot Settings -> Hearing and voice to inspect on-device speech and offline voice options (RTL has no live mic input).",
        ),
    ),
    StepSpec(
        22, 25, "reliability", "Battery policy wording and screen sleep/wake binding check",
        ("exact One UI battery menu wording", "accessibility bound and crashed=false after wake", "PSS memory (KB)"),
        ("16-battery-limits.png", "17-after-wake.png"),
        (
            "Inspect Settings -> Battery -> Background usage limits and Settings -> Apps -> TerpPilot -> Battery.",
            "Toggle screen off and on via the RTL power button (no PIN/pattern), then verify the bubble returns cleanly.",
            "Run check --label after-wake and capture both screenshots.",
        ),
    ),
    StepSpec(
        25, 29, "cleanup", "Uninstall test APKs and verify clean borrowed device",
        ("both packages absent from pm list packages", "accessibility bound=false and enabled_accessibility_services clean", "locked=false"),
        ("99-home-after-cleanup.png",),
        (
            "Cancel any test timer in Clock and confirm Screen resolution is back to default.",
            "Run: python -B lab/phone_session.py cleanup --serial SERIAL --real-phone --out DIR",
            "Verify cleanup exits 0 and Recent Apps / Downloads hold no test artifacts.",
        ),
    ),
    StepSpec(
        29, 30, "disconnect", "Disconnect Remote Debug Bridge and end RTL reservation",
        ("clean disconnect before hard 30-minute cutoff",),
        (),
        (
            "Click Disconnect in RTL Remote Debug Bridge, close rdb.exe, and end the RTL browser session.",
            "If cleanup could not finish before disconnect, note the Device Name in Usage History and report it to Samsung Developer Support.",
        ),
    ),
)

FORBIDDEN = (
    "No accounts: never sign into Samsung Account, Google Account, Galaxy Store, Play Store, mail, bank, or messaging apps.",
    "No keys or private servers: never enter API keys, passwords, recovery phrases, or private URLs; keep No brain for now.",
    "No personal data: never enter real names, phone numbers, addresses, emails, or personal notes; use Practice fixtures only.",
    "No real messages, calls, shares, or purchases: never send SMS/RCS/email, place calls or Emergency SOS, or use Quick Share/Wallet/Pay.",
    "No screen lock: never set a PIN, pattern, password, or biometric lock (prohibited by Samsung Remote Test Lab Terms of Use).",
    "No tampering or leftovers: never change Wi-Fi passwords, install a Device Admin app, reverse-engineer device software, or leave APKs/files behind.",
)

REMOVE_AT_END = (
    "Uninstall com.onlyterp.terppilot (removes its Accessibility service, history, notes, routines and preferences).",
    "Uninstall com.onlyterp.practice.",
    "Verify pm list packages contains neither package and dumpsys accessibility / enabled_accessibility_services contain no com.onlyterp.terppilot entry.",
    "Cancel any test timer/alarm in Clock, restore Screen resolution if changed, and confirm no test files in Downloads or Screenshots.",
    "Disconnect Remote Debug Bridge in the web client, close rdb.exe, and end the RTL session.",
)

INTENT_QUERIES = (
    ("dial", "query-activities", ("-a", "android.intent.action.DIAL")),
    ("message", "query-activities", ("-a", "android.intent.action.SENDTO", "-d", "smsto:")),
    ("browser", "query-activities", ("-a", "android.intent.action.VIEW", "-d", "https://example.com")),
    ("timer", "query-activities", ("-a", "android.intent.action.SET_TIMER")),
    ("alarm", "query-activities", ("-a", "android.intent.action.SET_ALARM")),
    ("calendar", "query-activities", ("-a", "android.intent.action.INSERT", "-d", "content://com.android.calendar/events")),
    ("settings", "query-activities", ("-a", "android.settings.SETTINGS")),
    ("recognition", "query-services", ("-a", "android.speech.RecognitionService")),
    ("tts", "query-services", ("-a", "android.intent.action.TTS_SERVICE")),
)


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_label(value):
    require(bool(value and LABEL_RE.fullmatch(value)),
            "Label must match [a-z0-9][a-z0-9_-]{0,47}.")
    return value


def parse_foreground_package(window_dump):
    match = re.search(r"mCurrentFocus=.*\bu\d+\s+([\w.]+)/", window_dump)
    return match.group(1) if match else ""


def parse_pss_kb(meminfo):
    for pattern in (r"TOTAL PSS:\s*(\d+)", r"^\s*TOTAL\s+(\d+)\b"):
        match = re.search(pattern, meminfo, re.M)
        if match:
            return int(match.group(1))
    return None


def parse_components(output):
    found = []
    for raw in output.splitlines():
        line = raw.strip()
        if re.fullmatch(r"[\w.]+/[\w.$]+", line) and line not in found:
            found.append(line)
    return found


def query_handlers(device):
    handlers = {}
    for name, command, intent_args in INTENT_QUERIES:
        try:
            out = device.adb("shell", "cmd", "package", command, "--brief", *intent_args)
        except RuntimeError:
            out = ""
        handlers[name] = parse_components(out)
    return handlers


def wifi_summary(device):
    try:
        dump = device.adb("shell", "dumpsys", "connectivity")
    except RuntimeError:
        return {"wifi_transport": False, "validated": False}
    return {
        "wifi_transport": "TRANSPORT_WIFI" in dump,
        "validated": "VALIDATED" in dump,
    }


def measure(device, event, label="", extra=None):
    window = device.adb("shell", "dumpsys", "window")
    locked = any(token in window for token in (
        "mDreamingLockscreen=true", "mShowingLockscreen=true", "isStatusBarKeyguard=true"))
    access = accessibility_state(device.adb("shell", "dumpsys", "accessibility"))
    try:
        mem = device.adb("shell", "dumpsys", "meminfo", APP)
    except RuntimeError:
        mem = ""
    record = {
        "utc": utc_now(),
        "event": event,
        "label": label,
        "foreground": parse_foreground_package(window),
        "accessibility": access,
        "terppilot_pss_kb": parse_pss_kb(mem),
        "wm_size": [line.strip() for line in device.adb("shell", "wm", "size").splitlines() if line.strip()],
        "wm_density": [line.strip() for line in device.adb("shell", "wm", "density").splitlines() if line.strip()],
        "locked": locked,
    }
    if extra:
        record.update(extra)
    return record


def append_log(out_dir, record):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "measurements.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def format_plan():
    lines = [f"30-Minute Real-Phone Session Plan ({SESSION_MINUTES} min / 2 Samsung RTL credits)", ""]
    lines.append("Before starting the timer (0 RTL credits):")
    for item in PRE_SESSION:
        lines.append(f"  - {item}")
    lines.append("")
    lines.append("Timed steps:")
    for step in STEPS:
        lines.append(f"  {step.start:02d}-{step.end:02d} min ({step.end - step.start}m) [{step.name}] {step.title}")
        for action in step.actions:
            lines.append(f"    * {action}")
        lines.append(f"    Measures: {', '.join(step.measures)}")
        if step.photos:
            lines.append(f"    Photos:   {', '.join(step.photos)}")
    lines.append("")
    lines.append("Remove at end of session:")
    for item in REMOVE_AT_END:
        lines.append(f"  - {item}")
    lines.append("")
    lines.append("Never on a borrowed phone:")
    for item in FORBIDDEN:
        lines.append(f"  - {item}")
    return "\n".join(lines)


def single_debug_apk(module):
    files = list((ROOT / module / "build/outputs/apk/debug").glob("*.apk"))
    require(len(files) == 1, f"Expected one debug APK for {module}. Run 'phone_session.py build' first.")
    return files[0]


def cmd_preflight(args):
    device = RealPhone(args)
    info = device.identify()
    speech = {}
    for key in ("voice_recognition_service", "voice_interaction_service", "assistant"):
        try:
            speech[key] = device.adb("shell", "settings", "get", "secure", key)
        except RuntimeError:
            speech[key] = ""
    report = {
        "utc": utc_now(),
        "device": info,
        "speech": speech,
        "network": wifi_summary(device),
        "handlers": query_handlers(device),
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "preflight.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    shot_ok = True
    try:
        device.screencap(out / "01-home-before.png")
    except RuntimeError:
        shot_ok = False
    append_log(out, measure(device, "preflight", "01-home-before", {"shot_ok": shot_ok}))
    print(f"model={info['model']} android={info['android']} sdk={info['sdk']} oneui={info['oneui']}")
    print(f"wm_size={info['wm_size']} wm_density={info['wm_density']} locked={info['locked']}")
    if info["locked"]:
        print("WARNING: device reports locked. Never set a PIN/pattern on a borrowed phone.")
    if info["installed"]["app"] or info["installed"]["practice"]:
        print("WARNING: test package already installed before preflight:", info["installed"])
    return 0


def cmd_install(args):
    device = RealPhone(args)
    apks = []
    if args.apk:
        apk_path = Path(args.apk)
        require(apk_path.is_file(), "APK file not found.")
        apks.append(("app", apk_path))
        if not args.skip_practice:
            if not args.no_build:
                require(build(args, [":practice:assembleDebug"]) == 0, "Could not build Practice.")
            apks.append(("practice", single_debug_apk("practice")))
    else:
        modules = ["app"] if args.skip_practice else ["app", "practice"]
        if not args.no_build:
            tasks = [f":{m}:assembleDebug" for m in modules]
            require(build(args, tasks) == 0, "Could not build debug APKs.")
        for module in modules:
            apks.append((module, single_debug_apk(module)))

    install_ms = {}
    for module, apk in apks:
        start = time.monotonic()
        # Omit -g so real runtime permission behavior is observed; never write settings via adb.
        device.adb("install", "-r", str(apk))
        install_ms[module] = int((time.monotonic() - start) * 1000)

    device.adb("shell", "am", "start", "-W", "-a", "android.settings.ACCESSIBILITY_SETTINGS")
    print("Enable TerpPilot manually in Accessibility settings. Waiting up to "
          f"{args.wait_seconds}s. Never set a PIN/pattern on a borrowed phone.", flush=True)
    wait_start = time.monotonic()
    deadline = wait_start + args.wait_seconds
    bound = False
    while time.monotonic() < deadline:
        if accessibility_state(device.adb("shell", "dumpsys", "accessibility"))["bound"]:
            bound = True
            break
        time.sleep(2)
    connect_ms = int((time.monotonic() - wait_start) * 1000)
    require(bound, "TerpPilot did not connect in Accessibility settings.")

    out = Path(args.out)
    shot_ok = True
    try:
        device.screencap(out / "04-terppilot-connected.png")
    except RuntimeError:
        shot_ok = False
    append_log(out, measure(device, "install", "04-terppilot-connected", {
        "install_ms": install_ms, "connect_ms": connect_ms, "shot_ok": shot_ok,
    }))
    print(f"Installed ({install_ms}) and connected in {connect_ms}ms.")
    return 0


def cmd_shot(args):
    label = check_label(args.name)
    device = RealPhone(args)
    out = Path(args.out)
    target = out / f"{label}.png"
    device.screencap(target)
    record = measure(device, "shot", label)
    append_log(out, record)
    print(f"Saved {target.name} foreground={record['foreground']} pss_kb={record['terppilot_pss_kb']}")
    return 0


def cmd_check(args):
    label = check_label(args.label) if args.label else "check"
    device = RealPhone(args)
    record = measure(device, "check", label)
    append_log(args.out, record)
    print(f"{label} foreground={record['foreground']} bound={record['accessibility']['bound']} "
          f"crashed={record['accessibility']['crashed']} pss_kb={record['terppilot_pss_kb']}")
    return 0


def cmd_cleanup(args):
    device = RealPhone(args)
    before = device.packages()
    removed = []
    errors = []
    for pkg in (APP, PRACTICE):
        if pkg in before:
            try:
                device.adb("shell", "am", "force-stop", pkg)
                device.adb("uninstall", pkg)
                removed.append(pkg)
            except RuntimeError:
                errors.append(f"failed to uninstall {pkg}")

    after = device.packages()
    access = accessibility_state(device.adb("shell", "dumpsys", "accessibility"))
    enabled = device.adb("shell", "settings", "get", "secure", "enabled_accessibility_services")
    locked = device.locked()
    remaining = list(errors)
    if APP in after:
        remaining.append(f"{APP} still installed")
    if PRACTICE in after:
        remaining.append(f"{PRACTICE} still installed")
    if access["bound"]:
        remaining.append("TerpPilot still bound in accessibility")
    if APP in enabled:
        remaining.append("TerpPilot still listed in enabled_accessibility_services")
    if locked:
        remaining.append("device reports locked")

    out = Path(args.out)
    shot_ok = None
    if not args.no_shot:
        try:
            device.screencap(out / "99-home-after-cleanup.png")
            shot_ok = True
        except RuntimeError:
            shot_ok = False
    clean = not remaining
    append_log(out, {
        "utc": utc_now(),
        "event": "cleanup",
        "label": "cleanup",
        "removed": removed,
        "clean": clean,
        "remaining": remaining,
        "shot_ok": shot_ok,
    })
    if not clean:
        print("CLEANUP INCOMPLETE:", "; ".join(remaining))
        return 1
    print(f"Cleanup verified clean. Removed: {removed or 'none'}.")
    return 0


def build_parser():
    parser = options()
    parser.description = __doc__
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan", help="print the 30-minute session plan and safety rules (offline)")
    sub.add_parser("build", help="build debug APKs locally before starting a timed session")

    def add_out(p):
        p.add_argument("--serial", default=argparse.SUPPRESS, help="exact serial in adb devices")
        p.add_argument("--real-phone", action="store_true", default=argparse.SUPPRESS,
                       help="confirm targeting a real device")
        p.add_argument("--out", type=Path, required=True, help="local directory for screenshots and JSONL metrics")

    add_out(sub.add_parser("preflight", help="identify device, intent handlers and baseline screenshot"))

    inst = sub.add_parser("install", help="install APKs and wait for manual Accessibility enable")
    add_out(inst)
    inst.add_argument("--no-build", action="store_true", help="use already-built debug APKs")
    inst.add_argument("--apk", type=Path, help="install a specific app APK instead of debug build")
    inst.add_argument("--skip-practice", action="store_true", help="do not install Practice")
    inst.add_argument("--wait-seconds", type=int, default=180, help="seconds to wait for Accessibility binding")

    shot = sub.add_parser("shot", help="stream a screenshot to --out and log safe device metrics")
    add_out(shot)
    shot.add_argument("--name", required=True, help="screenshot stem, e.g. 05-bubble-edge-panel")

    chk = sub.add_parser("check", help="log safe device metrics without taking a screenshot")
    add_out(chk)
    chk.add_argument("--label", help="short tag for this measurement")

    cln = sub.add_parser("cleanup", help="uninstall test APKs and verify the phone is clean")
    add_out(cln)
    cln.add_argument("--no-shot", action="store_true", help="skip final home screenshot")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "plan":
        print(format_plan())
        return 0
    if args.command == "build":
        return build(args, [":app:assembleDebug", ":practice:assembleDebug"])
    handlers = {
        "preflight": cmd_preflight,
        "install": cmd_install,
        "shot": cmd_shot,
        "check": cmd_check,
        "cleanup": cmd_cleanup,
    }
    try:
        return handlers[args.command](args)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Session step failed. {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
