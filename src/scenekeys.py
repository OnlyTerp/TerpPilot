"""Blender without its helper: the keys that a person uses there, a whole short row of them at once.

Blender draws all of its window itself and hears neither posted keys nor posted letters, so a planner that clicks at its boxes one by one gets nowhere: the boxes in the picture take no
text from it, and a menu shuts as soon as the pointer leaves. What works by hand works here too: the pointer over the scene and "s z 2 enter". The row goes out as real keys, only while
Blender is in front and he has let go of mouse and keyboard, and his hand on either ends it at once.
"""
import re

import chords
import native
import pc

GHOST = "GHOST_WindowClass"
TOKEN = re.compile(r'"([^"\n]{1,60})"|(\S+)')
MOST = 40
PADS = {f"numpad{n}": 96 + n for n in range(10)} | {"numpadperiod": 110, "numpad.": 110}
# These run scripts, paste what nobody has read, or leave the file
NEVER = {("alt", "p"), ("shift", "f4"), ("ctrl", "v"), ("ctrl", "q"), ("ctrl", "o"), ("ctrl", "n"), ("ctrl", "s"), ("ctrl", "shift", "s"), ("ctrl", "c"), ("alt", "f4"), ("shift", "f11"), ("ctrl", "shift", "alt", "c"), ("f12",), ("ctrl", "f12")}
# What F3 can find by its name and is not for a scene
FILES = re.compile(r"(?i)\b(?:save|open|revert|recover|quit|scripts?|python|console|text|install|link|append|import|export|preferences|factory|new|file|external|pack|purge|online|url|web|reload|add-?ons?|drivers?)\b")
TAKES_AWAY = re.compile(r"(?i)\b(?:delet\w+|remov\w+|get rid|clear|clean|trash|erase|scrap|ditch|drop|kill|lose|take\b.*\b(?:out|away)|throw|gone|l\u00f6sch\w*|entfern\w*|weg|borr\w+|elimin\w+|quita\w*)\b")


def fits(window):
    return bool(window) and not hasattr(window, "tap") and native.kind((getattr(window, "at", None) or {}).get("window_id") or 0) == GHOST


def note(window):
    """For the brain, while Blender is in front."""
    if not fits(window):
        return ""
    return ('\nBlender draws its window itself: set, type, key and menu do not reach it. Do what a person does with the keyboard, the whole row in one step: {"do":"scene","keys":"s z 2 enter"}. '
            'It is about what is selected, and the pointer goes over the scene by itself. Rows that are right:\n'
            'g x 3 enter (move 3 on x; - before a number is the other way); s 0.5 enter; s z 2 enter; r z 45 enter; shift+d x 3 enter (a copy, 3 to the right); f2 "Table" enter (name); x enter (delete); '
            'shift+a "cone" enter (add a mesh, light or camera by its name); f3 "shade smooth" enter (any command by its English name in the menus, when no key is known); tab (edit mode and back); a (all), alt+a (none); '
            'h (hide), alt+h (show all), numpad/ (only the selected, and back); ctrl+2 (subdivision surface, level 2); ctrl+a s (apply scale); shift+z (wireframe and back); numpad1 (front), numpad3 (right), numpad7 (top), numpad0 (camera), numpad5 (perspective); '
            'n (side panel), space (play and stop), shift+left (first frame), ctrl+z (undo).\n'
            'Something else than what is selected: first click its name in the list at the top right, then the row in the next answer. A number in a panel: {"do":"scene","id":12,"keys":"ctrl+a 200 enter"} with the number of its box, or "at":[412,300] in the picture; the box is double-clicked first. '
            'After each row look at the picture. When it shows what he wanted, end with done and no expect: the picture cannot be checked for words.')


def read(text):
    """[("keys", ({"shift"}, "d")), ("text", "Table")], or why not."""
    out = []
    for quoted, word in TOKEN.findall(str(text or "")):
        if quoted:
            if not quoted.isascii() or not quoted.isprintable():
                raise pc.Trouble("only plain letters can be typed there")
            out.append(("text", quoted))
            continue
        low = word.casefold()
        if low in PADS or low == "numpad/":
            out.append(("pad", PADS.get(low, 111)))
        elif re.fullmatch(r"-?\d*\.?\d+", low):
            out.append(("text", low))
        elif (got := chords.read(low)) and "win" not in got[0] and (tuple([x for x in ("ctrl", "shift", "alt") if x in got[0]]) + (got[1],)) not in NEVER:
            out.append(("keys", got))
        else:
            raise pc.Trouble(f"{word!r} is no key that is pressed in a scene")
    if not 0 < len(out) <= MOST:
        raise pc.Trouble('scene needs "keys", such as "r z 45 enter"')
    return out


