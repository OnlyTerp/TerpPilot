"""The many ways people say one short command: each has to do just what the documented sentence does, at once and without a model. And what only sounds like it does nothing.

    python lab/ways_test.py            all of it, with said_test.py's stand-ins: no window, no sound
    python lab/ways_test.py timer      only the lines that have this in them"""
import os
import sys

ONLY, sys.argv = sys.argv[1:], sys.argv[:1]
import said_test as T
from soak_test import check, failed

WAYS = {
    "Set a timer for ten minutes for the pasta.": "gimme a ten minute timer for the pasta|set a fucking timer for ten minutes for the pasta|I need a timer for ten minutes for the pasta|yo set a timer for ten minutes for the pasta bro",
    "Remind me in half an hour to call Sam.": "gimme a reminder in half an hour to call Sam|I need a reminder in half an hour to call Sam|don't let me forget to call Sam in half an hour|make sure I remember in half an hour to call Sam",
    "Remind me at six to take the pizza out.": "gimme a reminder at six to take the pizza out|make sure I remember at six to take the pizza out|nudge me at six to take the pizza out|don't let me forget to take the pizza out at six",
    "Wake me at half past six.": "wake my ass up at half past six|I need to be up at half past six|I gotta be up at half past six",
    "Set an alarm for every weekday at 6:45.": "set a repeating alarm for weekdays at 6:45",
    "What time is it?": "can you tell me what time it is|do you know what time it is|could you tell me the time|tell me the time|time check|what the fuck time is it|yo got the time",
    "What's 17 times 23?": "yo what is seventeen times twenty three|what the fuck is 17 times 23|what's 17 times 23 bro",
    "What's 15 percent of 80?": "yo what is fifteen percent of eighty|what's 15 percent of 80 bro|what the hell is 15 percent of 80",
    "What's a 20 percent tip on $45?": "yo what's a twenty percent tip on forty five dollars|can you tell me what a 20 percent tip on $45 is|what's the tip on $45 at 20 percent|what's a 20 percent tip on $45 bro",
    "How many ounces in a pound?": "yo how many ounces are in a pound|how many ounces in a pound bro|how many fucking ounces in a pound",
    "Convert 5 miles to km.": "yo convert five miles to kilometers|convert 5 miles to km bro|convert 5 fucking miles to km",
    "72 Fahrenheit in Celsius.": "yo 72 degrees fahrenheit in celsius|72 fahrenheit in celsius bro|72 fucking fahrenheit in celsius",
    "How many days until Easter?": "yo how many days till easter|how many days until easter this year|how many days until easter bro|how many fucking days until easter",
    "What day is March 3rd?": "yo what day is march 3|can you tell me what day march 3rd is|what day is march 3rd bro|what the fuck day is march 3rd",
    "What's the date in three weeks?": "yo what's the date three weeks from now|can you tell me what the date is in three weeks|what's the date in three weeks bro|what's the date in three weeks' time|what the fuck's the date in three weeks",
    "How long until 5:30?": "yo how long till 5:30|how long until 5:30 today|how the fuck long until 5:30|how long until 5:30 bro",
    "Do I need an umbrella tomorrow?": "yo am I gonna need an umbrella tomorrow|do I need a fucking umbrella tomorrow",
    "When is sunset?": "can you tell me what time sunset is|what time does sunset happen|when the fuck is sunset",
    "Five more minutes on the pasta.": "the pasta needs five more minutes|gimme another five on the pasta|let the pasta go five more minutes|five more on the pasta|fucking give the pasta five more minutes|gimme five more minutes on the pasta|keep the pasta going for five more minutes",
    "Pause the timer.": "pause the timer for a second|fucking pause the timer|pause that shitty timer",
    "Carry on with the timer.": "carry on the timer|keep the timer going|let the timer run again|pick the timer back up|get the timer going again|fucking resume the timer",
    "How long is left on the timer?": "how long does the timer have left|time left on the timer|what's the time left on the timer|how many minutes are left on the timer|how long has the timer got left|how the fuck long is left on the timer",
    "What alarms do I have?": "yo what alarms do I have set|do I have any alarms set|tell me my alarms|are there any alarms set|read me my alarms|check my alarms|any alarms on|what the fuck alarms do I have",
    "Cancel my 7 am alarm.": "kill my 7 am alarm|get rid of my seven am alarm",
    "Quiet mode.": "stop talking|stop talking please|hey terp stop talking|quiet down|zip it|you talk too much|quiet please man|no talking thanks",
    "I'm back": "im back|we are back|im back man",
    "Goodbye.": "stop listening|okay stop listening|night terp|talk later|byebye",
    "Undo that.": "roll that back|undo the last action|undo that shit",
    "How are the agents doing?": "what's the status of the agents",
    "Who is waiting for me?": "who all need me",
    "Catch me up on Codex.": "update me on codex|catch me up on Codex's work",
    "What did the agents do today?": "what have the agents accomplished today|what'd the agents do today",
}
# Nothing of it happens at once: a story, a question, a no, another thing with the same word
NEAR = """how long do you boil pasta for|i set a timer for ten minutes for the pasta yesterday|is ten minutes enough for the pasta|remind me why i called sam|i was gonna call sam in half an hour but i forgot|remind me to call sam|don't wake me at half past six|i woke up at half past six|don't let me forget sam|i need to be up for it|make sure i remember sam
i already set an alarm for every weekday at 6:45|what time is it in tokyo|what time is my meeting|write 17 times 23 on the board|what's 17 times 23 plus the total here|leave a 20 percent tip on the receipt|what's a 20 percent tip on $45 with tax|convert 5 miles to a marathon plan|what day is my march 3rd meeting|how long until the 5:30 meeting
the pasta's been on for five minutes|five minutes on the pasta is not enough|did you pause the timer|don't pause the timer|restart the timer|what does my alarm sound like|how much time is left in the game|how long is left on the video|kill the lights|the pasta needs salt|keep the pasta going
don't say goodbye|don't stop listening|stop talking to sam|say bye to sam|you talk too much about sam|zip it up|zip it and send it|quiet down the music|roll that back to version two|undo the last action in photoshop|update me on codex later|catch me up on the meeting|what did codex say about the talk|did the agents finish the report|loop in sam|make the video loop in premiere|the time left on the clock is five minutes|night terp said hello|talk later to sam|cancel the timer on this page|pause the timer on the page""".replace("\n", "|").split("|")
FREE = {"id", "ids", "text", "of", "more", "aloud", "at", "on"}            # what is counted anew each time, or how he said it


