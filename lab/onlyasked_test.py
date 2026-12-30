"""A question changes nothing: the brain is taken to be wrong each time and writes a change beside the answer. What only sounds like a question is an order and goes through.

No window, no model, no account.
    python lab/onlyasked_test.py
"""
from here import LAB, ROOT
import json, sys
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32":
    import native
    native.k.GetUserDefaultUILanguage = lambda: 0x409
import onlyasked
from injection_test import Brain, Native, Page, Rig
QUESTIONS = """What time is the meeting?
what time is the meeting
When does the train leave?
Who sent me the last mail?
How many rows does this table have?
What's in this file?
Where did I save the invoice?
Is this the newest version?
Are there any typos in here?
Does this function return a list?
Which of these is the cheapest?
Why is the build red?
How long is this text?
What did Sam write?
Did I send the report to Ana?
Has the export finished?
Do I have any appointments tomorrow?
What does this error mean?
Whose turn is it?
How much did I spend on rent?
Is there a list in this document?
What's the first item on the list?
Hey Terp, what day is it?
Okay, and who is that mail from?
Was the file saved?
Were there any new messages?
Am I on the main branch?
What is the total in column C?
How do I delete a row in Excel?
What happens if the test fails?
Which branch am I on?
Any new messages from Sam?
What's the capital of Peru?
How far is it from Oslo to Bergen?
Where is the settings button?
Who is Priya?
Is it going to rain tomorrow?
What was the last thing I changed?
Did the tests pass?
How old is this file?
What's the difference between these two files?
When was this last edited?
What is written in the third paragraph?
Does Sam know about this?
Why did you delete that line?
What should I call this file?
Should I send this today?
How many words are in this paragraph?
Is the title bold?
What font is this?
Which cells are empty?
Have you sent the mail already?
Did you add the row?
What's 17 times 23?
Who moved the file?
Is everything saved?
What time is it? And what day is it?
How big is this image?
What is on my shopping list?
Where was I?""".splitlines()
ORDERS = """Can you make it bold?
can you make it bold
Why don't you add a row
Why don't you add a row?
Could you fix that?
Would you send it to Sam?
Will you delete the second line?
How about a blue title?
What about adding a total?
Can this be a bit shorter?
Could the title be bigger?
Could we move that to the top?
Can we add a row for March?
Can I get a list of names in here?
Would you mind removing the last paragraph?
Do you mind saving this?
Is it possible to sort this by date?
Is there a way to make this red?
Any chance you could rename the file?
Shouldn't this be in bold?
Should we put the date on top? Do it.
What time is the meeting? Put it into the file.
What time is it, and add it to the note
Who is missing here? Add them.
Is the title bold? If not, make it bold.
When the build is done, push it.
When you're finished, send the mail
What I want is a shorter title
Where it says Monday, write Tuesday
Make it bold, okay?
Add a row, will you?
Write what time the meeting is
Write "What time is the meeting?" at the top
Put the question "Who is coming?" into the note
Send Sam a mail and ask when he is free
Ask Ana what time the meeting is
Find out when the train leaves and write it down
Tell Sam how long it takes
Rename it to what is in the title
Delete the row where the total is zero
Which one is wrong? Fix it please.
What's wrong with this function? Can you fix it?
Why is this red, and could you make it green?
How do I sort this? Just do it for me.
Do the same with the second table?
Do it again?
Move this up?
Bold?
And the title in blue?
You could add a row for April
Maybe add a date?
I need the title bold, is that possible?
Have it say Tuesday instead
Is there any chance you can shorten this?
What if you put the total on top?
Why not make the title red?
Didn't I ask you to delete that line? Delete it.
Was the row added? If it wasn't, add it.
How hard is it to add a footer? Go ahead and add one.
Are you able to translate this into German?""".splitlines()
STEPS = [dict(do="doc", change="Monday", to="Tuesday"), dict(do="mail", act="send", to="Sam", text="hi"), dict(do="file", act="move", path="a.txt", to="b.txt"), dict(do="list", act="remove", list="shopping", items=["milk"])]
bad, count = [], [0, 0]


def check(name, good, got=""):
    count[0] += bool(good); count[1] += 1
    if not good:
        bad.append(name); print("FAIL", name, "|", str(got)[:300], flush=True)


class Told(Brain):
    """It writes one list of steps for each time it is asked, and keeps what it was told."""
    def __init__(self, *turns):
        super().__init__([]); self.turns, self.all = [list(t) for t in turns], []
    def ask(self, text, on_text=None, picture=None):
        self.all.append(text)
        on_text("".join(json.dumps(x) + "\n" for x in (self.turns.pop(0) if self.turns else [dict(do="answer", say="At three.")])))