VIEWS = {"n", "t", "home", "z"} | {f"shift+{x}" for x in ("z", "left", "right")}


def only_shows(step):
    """Do these keys change nothing but how the scene is shown?"""
    words = str(step.get("keys") or "").casefold().split()
    return bool(words) and step.get("id") is None and step.get("at") is None and all(x in VIEWS or x in PADS or x == "numpad/" for x in words)


def asks(row, order):
    """What to ask him before, or nothing."""
    named = [x for kind, x in row if kind == "text"]
    if any(FILES.search(x) for x in named) and ("keys", (frozenset(), "f3")) in row:
        return f"Run {', '.join(named)} in Blender"
    if any(kind == "keys" and x[1] in ("x", "delete") and not x[0] & {"ctrl", "alt"} for kind, x in row[:1]) or any(re.search(r"(?i)delete|remove|clear", x) for x in named):
        return "" if TAKES_AWAY.search(order) else "Delete what is selected in Blender"
    return ""


def serve(host, step, window):
    import deaf
    import gaming
    import physical
    if not fits(window):
        raise pc.Trouble("scene works only in Blender, while it is in front")
    row, me, hwnd = read(step.get("keys")), host.terppilot, window.at["window_id"]
    if (what := asks(row, host.order or host.goal or "")) and host.approve(what, str(step.get("keys"))) is not True:
        raise pc.Declined("he said no, so nothing was pressed")
    spot = None
    if step.get("id") is not None or step.get("at") is not None:
        import sight
        try:
            box = window.sight.spot(dict(target="the box", id=step.get("id"), at=step.get("at")), window.painted, window.eyes)["box"]
        except (ValueError, TypeError, AttributeError) as e:
            raise pc.Trouble(str(e)) from None
        spot = tuple(round(v) for v in sight.middle(window.sight.outer(box)))
        if why := native.unsafe_point(hwnd, *spot):
            raise pc.Trouble(why)
    deaf.quiet(me.check)
    if native.u.GetForegroundWindow() != hwnd:
        raise pc.Trouble("Blender hears keys only while it is in front, so nothing was sent. Bring it up first")
    gaming.keys_free()
    watch, codes = deaf.Watch(hwnd), lambda held, last: chords.number(held, last, hwnd)
    try:
        with physical.Session(hwnd, me.check) as hand:
            if spot:
                hand.click(*spot, count=2)
                hand.pause(.15)
            elif not over_scene(hwnd):
                hand.move(*middle(hwnd), True)
                hand.pause(.08)
            for kind, what in row:
                if kind == "text":
                    for letter in what:
                        held, code = codes(frozenset({"shift"} if letter.isupper() else ()), letter)
                        hand.chord([chords.HELD[x][0] for x in ("ctrl", "alt", "shift") if x in held] + [code])
                else:
                    held, code = ((), what) if kind == "pad" else codes(*what)
                    hand.chord([chords.HELD[x][0] for x in ("ctrl", "alt", "shift") if x in held] + [code])
                    hand.pause(.12 if kind == "keys" and len(what[1]) > 1 or kind == "keys" and what[0] else .04)        # a menu or a box has to come up before the next one
    except physical.DeliveryError as e:
        raise pc.Trouble(f"{e}. Some of the keys may have arrived. Look before going on")
    except ValueError as e:
        raise pc.Trouble(str(e))
    saw = watch.saw(1.5)
    return (f"Pressed {step.get('keys')}. " + ("Nothing in the picture changed, so it did not work, or it does not show" if saw is False else "The picture changed") +
            ". Look at it now: is it what he wanted? A menu or a box that is still open has to be ended with enter or escape.")


def middle(hwnd):
    x, y, right, bottom = native.inside(hwnd)
    return round(x + (right - x) * .4), round(y + (bottom - y) * .45)


def over_scene(hwnd):
    """Does the pointer rest on the big part in the middle? At the edges are the lists, the properties and the timeline, and there each key means something else."""
    at = native.under_mouse(hwnd)
    if not at:
        return False
    x, y, right, bottom = native.inside(hwnd)
    return x + (right - x) * .15 < at[0] < x + (right - x) * .7 and y + (bottom - y) * .15 < at[1] < y + (bottom - y) * .7