def plain(steps):
    return [{k: v for k, v in x.items() if k not in FREE} if isinstance(x, dict) else x for x in steps]


def main():
    s = T.world()
    for same, ways in WAYS.items():
        if ONLY and not any(x in same + ways for x in ONLY): continue
        did, asked, _ = T.say(s, same, T.key(same)); want = did, plain(T.STEP); times = [{k: x[k] for k in ("at", "on") if k in x} for x in T.STEP if isinstance(x, dict)]
        check(f"the sentence itself: {same}", did and not asked, (did, asked))
        for t in ways.split("|"):
            did, asked, saw = T.say(s, t, T.key(same)); got = did, plain(T.STEP), [{k: x[k] for k in ("at", "on") if k in x} for x in T.STEP if isinstance(x, dict)]
            check(f"{same}  {t!r}", not asked and got == (*want, times), (did, T.STEP, "asked the model" if asked else ""))
    for t in NEAR:
        if ONLY and not any(x in t for x in ONLY): continue
        did, asked, _ = T.say(s, t, T.key("Pause the timer."))
        check(f"left alone: {t!r}", not did, T.STEP)
    check_veiled_about()
    print("all good" if not failed else f"{len(failed)} wrong")
    sys.stdout.flush(); os._exit(bool(failed))


def check_veiled_about():
    import tempfile, time, threading
    from pathlib import Path
    from types import SimpleNamespace
    import agents, privacy
    from agent_connect.hub import Hub

    host = SimpleNamespace(data=Path.cwd(), push=lambda **kw: None, log=lambda *a, **kw: None,
                           say=lambda *a, **kw: None, know=lambda *a, **kw: None)
    a = agents.Agents(host, Hub({}))
    old_names = privacy.names
    try:
        with tempfile.TemporaryDirectory() as tmp:
            privacy.names = privacy.Names(Path(tmp) / "private.txt")
            privacy.names.add("Secret")
            now = time.time()
            priv = dict(app="codex", id="p1", title="Secret", state="working", status="open", updated=now, extra="")
            pub = dict(app="codex", id="v1", title="Public", state="done", status="open", updated=now, extra="")
            assert a.veiled(priv) and not a.veiled(pub)
            a.open[("codex", "p1", 1)] = dict(conv=priv, what="answer", since=now - 30, gone=threading.Event(), later=False)
            check("veiled wait is hidden from about() and told_back()",
                  a.about("codex") == ([], []) and a.about("secret") == ([], []) and a.told_back("did codex answer yet") is None,
                  (a.about("codex"), a.about("secret"), a.told_back("did codex answer yet")))
            a.open.clear()
            a.answers[("codex", "p1")] = dict(conv=priv, text="Private answer.", at=now, pos=0, heard=False, told=now, reply_id=1)
            a.answers[("codex", "v1")] = dict(conv=pub, text="Visible answer.", at=now, pos=0, heard=False, told=now, reply_id=2)
            step = a.told_back("what did codex say")
            check("veiled answer does not collide with visible answer in same app",
                  step is not None and step.get("act") == "more" and step.get("of") == ["codex", "v1"], step)
    finally:
        privacy.names = old_names
        a.close()


if __name__ == "__main__":
    main()
