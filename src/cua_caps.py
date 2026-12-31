"""What the installed Cua Driver can do, and the rules about what it must never be asked to do on its own.

- parse_version() and Capabilities say which of the newer driver features this version has. Nothing here starts a driver or talks to one.
- A driver from 0.91 can dismiss the PC's own security prompts (UAC, SmartScreen, Gatekeeper, permission dialogs). That is never done on a plan's say-so:
  is_security_prompt_tool() finds such a request and Hands.call() refuses it unless the caller passes approved_security_prompt=True.
- build_excluded_apps_policy() turns his private list and the password managers into what a driver from 0.89 keeps out of every picture and every click.
  It is a second fence: privacy.Names still decides in TerpPilot itself, whatever version the driver is.
- verify_click_confirmation() reads what a driver from 0.90 says it pressed. clamp_to_monitor() says which screen a point is on, and refuses a point that is on none.
"""
import math
import re
from dataclasses import dataclass

# the password managers (and Windows' own security app) that are never read, pictured or typed into, whatever else he lists
PASSWORD_MANAGERS = ("1Password", "Bitwarden", "KeePass", "KeePassXC", "Dashlane", "LastPass", "NordPass", "ProtonPass", "Windows Security")

# feature -> (first driver version that has it, whether using it needs his explicit yes every time)
FEATURES = dict(
    excluded_apps_policy=((0, 89, 0), False),
    capture_filter=((0, 89, 0), False),
    click_confirmation=((0, 90, 0), False),
    parallel_bg_type=((0, 90, 0), False),
    multi_monitor=((0, 90, 0), False),
    security_prompt_dismiss=((0, 91, 0), True),
)
SYNC_TOOL = "set_excluded_apps"       # the one tool that takes the exclusion policy and the capture filter together


def parse_version(text):
    """"0.91.0" -> (0, 91, 0). "0.91" -> (0, 91, 0). "cua-driver 0.91.0-rc1" -> (0, 91, 0). Anything without numbers, such as "?" -> (0, 0, 0)."""
    m = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(text or ""))
    return tuple(int(x or 0) for x in m.groups()) if m else (0, 0, 0)


@dataclass(frozen=True)
class Feature:
    name: str
    since: tuple
    supported: bool
    requires_explicit_approval: bool


@dataclass(frozen=True)
class Capabilities:
    version: tuple
    features: dict
    tools: frozenset = None             # the tool names the driver listed, when somebody asked it. None: not known

    @classmethod
    def from_version(cls, version, tools=None):
        """version: the text the driver gave at its start, or a parsed tuple. tools: its tool names, if known."""
        v = tuple(version) if isinstance(version, (tuple, list)) else parse_version(version)
        return cls(v, {n: Feature(n, since, v >= since, approval) for n, (since, approval) in FEATURES.items()}, None if tools is None else frozenset(map(str, tools)))

    def has(self, feature):
        return self.features[feature].supported

    def needs_approval(self, feature):
        """Does this feature need his explicit yes each time? True for security_prompt_dismiss, also on a driver that does not have it yet."""
        return self.features[feature].requires_explicit_approval

    def has_tool(self, name):
        return self.tools is None or name in self.tools

    excluded_apps_policy = property(lambda self: self.has("excluded_apps_policy"))
    capture_filter = property(lambda self: self.has("capture_filter"))
    click_confirmation = property(lambda self: self.has("click_confirmation"))
    parallel_bg_type = property(lambda self: self.has("parallel_bg_type"))
    multi_monitor = property(lambda self: self.has("multi_monitor"))
    security_prompt_dismiss = property(lambda self: self.has("security_prompt_dismiss"))


# ---- security prompts: never on its own ---------------------------------------
_PROMPT = re.compile(r"security_prompt|system_(?:security_)?(?:prompt|dialog)|(?:permission|consent|elevation|uac)_(?:prompt|dialog)|"
                     r"(?:dismiss|bypass|approve|allow|accept|grant|confirm|click_through|skip)_(?:uac|smartscreen|gatekeeper|tcc|consent|elevation|security|system|permission|os_prompt)|"
                     r"(?:^|_)(?:uac|smartscreen|gatekeeper|tcc)(?:_|$)")
_RUN = re.compile(r"securityprompt|systemprompt|permissiondialog|consentprompt|elevationprompt|uacprompt|uacdialog|smartscreen|gatekeeper|(?:dismiss|bypass|approve|allow|grant|accept)(?:uac|tcc)|(?:uac|tcc)(?:dismiss|bypass|approve|allow|accept)")        # when words are run together
_ACTION_KEYS = ("action", "command", "op", "operation", "kind", "type", "prompt_kind", "prompt_type", "dialog_kind", "mode", "method")
_FLAG_KEYS = ("security_prompt", "dismiss_security_prompt", "dismiss_uac", "bypass_gatekeeper", "approve_tcc", "allow_permission_dialog")


def _snake(text):
    return re.sub(r"[^a-z0-9]+", "_", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(text or "")).casefold()).strip("_")


def _asks(text):
    return bool(_PROMPT.search(_snake(text)) or _RUN.search(re.sub(r"[^a-z0-9]", "", str(text or "").casefold())))


def is_security_prompt_tool(tool, args=None):
    """Is this the driver being asked to dismiss, approve or get past one of the PC's own security prompts? Fail-closed: any such name or action counts, in any spelling.
    Only the tool, and the keys that name an action, are looked at: text that is typed or a label that is clicked is not a request."""
    if _asks(tool):
        return True
    args = args if isinstance(args, dict) else {}
    if any(args.get(k) for k in _FLAG_KEYS):
        return True
    return any(isinstance(v := args.get(k), str) and _asks(v) for k in _ACTION_KEYS)


