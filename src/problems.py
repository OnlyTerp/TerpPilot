"""The problems that the bar can name, in one table: how the sentence begins, and the one button that helps. The sentences themselves are written where they happen.

    button(text)    what the bar gets beside such a sentence: {"page": ...} or {"fix": ...}. {} for everything else
    equip(m)        the same for a message to the bar that says something went wrong and has no button yet

A button only opens or repeats something that he could press himself: a page of the settings or of the panel, a sign-in, Windows' page for the microphone, the box to type in, the start.
None of them allows, sends or deletes anything.
"""
import re
from collections import namedtuple

Problem = namedtuple("Problem", "name says to example")

# What each button is called on the bar. A page of the panel that is no settings page is "Show"
LABELS = dict(type="Type", windows="Settings", claude="Sign in", chatgpt="Sign in", key="Set key", again="Try again")
FIXES = "claude", "chatgpt", "key", "again"

BRAIN, VOICE, WHO = "settings/brain", "settings/voice", r"(?:[^.\n]{1,60}?)"
TABLE = [Problem(name, re.compile(says), to, example) for name, says, to, example in (
    # signed out
    ("claude out", r"Claude is signed out", "claude", "Claude is signed out on this PC. Sign in to Claude Code, then ask me again."),
    ("chatgpt out", r"ChatGPT is signed out", "chatgpt", "ChatGPT is signed out. Sign in once, then press Talk."),
    ("chatgpt billed", r"Codex (?:runs on an API key|is signed in with a key)", "chatgpt", "Codex runs on an API key now. Sign in, or each call costs"),
    ("claude billed", r"Claude is billed to your API key", BRAIN, "Claude is billed to your API key, not to your plan"),
    # the model
    ("plan used", rf"Your {WHO} plan is used up", BRAIN, "Your Claude plan is used up for now. It resets 3pm. Ask me again then."),
    ("no credit", rf"Your {WHO} account has no credit left|There is no credit left for this key", BRAIN, "Your Claude account has no credit left. Add some, or choose another brain in the settings."),
    ("country", rf"{WHO} does not work in this country", BRAIN, "Claude does not work in this country. Choose another brain in the settings."),
    ("no such model", rf"Your {WHO} plan does not have the model I use|{WHO} has no model called ", BRAIN, "Ollama has no model called qwen3:8b. Check its name against the server's model list in Settings under Planning."),
    ("not let in", rf"{WHO} does not let (?:this account in|me in|this key do that)", BRAIN, "Claude does not let this account in. Sign in to Claude Code with another one, or choose another brain in the settings."),
    ("wrong key", rf"{WHO} did not accept the key\b", BRAIN, "OpenRouter did not accept the key. Put the right one into OPENROUTER_API_KEY, then start me again."),
    ("not understood", rf"{WHO} does not take what I send it", BRAIN, "Your model server does not take what I send it. Check the server address and chat model in Settings under Planning."),
    ("no server", rf"{WHO} does not answer\. Is it running|I cannot reach {WHO}, so only short commands work", BRAIN, "Ollama does not answer. Is it running?"),
    ("no memory", r"There is not enough memory for ", BRAIN, "There is not enough memory for qwen3:32b. Close other programs, or choose a smaller model."),
    ("chat template", rf"{WHO} cannot use the chat template of ", BRAIN, "LM Studio cannot use the chat template of qwen3. Choose another model in the settings."),
    ("spare", r"Your spare model does not work", BRAIN, "Your spare model does not work: Ollama does not answer."),
    # hearing and talking
    ("voice used", r"Your plan's voice is used up", VOICE, "Your plan's voice is used up. Choose another one"),
    ("voice missing", r"Codex is missing\. Choose another voice", VOICE, "Codex is missing. Choose another voice"),
    ("voice tools", r"Codex kept its own tools on", VOICE, "Codex kept its own tools on. Choose another voice"),
    ("ears", r"My ears on this PC did not start", "type", "My ears on this PC did not start. You can type to me"),
    ("microphone blocked", r"Windows blocked the microphone", "windows", "Windows blocked the microphone. Allow it in Settings, then try again."),
    ("start phrase", r"The start phrase needs a speech model", "settings/ears", "The start phrase needs a speech model on this PC, and there is none"),
    # what he had going
    ("cut off", r"I was closed in the middle of ", "routines", "I was closed in the middle of 2 things. Nothing goes on by itself"),
    ("message kept", rf"{WHO} is open again, and I still have your message", "agents", "Codex is open again, and I still have your message. Which chat is it for?"),
    # the start
    ("no key", r"Your key is missing", "key", "Your key is missing"),
    ("start broke", r"(?:Something in me broke|The model (?:took too long|gave no answer))\b", "again", "The model took too long"),
)]


def button(text):
    to = next((p.to for p in TABLE if p.says.match(str(text or ""))), "")
    return {} if not to else {"fix": to} if to in FIXES else {"page": to}


WRONG = ("error", "fail", "failed")


def equip(m):
    """Only what the program says of itself. An answer or a page can hold the same words, and is no problem of ours."""
    if m.get("page") or m.get("fix") or not (m["t"] in ("note", "failed") or m["t"] == "result" and m.get("status") in WRONG):
        return m
    got = button(m.get("text") or m.get("why"))
    if got.get("fix") in ("key", "again"):      # those belong to a start that did not work out
        return m
    m.update(got)
    return m
