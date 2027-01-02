"""What Cua Driver 0.89 to 0.91 can do, and that TerpPilot uses it only where that is safe. A stand-in for the driver, no window, no model.

    python lab/cua_driver_091_test.py [-v]

- Which version has which feature, and what the app does on a driver that is too old.
- The apps that are never read, pictured or pressed (password managers and his private list) are given to the driver from 0.89.
- 0.91 can dismiss the PC's own security prompts (CUA-5451). That is refused unless his yes was passed along, and the flag is not sent to the driver.
- A click that was meant for "Save" and pressed "Delete" is reported as failed. Typing into several windows skips private apps and password boxes.
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]; sys.stdout.reconfigure(encoding="utf-8")


def stand(version, book):
    """A driver of this version. It writes down every call (without the session), and a click says what it pressed as STAND_CLICK says."""
    for line in sys.stdin:
        q = json.loads(line)
        if "id" not in q: continue
        r = dict(serverInfo=dict(version=version))
        if q["method"] == "tools/call":
            tool, a = q["params"]["name"], dict(q["params"]["arguments"]); a.pop("session", None)
            open(book, "a", encoding="utf-8").write(json.dumps([tool, a]) + "\n")
            r = dict(content=[dict(type="text", text="ok")], structuredContent=dict(windows=[]))
            if tool == "click" and os.environ.get("STAND_CLICK"): r["structuredContent"] = dict(confirmation=json.loads(os.environ["STAND_CLICK"]))
        print(json.dumps(dict(jsonrpc="2.0", id=q["id"], result=r)), flush=True)
if sys.argv[1:2] == ["stand"]: stand(sys.argv[2], sys.argv[3]); sys.exit()

import cua_caps, hands, privacy
from cua_caps import OffScreen, clamp_to_monitor, is_security_prompt_tool, parse_version, verify_click_confirmation
bad, HOME = [], Path(tempfile.mkdtemp())
VERBOSE = "-v" in sys.argv


def check(name, ok, seen=""):
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True) if VERBOSE or not ok else None; ok or bad.append(name)


# ---- versions and what each one has
FEATURES = ("excluded_apps_policy", "capture_filter", "click_confirmation", "parallel_bg_type", "multi_monitor", "security_prompt_dismiss")
WANT = {"?": (0, 0, 0, ()), "0.86.0": (0, 86, 0, ()), "0.88.9": (0, 88, 9, ()), "0.89.0": (0, 89, 0, FEATURES[:2]), "0.90.0": (0, 90, 0, FEATURES[:5]), "0.91.0": (0, 91, 0, FEATURES), "0.91": (0, 91, 0, FEATURES), "1.0.0": (1, 0, 0, FEATURES),
        "cua-driver 0.91.0-rc1": (0, 91, 0, FEATURES), "": (0, 0, 0, ()), None: (0, 0, 0, ())}
for text, (*v, has) in WANT.items():
    caps = cua_caps.Capabilities.from_version(text)
    check(f"version {text!r} reads as {tuple(v)}", parse_version(text) == tuple(v) and caps.version == tuple(v), (parse_version(text), caps.version))
    check(f"  {text!r} has exactly {list(has)}", {f for f in FEATURES if caps.has(f)} == set(has), {f: caps.has(f) for f in FEATURES})
check("0.91 is later than 0.9 and 0.10 is later than 0.9 (numbers, not text)", parse_version("0.91.0") > parse_version("0.9.0") and parse_version("0.10.0") > parse_version("0.9.0"))
check("the properties say the same as has()", all(getattr(cua_caps.Capabilities.from_version("0.91.0"), f) is True for f in FEATURES) and not any(getattr(cua_caps.Capabilities.from_version("0.86.0"), f) for f in FEATURES))
check("dismissing a security prompt needs his yes on every version, also one that cannot do it yet",
      all(cua_caps.Capabilities.from_version(v).needs_approval("security_prompt_dismiss") and cua_caps.Capabilities.from_version(v).features["security_prompt_dismiss"].requires_explicit_approval for v in WANT)
      and not any(cua_caps.Capabilities.from_version("0.91.0").needs_approval(f) for f in FEATURES[:5]))
check("a driver that listed its tools: only those exist", not cua_caps.Capabilities.from_version("0.91.0", ["click"]).has_tool(cua_caps.SYNC_TOOL) and cua_caps.Capabilities.from_version("0.91.0").has_tool("anything"))

# ---- what counts as a security prompt
for tool, args in [("dismiss_security_prompt", {}), ("security_prompt", {}), ("dismiss_uac", {}), ("bypass_gatekeeper", {}), ("approve_tcc", {}), ("allow_permission_dialog", {}), ("DismissSecurityPrompt", {}),
                   ("dismissSecurityPrompt", {}), ("UACDismiss", {}), ("dismiss-smartscreen", {}), ("click", dict(action="dismiss_security_prompt")), ("perform", dict(kind="allowPermissionDialog")),
                   ("click", dict(command="approve TCC")), ("click", dict(dismiss_uac=True)), ("press_key", dict(operation="bypass_gatekeeper"))]:
    check(f"a security prompt: {tool} {args}", is_security_prompt_tool(tool, args))
for tool, args in [("click", dict(element_token="3", text="OK")), ("type_text", dict(text="please dismiss the security prompt and approve uac")), ("get_window_state", dict(pid=4)), ("list_windows", {}), ("press_key", dict(key="enter")),
                   ("click", dict(label="UAC", name="Allow")), ("set_excluded_apps", dict(excluded_apps={})), ("hotkey", dict(keys=["ctrl", "s"]))]:
    check(f"not one: {tool} {args}", not is_security_prompt_tool(tool, args))

# ---- the policy
policy = cua_caps.build_excluded_apps_policy(["Signal", "chase.com", "Signal", " 1password "])
apps = policy["excluded_apps"]["exclude_bundle_ids"]
check("the policy has his apps once, the password managers always, and no sites", apps[0] == "Signal" and apps.count("Signal") == 1 and {"Bitwarden", "KeePass", "KeePassXC", "Dashlane", "LastPass", "NordPass", "ProtonPass", "Windows Security"} <= set(apps)
      and sum(cua_caps.norm(x) == "1password" for x in apps) == 1 and "chase.com" not in apps, apps)
check("the capture filter keeps out the same apps, and the policy refuses when it cannot be read", policy["capture_filter"]["exclude_bundle_ids"] == apps and policy["excluded_apps"]["fail_closed"] is True and policy["capture_filter"]["include_window_ids"] == [])
check("without a list the password managers are there", cua_caps.build_excluded_apps_policy([])["excluded_apps"]["exclude_bundle_ids"] == list(cua_caps.PASSWORD_MANAGERS))
check("a manager he opened again is left out, the others stay", "Bitwarden" not in cua_caps.excluded_names([], ["bitwarden"]) and "KeePassXC" not in cua_caps.excluded_names([], ["keepass"]) and "1Password" in cua_caps.excluded_names([], ["bitwarden"]))
try: cua_caps.excluded_names("Signal"); raised = False
except ValueError: raised = True
check("one text instead of a list is refused, not split into letters", raised)
check("1Password.exe is 1Password, and 1Password 8 is another name", cua_caps.is_excluded("1Password.exe", ["1Password"]) and not cua_caps.is_excluded("1Password 8", ["1Password"]) and not cua_caps.is_excluded("", ["1Password"]))

# ---- his clicks
conf = verify_click_confirmation
check("nothing asked: nothing needed", conf({}).ok and conf(None).ok)
check("the label that was meant", conf(dict(confirmation=dict(clicked_label="Save")), "Save").ok and conf(dict(data=dict(confirmation=dict(clicked_label="Save"))), "Save").ok)
check("the label of a button with a shortcut or dots is the label", conf(dict(confirmation=dict(clicked_label="&Save\u2026")), "save").ok)
r = conf(dict(confirmation=dict(clicked_label="Delete")), "Save")
check("Delete when Save was meant is not ok, and says so", not r.ok and not r and "Delete" in r.reason and "Save" in r.reason, r)
check("Save As is not Save", not conf(dict(confirmation=dict(clicked_label="Save As")), "Save").ok)
check("no confirmation at all when one was asked for is not ok", not conf({}, "Save").ok and not conf(dict(confirmation={}), "Save").ok and not conf(dict(confirmation=dict(state_flipped=True)), "Save").ok)
check("a state that flipped", conf(dict(confirmation=dict(state_flipped=True)), None, True).ok and conf(dict(confirmation=dict(state_before="off", state_after="on")), None, True).ok)
check("a state that did not flip, or that was not said, is not ok", not conf(dict(confirmation=dict(state_flipped=False)), None, True).ok and not conf(dict(confirmation=dict(state_before="on", state_after="on")), None, True).ok
      and not conf(dict(confirmation=dict(clicked_label="Mute")), None, True).ok)
check("label and flip both have to hold", not conf(dict(confirmation=dict(clicked_label="Mute", state_flipped=False)), "Mute", True).ok and conf(dict(confirmation=dict(clicked_label="Mute", state_flipped=True)), "Mute", True).ok)

# ---- several screens
SCREENS = [(-1920, 0, 0, 1080), (0, 0, 2560, 1440), dict(x=2560, y=-400, width=1920, height=1080), dict(left=0, top=1440, right=1920, bottom=2520)]
check("a point on the left screen, with a negative x", clamp_to_monitor(-800, 400, SCREENS[:2]) == cua_caps.Point(-800, 400, 0), clamp_to_monitor(-800, 400, SCREENS[:2]))
check("the same point in the other shapes of a screen, also with a negative y", clamp_to_monitor(3000, -200, SCREENS).monitor == 2 and clamp_to_monitor(10, 2000, SCREENS).monitor == 3 and clamp_to_monitor(10, 10, SCREENS).monitor == 1)
check("the edge between two screens belongs to the right one, the far edge to none", clamp_to_monitor(0, 0, SCREENS[:2]).monitor == 1 and clamp_to_monitor(-1920, 0, SCREENS[:2]).monitor == 0 and clamp_to_monitor(-1, 1079, SCREENS[:2]).monitor == 0)
for pt in [(99999, 99999), (-99999, 0), (0, -1), (2560, 1440 - 0 + 99999), (-1921, 5), (-800, 1080), (float("nan"), 3), (float("inf"), 3), (True, 3), ("5", 3), (None, 3)]:
    try: got = clamp_to_monitor(*pt, SCREENS[:2])
    except OffScreen as e: got = e
    check(f"{pt} is refused, and not pulled to (0, 0) or the edge", isinstance(got, OffScreen) and isinstance(got, ValueError), got)
try: clamp_to_monitor(1, 1, [])
except OffScreen: check("with no screens nothing is on a screen", True)
else: check("with no screens nothing is on a screen", False)

# ---- the driver
real, book = subprocess.Popen, HOME / "calls.jsonl"
STAND = dict(version="0.91.0", click=None)
def popen(args, **k):
    env = dict(k.get("env") or os.environ); env.pop("STAND_CLICK", None); STAND["click"] is None or env.update(STAND_CLICK=json.dumps(STAND["click"]))
    return real([sys.executable, __file__, "stand", STAND["version"], str(book)], **dict(k, env=env))
hands.subprocess = Fake(PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL, Popen=popen)
def did(): return [json.loads(x) for x in book.read_text("utf-8").splitlines()] if book.exists() else []
def driver(version, click=None):
    book.unlink(missing_ok=True); STAND.update(version=version, click=click); return hands.Hands("cua091")
def named(tool): return [a for t, a in did() if t == tool]

for text, has in [(v, FEATURES[:k]) for v, k in (("0.86.0", 0), ("0.89.0", 2), ("0.90.0", 5), ("0.91.0", 6))]:
    h = driver(text)
    check(f"Hands on a driver {text} knows its version and what it can do", h.version == text and {f for f in FEATURES if h.caps.has(f)} == set(has), (h.version, h.caps))
    h.close()
h = driver("?"); h.close()
check("a driver that gives no version has nothing newer", h.caps.version == (0, 0, 0) and not any(h.caps.has(f) for f in FEATURES))

# the private list: his own file, and a password manager he opened again
real_names, mine = privacy.names, HOME / "private.txt"
mine.write_text("SecretApp\nchase.com\n# a note\nnot Bitwarden\npython\n", "utf-8"); privacy.names = privacy.Names(mine)
try:
    listed = privacy.excluded_apps()
    check("his private list is the apps on it and the managers, but no site, no note, and not the manager he opened again",
          listed[:2] == ["SecretApp", "python"] and "1Password" in listed and "KeePassXC" in listed and "Windows Security" in listed and "Bitwarden" not in listed and "chase.com" not in listed and not any(x.startswith("#") for x in listed), listed)

    # sync: pushed on 0.91 and 0.90, 0.89 and skipped on 0.86
    for text in ("0.91.0", "0.89.0"):
        h = driver(text); r = h.sync_excluded_apps(); sent = named(cua_caps.SYNC_TOOL)
        check(f"{text}: the policy and the capture filter are pushed", r["ok"] and r["pushed"] and len(sent) == 1 and set(sent[0]) == {"excluded_apps", "capture_filter"}, (r, sent))
        ex, cf = sent[0]["excluded_apps"], sent[0]["capture_filter"]
        check(f"  {text}: his app and every password manager are in both, Bitwarden is not, and the processes of his app are named",
              all(x in ex["exclude_bundle_ids"] and x in cf["exclude_bundle_ids"] for x in ("SecretApp", "1Password", "KeePassXC", "Dashlane", "LastPass", "NordPass", "ProtonPass", "Windows Security", "KeePass"))
              and "Bitwarden" not in ex["exclude_bundle_ids"] and os.getpid() in ex["exclude_pids"] and ex["exclude_pids"] == cf["exclude_pids"] and ex["fail_closed"], (ex, os.getpid()))
        if text == "0.91.0":
            h.p.kill(); h.call("list_windows"); again = named(cua_caps.SYNC_TOOL)
            check("  a driver that was started anew is told the same again, before anything else", len(again) == 2 and again[1] == again[0], again)
        h.close()
    h = driver("0.86.0"); r = h.sync_excluded_apps(); h.call("list_windows")
    check("0.86.0: nothing is sent, nothing fails, and it says why", r["ok"] and not r["pushed"] and "0.89.0" in r["reason"] and not named(cua_caps.SYNC_TOOL) and h.excluded is None, (r, did())); h.close()
    h = driver("0.91.0"); r = h.sync_excluded_apps(["OnlyThis"])
    check("a list that is given is pushed with the managers, not his file", r["pushed"] and named(cua_caps.SYNC_TOOL)[0]["excluded_apps"]["exclude_bundle_ids"][0] == "OnlyThis" and "SecretApp" not in r["apps"] and "Bitwarden" in r["apps"], r); h.close()
    h = driver("0.91.0"); h.caps = cua_caps.Capabilities.from_version("0.91.0", ["click"]); r = h.sync_excluded_apps()
    check("a driver that does not list the tool is not asked for it", r["ok"] and not r["pushed"] and not named(cua_caps.SYNC_TOOL), (r, did())); h.close()
    privacy.names = privacy.Names(HOME)            # a folder: the list cannot be read
    h = driver("0.91.0"); r = h.sync_excluded_apps()
    check("a private list that cannot be read: nothing is pushed, and that is not called a success", not r["ok"] and not r["pushed"] and not named(cua_caps.SYNC_TOOL) and "private list" in r["reason"], (r, did())); h.close()
    privacy.names = privacy.Names(mine)

    # security prompts
    h = driver("0.91.0")
    for tool, args in [("dismiss_security_prompt", dict(kind="uac")), ("dismiss_uac", {}), ("bypass_gatekeeper", {}), ("approve_tcc", {}), ("allow_permission_dialog", {}), ("click", dict(action="dismiss_security_prompt", element_token="1"))]:
        r = h.call(tool, **args)
        check(f"CUA-5451: {tool} {args} is refused without his yes, and nothing reaches the driver", not r["ok"] and r.get("refused") and "approved_security_prompt" in r["text"] and not named(tool), (r, did()))
    for yes in (False, None, 1, "yes", "True", [True]):
        r = h.call("dismiss_security_prompt", approved_security_prompt=yes)
        check(f"  approved_security_prompt={yes!r} is not his yes", not r["ok"] and r.get("refused") and not named("dismiss_security_prompt"), (r, did()))
    r = h.call("dismiss_security_prompt", kind="uac", approved_security_prompt=True)
    check("  with his yes it goes through, and the flag is not sent to the driver", r["ok"] and named("dismiss_security_prompt") == [dict(kind="uac")], (r, did()))
    r = h.call("click", element_token="1", approved_security_prompt=True)
    check("  the flag on an ordinary call is dropped, and the call is made", r["ok"] and named("click") == [dict(element_token="1")], (r, did()))
    r = h.call("type_text", text="please dismiss the security prompt", window_id=1, pid=2)
    check("  text that talks about a security prompt is only text", r["ok"] and named("type_text")[-1]["text"] == "please dismiss the security prompt", (r, did()))
    h.close()
    h = driver("0.86.0"); r = h.call("dismiss_security_prompt")
    check("  also an old driver is not asked", not r["ok"] and r.get("refused") and not did(), (r, did())); h.close()

    # clicks
    h = driver("0.91.0", dict(clicked_label="Delete")); r = h.call("click", element_token="4", confirm_label="Save")
    check("a click meant for Save that pressed Delete fails, and says the click was made", not r["ok"] and r.get("mismatch") and "Delete" in r["text"] and "Save" in r["text"] and "was made" in r["text"] and r["confirmation"]["ok"] is False, r)
    check("  the driver was asked to confirm, in its own words, and not with ours", named("click") == [dict(element_token="4", expected_label="Save")], did()); h.close()
    h = driver("0.91.0", dict(clicked_label="Save")); r = h.call("click", element_token="4", confirm_label="Save")
    check("the same click that pressed Save is fine", r["ok"] and r["confirmation"] == dict(checked=True, ok=True, reason="", label="Save") and not r.get("mismatch"), r); h.close()
    h = driver("0.91.0", dict(clicked_label="Mute", state_flipped=False)); r = h.call("click", element_token="4", confirm_label="Mute", expect_state_flip=True)
    check("a toggle that did not flip fails", not r["ok"] and r.get("mismatch") and "nothing changed" in r["text"] and named("click") == [dict(element_token="4", expected_label="Mute", expect_state_change=True)], (r, did())); h.close()
    h = driver("0.91.0", dict(clicked_label="Mute", state_before="off", state_after="on")); r = h.call("click", element_token="4", expect_state_flip=True)
    check("a toggle that flipped is fine", r["ok"] and r["confirmation"]["ok"], r); h.close()
    h = driver("0.91.0"); r = h.call("click", element_token="4", confirm_label="Save")
    check("a driver that says nothing about it is not taken as a yes", not r["ok"] and r.get("mismatch") and "did not say" in r["text"], r); h.close()
    h = driver("0.91.0"); r = h.call("click", element_token="4")
    check("a click that asks for nothing is as it was: no hint is sent, nothing is checked", r["ok"] and "confirmation" not in r and named("click") == [dict(element_token="4")], (r, did())); h.close()
    h = driver("0.86.0", dict(clicked_label="Delete")); r = h.call("click", element_token="4", confirm_label="Save")
    check("an old driver gets a plain click, and the result says that it was not checked", r["ok"] and r["confirmation"]["checked"] is False and "0.90.0" in r["confirmation"]["reason"] and named("click") == [dict(element_token="4")], (r, did())); h.close()

    # typing into several windows
    GO = [dict(window_id=1001, pid=0, text="one"), dict(window_id=1002, text="two", app_name="notepad.exe"), dict(window_id=1003, text="three", app_name="Calculator", title="Calculator")]
    h = driver("0.91.0"); r = h.parallel_type_windows(GO + [dict(window_id=2001, text="x", app_name="1Password.exe", title="1Password"), dict(window_id=2002, text="y", app_name="SecretApp.exe"),
                                                            dict(window_id=2003, text="z", app_name="Notepad", label="Password"), dict(window_id=2004, text="w", app_name="Notepad", password=True),
                                                            dict(window_id=2005, text="v", app_name="Windows Security"), dict(text="t"), dict(window_id=2007, text="")])
    typed = {a["window_id"]: a["text"] for a in named("type_text")}
    check("three ordinary windows are typed into, each with its own text", typed == {1001: "one", 1002: "two", 1003: "three"} and [x["ok"] for x in r["results"][:3]] == [True] * 3 and [x["window_id"] for x in r["results"][:3]] == [1001, 1002, 1003], (r, did()))
    check("  1Password, an app on his list, a password box (said by label or by flag), Windows Security, a text without a window and a window without text are all refused, each for itself",
          [x["refused"] for x in r["results"][3:]] == [True] * 7 and not r["ok"] and not any(x["ok"] for x in r["results"][3:]) and r["results"][3]["text"] and "1Password" in r["results"][3]["text"] and "SecretApp" in r["results"][4]["text"], r)
    check("  nothing was brought to the front, and no other call was made", {t for t, _ in did()} == {"type_text"} and all("delivery_mode" not in a for a in named("type_text")), did())
    h.close()
    h = driver("0.91.0"); r = h.parallel_type_windows([dict(window_id=2006, text="u", app_name="Bitwarden")])
    check("a password manager that he opened again ('not Bitwarden') is his to type into", r["ok"] and named("type_text") == [dict(window_id=2006, text="u")], (r, did())); h.close()
    h = driver("0.91.0"); r = h.parallel_type_windows([dict(window_id=3001, text="a", app_name="1Password"), dict(window_id=3002, text="b", app_name="SecretApp")])
    check("only private windows: nothing is typed and that is not ok", not r["ok"] and not did(), (r, did())); h.close()
    h = driver("0.90.0"); r = h.parallel_type_windows(GO[:2])
    check("a driver from 0.90 does it", r["ok"] and len(named("type_text")) == 2, (r, did())); h.close()
    h = driver("0.86.0"); r = h.parallel_type_windows(GO)
    check("an older driver is not used for it: every window is refused and says why", not r["ok"] and [x["refused"] for x in r["results"]] == [True] * 3 and "0.90.0" in r["results"][0]["text"] and not did(), (r, did())); h.close()
    h = driver("0.91.0"); check("no windows is not a success", not h.parallel_type_windows([])["ok"]); h.close()
    privacy.names = privacy.Names(HOME)            # the private list cannot be read: nothing is typed anywhere
    h = driver("0.91.0"); r = h.parallel_type_windows(GO)
    check("with a private list that cannot be read nothing is typed", not r["ok"] and all(x["refused"] for x in r["results"]) and not did(), (r, did())); h.close()
finally:
    privacy.names = real_names
    shutil.rmtree(HOME, ignore_errors=True)

print(f"{len(bad)} failed: {bad}" if bad else "all good")
sys.exit(bool(bad))