# ---- apps the driver keeps out ------------------------------------------------
_SITE = re.compile(r"(?i)^(?:https?://)?(?:www\.)?(?:[\w-]+\.)+(?!exe$)[a-z]{2,}/?$")
norm = lambda text: re.sub(r"[^a-z0-9]+", "", re.sub(r"(?i)\.exe$", "", str(text or "").strip()).casefold())


def excluded_names(private_names=(), free=()):
    """His list and the password managers as one list of app names, without doubles. Sites on his list are left out: the driver knows programs, and privacy.Names holds the sites.
    free: managers that he has opened again ("not Bitwarden"). Raises ValueError when private_names is a text: one name per item."""
    if isinstance(private_names, str):
        raise ValueError("private_names must be a list of names")
    if hasattr(private_names, "all"):                       # a privacy.Names
        private_names = private_names.all()
    opened = {n for x in free if (n := norm(x))}
    seen, out = set(), []
    for name in [*(" ".join(str(x).split()) for x in private_names if x), *(m for m in PASSWORD_MANAGERS if not any(norm(m).startswith(o) for o in opened))]:
        key = norm(name)
        if key and key not in seen and not name.startswith("#") and not _SITE.match(name):
            seen.add(key)
            out.append(name)
    return out


def build_excluded_apps_policy(private_names=(), free=(), pids=()):
    """The policy a driver from 0.89 is given: one document for ExcludedAppsPolicy (refuse to read or press these apps) and one for CaptureFilter (never put them in a picture).
    The password managers are in it whatever he listed. pids: processes of these apps that run right now."""
    names = excluded_names(private_names, free)
    pids = sorted({int(p) for p in pids})
    return dict(excluded_apps=dict(preset="sensitive", exclude_bundle_ids=names, exclude_pids=pids, fail_closed=True),
                capture_filter=dict(exclude_bundle_ids=list(names), exclude_pids=list(pids), include_window_ids=[]))


def is_excluded(app, names):
    """Is this program one of those names? "1Password.exe" is "1Password"; "1Password 8" is not another program."""
    key = norm(app)
    return bool(key) and any(key == norm(n) for n in names)


# ---- clicks that say what they pressed ---------------------------------------
@dataclass(frozen=True)
class Confirmation:
    ok: bool
    reason: str = ""
    label: str = None
    flipped: bool = None

    def __bool__(self):
        return self.ok


def _label(text):
    return " ".join(re.sub(r"(?:\u2026|\.\.\.)\s*$", "", str(text or "").replace("&", "")).casefold().split())


def verify_click_confirmation(result, expected_label=None, expect_state_flip=False):
    """Did a click of a driver from 0.90 press what was meant? result: what the driver sent back for the click, as a dict or its "data". The driver says
    confirmation={clicked_label, state_flipped} (or state_before and state_after). Nothing asked for: ok. Something asked for and not said: not ok."""
    if not expected_label and not expect_state_flip:
        return Confirmation(True)
    data = result if isinstance(result, dict) else {}
    seen = data.get("confirmation")
    if not isinstance(seen, dict) and isinstance(data.get("data"), dict):
        seen = data["data"].get("confirmation")
    if not isinstance(seen, dict):
        return Confirmation(False, "the driver did not say what it pressed")
    label = next((seen[k] for k in ("clicked_label", "label", "element_label") if isinstance(seen.get(k), str)), None)
    flipped = seen.get("state_flipped", seen.get("state_changed"))
    if flipped is None and "state_before" in seen and "state_after" in seen:
        flipped = seen["state_before"] != seen["state_after"]
    if expected_label and label is None:
        return Confirmation(False, "the driver did not say which control it pressed", None, flipped)
    if expected_label and _label(label) != _label(expected_label):
        return Confirmation(False, f"it pressed \"{label}\", not \"{expected_label}\"", label, flipped)
    if expect_state_flip and flipped is not True:
        return Confirmation(False, "nothing changed after the click" if flipped is False else "the driver did not say whether anything changed", label, flipped)
    return Confirmation(True, "", label, flipped)


# ---- several screens ----------------------------------------------------------
class OffScreen(ValueError):
    """The point is on none of the screens."""


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    monitor: int                        # its place in the list that was given


def _box(m):
    """(left, top, right, bottom) from that, or from {left, top, right, bottom} or {x, y, width, height}."""
    if isinstance(m, dict):
        if "right" in m:
            m = m["left"], m["top"], m["right"], m["bottom"]
        else:
            m = m["x"], m["y"], m["x"] + m["width"], m["y"] + m["height"]
    left, top, right, bottom = m
    return left, top, right, bottom


def clamp_to_monitor(x, y, monitors):
    """Which screen has this point of the whole desktop, whose left and top can be negative? Point(x, y, monitor). A point that is on none raises OffScreen:
    it is never pulled to the nearest edge, and never to (0, 0), because a click that lands somewhere else than meant is worse than none.
    monitors: boxes (left, top, right, bottom), right and bottom not included."""
    if isinstance(x, bool) or isinstance(y, bool) or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (x, y)):
        raise OffScreen(f"({x!r}, {y!r}) is not a point")
    boxes = [_box(m) for m in monitors]
    for i, (left, top, right, bottom) in enumerate(boxes):
        if left <= x < right and top <= y < bottom:
            return Point(x, y, i)
    raise OffScreen(f"({x}, {y}) is on none of the {len(boxes)} screens")