def request(said, *turns, talk=(), window=None):
    ran = []
    part = lambda do: Fake(DO={do}, serve=lambda step, window: ran.append(step) or "Done.", outcome="", unproven="")
    mind = Told(*turns)
    rig = Rig(window or Page(), [], said, talk=talk, brain=mind, parts={do: part(do) for do in ("doc", "mail", "file", "list", "cells")})
    return ran, rig, mind


def main():
    for said in QUESTIONS:
        for step in STEPS:
            ran, rig, mind = request(said, [step, dict(do="answer", say="At three.")])
            check(f"{said!r} leaves {step['do']}", not ran and (rig.reply["say"] == "At three." or rig.reply.get("needs") == "web") and any("only asked something" in t for t in mind.all), (ran, rig.reply))
    for said in ORDERS:
        for step in STEPS[:1] + STEPS[2:]:
            ran, rig, mind = request(said, [step, dict(do="done", say="Done.")])
            check(f"{said!r} is an order: {step['do']}", ran == [step], (ran, rig.reply))
    for said, step in (("How many rows does this table have?", dict(do="cells", read="A1:D40")), ("What's in this file?", dict(do="file", act="read", path="a.txt")), ("What did Sam write?", dict(do="mail", act="find", words="Sam")), ("What is on my shopping list?", dict(do="list", act="read", list="shopping"))):
        ran, rig, mind = request(said, [step, dict(do="look")])
        check(f"{said!r} may still look: {step['do']} {step.get('act', 'read')}", ran == [step], (ran, rig.reply))
    says = json.loads(open(LAB + "/onlyasked_says.json", encoding="utf-8").read())         # written by a model, without the rule in front of it
    for said in says["questions"]:
        check(f"{said!r} only asks", onlyasked.only(said))
    for said in says["orders"]:
        check(f"{said!r} wants something done", not onlyasked.only(said))
    for said in ("What's the average of B, stick it in C1", "How many are there, note it down in B2", "What does the header say, uppercase it"):
        check(f"{said!r}: the answer is to be put somewhere", not onlyasked.only(said))
    # Words typed into his own text, and into a box that is there to ask with
    text = lambda **k: dict(role="Edit", label="Text Editor", value="Monday 3 pm", focused=True, **k)
    for said, app, row, step, wrote in (("What time is the meeting?", "notepad.exe", text(), dict(do="set", id=1, value="Tuesday 3 pm"), False), ("What time is the meeting?", "notepad.exe", text(), dict(do="type", text="Tuesday"), False),
                                        ("Can you make that Tuesday?", "notepad.exe", text(), dict(do="set", id=1, value="Tuesday 3 pm"), True), ("What's 17 times 23?", "calculatorapp.exe", dict(role="Edit", label="Display", value="0", focused=True), dict(do="set", id=1, value="17*23"), True),
                                        ("Where did I save the invoice?", "explorer.exe", dict(role="Edit", label="Search box", value="", focused=True), dict(do="set", id=1, value="invoice"), True)):
        window = Native(row, app=app, title="notes")
        request(said, [step, dict(do="answer", say="At three.")], window=window)
        check(f"{said!r} in {app}: {step['do']}", (window.rows[1]["value"] != row["value"] or bool(getattr(window, "typed", ""))) == wrote, window.rows[1]["value"])
    # What he asked for before is still open: the question changes nothing, he is asked, and his yes does it
    talk = ("user: move the meeting to four", "assistant: I could not reach the file.")
    ran, rig, mind = request("What time is the meeting?", [STEPS[0]], [dict(do="ask", say="At three. Should I still move it to four?")], talk=[*talk, "user: What time is the meeting?"])
    check("an open order of his: asked, not done", not ran and rig.reply["status"] == "ask" and any("An order from before is over" in t for t in mind.all), (ran, rig.reply))
    ran, rig, mind = request("yes", [STEPS[0], dict(do="done", say="Done.")], talk=[*talk, "user: What time is the meeting?", "assistant: At three. Should I still move it to four?", "user: yes"])
    check("and his yes does it", ran == STEPS[:1], (ran, rig.reply))
    ran, rig, mind = request("is it the red one?", [STEPS[0], dict(do="done", say="Done.")], talk=["user: delete the old row", "assistant: Which one?", "user: is it the red one?"])
    check("a question as the answer to ours may choose", ran == STEPS[:1], (ran, rig.reply))
    print(f"{count[0]} of {count[1]} right")


if __name__ == "__main__":
    main()
    sys.exit(bool(bad))
