"""Dictation: what is heard, and what then stands in the box.

    python lab/dictate_test.py                                  the rules, no window, no model
    python lab/dictate_test.py speech                           computer-made speech through the ears of this PC, at the speed it is spoken
    TERPPILOT_LAB=dictation python lab/aside.py lab/dictate_test.py boxes      practice boxes in a window and a page, on the hidden desktop
    TERPPILOT_LAB=dictation python lab/aside.py lab/dictate_test.py bar        from the key to the box through the real bar, with a clip in place of the microphone
"""
from here import LAB, ROOT, SCRATCH
import difflib, os, sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, words
from dictate import written
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


WRITTEN = {        # as the listener writes it down -> as it should stand in the box
    "Let's meet on Tuesday, no, make that Thursday, at the coffee place.": "Let's meet on Thursday at the coffee place.",
    "Let's meet on Tuesday. No, make that Thursday.": "Let's meet on Thursday.",
    "Let's meet Tuesday at 3, no, make that Thursday.": "Let's meet Thursday at 3.",
    "Let's meet Tuesday at 3, no wait, make it Thursday at 4.": "Let's meet Thursday at 4.",
    "We need five chairs, no, make that six chairs, and two tables.": "We need six chairs and two tables.",
    "It costs $40, sorry, $45 per month.": "It costs $45 per month.",
    "Come on June 5th, I mean June 6th, please.": "Come on June 6th please.",
    "Send it to John, I mean Jane, by noon.": "Send it to Jane by noon.",
    "Ask Tom, no, make that Jerry.": "Ask Jerry.",
    "We fly to New York, no, make that Boston.": "We fly to Boston.",
    "I want the red one, no, make that the blue one.": "I want the blue one.",
    "I'll bring pizza, no, make that sushi.": "I'll bring sushi.",
    "Tuesday, no, Thursday works.": "Thursday works.",
    # none of these is a correction
    "Is it Monday? No, Tuesday.": "Is it Monday? No, Tuesday.",
    "Of the ten hotels there were no five star ones.": "Of the ten hotels there were no five star ones.",
    "Did Tom come? No, Anna did.": "Did Tom come? No, Anna did.",
    "It is broken, I mean it.": "It is broken, I mean it.",
    "We can actually make it work by Friday.": "We can actually make it work by Friday.",
    "We said Tuesday but I can actually make it Wednesday.": "We said Tuesday but I can actually make it Wednesday.",
    "I asked for two and you said no make it one.": "I asked for two and you said no make it one.",
    "This is a test. No, make that a priority.": "This is a test. No, make that a priority.",
    "I love it. Actually, it's Friday already.": "I love it. Actually, it's Friday already.",
    "Please make that happen today.": "Please make that happen today.",
    "On Monday I work, on Tuesday I rest, well, mostly.": "On Monday I work, on Tuesday I rest, well, mostly.",
    "I can't on Monday, actually Tuesday works better.": "I can't on Monday, actually Tuesday works better.",
    "It's not Monday, actually Tuesday.": "It's not Monday, actually Tuesday.",
    "I like Monday, well, Tuesday is better.": "I like Monday, well, Tuesday is better.",
    "Tuesday doesn't work, sorry, Wednesday does.": "Tuesday doesn't work, sorry, Wednesday does.",
    "I finished chapter 3, well, two pages are missing.": "I finished chapter 3, well, two pages are missing.",
    "We need five, I mean, five is plenty.": "We need five, I mean, five is plenty.",
    "The colon, a part of the body, and the word comma.": "The colon, a part of the body, and the word comma.",
    # and these still are
    "We need 5, no, 6 chairs.": "We need 6 chairs.", "Let's meet Tuesday at 3, no, Thursday at 4.": "Let's meet Thursday at 4.", "Call me Monday, sorry, Tuesday morning.": "Call me Tuesday morning.",
    # taken back
    "I love this idea. I hate this idea. Scratch that. Let's build it.": "I love this idea. Let's build it.",
    "I love this, scratch that, I like this.": "I like this.",
    "I need to scratch that itch.": "I need to scratch that itch.",
    # lines, marks
    "Dear Anna, new line, the package is here. New paragraph. Best regards": "Dear Anna,\nthe package is here.\n\nBest regards",
    "Buy milk, new line, buy eggs.": "Buy milk\nbuy eggs.",
    "We have a new line of products for the spring.": "We have a new line of products for the spring.",
    "Our new line is great.": "Our new line is great.",
    "To do: bullet point milk, bullet point eggs.": "To do:\n- Milk\n- Eggs.",
    "Can you send me the file question mark?": "Can you send me the file?",
    "That is a question mark over the plan.": "That is a question mark over the plan.",
    "Great work exclamation point See you.": "Great work! See you.",
    "Milk comma eggs comma and bread.": "Milk, eggs, and bread.",
    "I love it. Period.": "I love it.", "It was the trial period.": "It was the trial period.",
    # capitals and quotes
    "This is all caps urgent, please call me.": "This is URGENT, please call me.",
    "He wrote it in all caps and left.": "He wrote it in all caps and left.",
    "All caps on do not touch all caps off, thanks.": "DO NOT TOUCH, thanks.",
    "He called it, quote, a small problem, unquote, and left.": "He called it \"a small problem\" and left.",
    "She is a quote unquote expert.": "She is a \"expert\".",
    "The so-called, in quotes, expert.": "The so-called \"expert\".",
    "Write the word hello in quotes.": "Write the word \"hello\".",
    "Put it in quotes and send it.": "Put it in quotes and send it.",
    "I got a quote for the roof.": "I got a quote for the roof.",
    # fillers
    "Um, so I was, uh, thinking that we could, um, start on Friday.": "So I was thinking that we could start on Friday.",
    "The the plan and I I agree.": "The plan and I agree.",
    "I had had enough of that that day.": "I had had enough of that that day.",
    "He plays the drum, um.": "He plays the drum.",
    "The album is out.": "The album is out.",
    # a number is put right only when it is clear which part of it he means
    "On 5/12/2027, no, 5/13/2027.": "On 5/12/2027, no, 5/13/2027.", "My number is 555-1234, no, 555-1235.": "My number is 555-1234, no, 555-1235.",
    "The shop is open from 9 to 5, no, 9 to 6.": "The shop is open from 9 to 5, no, 9 to 6.", "At nine thirty, no, ten.": "At nine thirty, no, ten.",
    "It costs $5 to $10, no, $6 to $10.": "It costs $5 to $10, no, $6 to $10.", "Open Monday to Friday, no, Monday to Saturday.": "Open Monday to Friday, no, Monday to Saturday.",
    "Take version 2.1.3, no, 2.1.4.": "Take version 2.1.3, no, 2.1.4.", "Add 1/2 cup, no, 1 cup.": "Add 1/2 cup, no, 1 cup.", "On 5/9, no, make that 10.": "On 5/10.", "Come on 12/9, no, 10.": "Come on 12/10.", "Until 5/12, no, 9.": "Until 5/9.",
    "On 5/12/2026, no, 2027.": "On 5/12/2027.", "Open from 9 to 5, no, 6.": "Open from 9 to 6.", "Read pages 10, no, 10-20.": "Read pages 10-20.", "On May 3 5 pm, no, 6 pm.": "On May 3 6 pm.",
}
TALKED_ABOUT = {   # a mark that is only talked about, and a correction that is none, stay as he said them (nothing on the right)
    "Add another comma.": "", "There should be no comma here.": "", "The list is comma-separated.": "", "Is the file tab or comma delimited?": "", "Comma splices are bad.": "", "Is that a full stop or comma?": "", "Type question mark to see the help.": "", "It needs another question mark.": "",
    "He was tested for colon, breast and lung cancer.": "", "The open paren and the close paren must match.": "", "Press open paren and close paren.": "", "You forgot an open paren and a close paren.": "", "The big one, open parens, red, close parens, is his.": "The big one (red), is his.",
    "Can I have another question mark": "Can I have another?", "How are you? Question mark.": "How are you?", "See you soon! Exclamation mark.": "See you soon!", "He came, semi-colon, she left.": "He came; she left.", "Shopping list colon new line milk new line eggs": "Shopping list:\nmilk\neggs",
    "He is 5'11, no, 6'1.": "", "In 2025, well, 3 of us left.": "", "I invited 10, actually 3 of my friends came.": "", "There are ten houses, no one lives there.": "", "Yes on Monday, no on Tuesday.": "",
    "We need 5, no, 6 of those.": "We need 6 of those.", "Buy 5, no, 6 of the red ones.": "Buy 6 of the red ones.", "Meet Dr. Brown, no, make that Dr. Green.": "Meet Dr. Green.", "It's Tuesday \u2014 no, Wednesday.": "It's Wednesday.",
    "We need 5 dogs, uh, no, 6 dogs.": "We need 6 dogs.", "See you Monday, um, no, Tuesday.": "See you Tuesday.", "See you Monday, uh, wait, no, Tuesday.": "See you Tuesday.", "There were 5 dogs, uh, no cats.": "There were 5 dogs no cats.",
}
OWN_WITH_MARKS = ("Yavuz\nMV7+\nC++\nGPT-4o\nTerp & Co.\nAtlassian\n9/11\nacme = Acme Inc.\nat home = @home", {        # his word list, and the same: heard -> written
    "I use the MV7+.": "", "I use mv7 daily.": "I use MV7+ daily.", "We write C++ here.": "", "Vitamin C is good.": "", "I met Terp & Co. today.": "", "I work for acme.": "I work for Acme Inc.", "Acme Inc. called.": "", "I was at home.": "I was @home.",
    "He uses GPT-4o a lot.": "", "I met Yvuz a day ago.": "I met Yavuz a day ago.", "I work at Atlassian.": "", "Call 911 now.": "", "It was 9/11.": "",
})
PROSE = """Thanks for the call yesterday. I went over the numbers again and I think we should wait until the end of the month before we sign anything. The planner said the carton boxes are too small, so somebody has to
measure them, no matter how long it takes. My sister is coming on Sunday and we will make it a long weekend. If you want, I can change it to two rooms. That's all right for me, either way. No worries if not, I mean, we have time.
The new line at the airport was very long. We were told to make that turn at the bridge, and in quotes from the paper they said the same. The period after the war was hard. She is not only right, but also kind."""

# the words of the commands, where nobody gives a command
WRITTEN |= {stays: stays for stays in (
    "There is still a big question mark over the funding.", "The missing question mark at the end changes the meaning.", "He drew a red question mark on the wall.", "There is no question mark in that sentence.", "An odd exclamation point here and there does no harm.",
    "What a big full stop that is.", "The first semicolon is fine, the other one is not.", "That tattoo is a small semicolon on her wrist.",
    "We use the Oxford comma in all our letters.", "A missing comma cost the company a lot of money.", "The file is comma separated.", "Save it as comma-separated values, please.", "It is a classic comma splice.", "I would drop the second comma.", "Remove the extra comma from the last line.",
    "Comma after the city, no comma after the street.", "The parser stops at the first colon.", "Cancer of the liver and colon.", "Tests of the breast, liver, colon, and lung came back clean.", "The pain is in the lower colon.",
    "The first bullet point on slide 3 is wrong.", "On to the next bullet point, then.", "Bullet point lists are easy to scan.", "There was no new paragraph in the story of his life.", "The song's next line always makes me cry.", "New line managers get two days of training.",
    "Why is the word fresh in quotes?", "She said it in quotes, with her fingers in the air.", "I sent a quote on Monday and they said the end quote was too high.", "Open quote requests are on page 2. Close quotes with the same mark.",
    "All caps must be tightened by hand.", "All caps on the shelf are from last year.", "Uh-oh, I think I broke it.", "Uh-huh, that's what she told me too.", "Uh huh, I heard you.",
    "So do I, I think.", "You and I, I believe, are the only ones left.", "Neither do we, we just hide it better.", "Who do I talk to to cancel a transfer?", "There's nothing I look forward to, to be honest.", "That is what friends are for, for better or worse.", "The things I'm proud of, of course, are not for sale.",
    "He got an A, a B and two Cs.", "Plan A, a picnic in the park, is off.", "My, my, look at you!", "I have to go to to-do lists for that.", "See Vol. 12, No. 4, page 30.", "Yahoo! mail is down.",
    "Only Owen ever saw it, and he was a real whaleman. I mean Captain Hardy.", "We use a .NET service and a small .PDF viewer.", "I like grok but it is slow.", "My name is j a c o b s.", "- Milk\n- Eggs")}
WRITTEN |= {        # and these are still commands
    "Is that the last question mark": "Is that the last?", "Should I take the red one or the blue question mark": "Should I take the red one or the blue?", "Is anything missing question mark": "Is anything missing?", "Monday the second full stop we meet at noon": "Monday the second. We meet at noon",
    "I like the red comma the green comma and the blue.": "I like the red, the green, and the blue.", "The answer is no comma we can't": "The answer is no, we can't", "What we need colon, milk": "What we need: milk", "Thanks. And then .So": "Thanks. And then. So",
    "So I, I think we should go.": "So I think we should go.", "And we, we went for for a walk with with Tom.": "And we went for a walk with Tom.", "I want to to go.": "I want to go.", "We need to, to go.": "We need to go.", "Open grok but please.": "Open Grokbot please.", "Start o b s now.": "Start OBS now.",
}

def rules():
    for heard, want in WRITTEN.items():
        check(heard, written(heard), want); check("the same when read again: " + want, written(want), want)
    for name, said, own in ("only talked about", TALKED_ABOUT, ()), ("his words with marks in them", OWN_WITH_MARKS[1], dictate.word_list(OWN_WITH_MARKS[0])):
        for heard, want in said.items():
            check(f"{name}: {heard}", written(heard, own), want or heard); check(f"{name}, read again: {want or heard}", written(want or heard, own), want or heard)
    flat = " ".join(PROSE.split()); check("plain talk stays exactly as it was", written(flat), flat)
    own = dictate.word_list("Yavuz\nExcalidraw\nKubernetes\nMV7+\ncloud code = Claude Code\n\n"); common = set(PROSE.split()) | {"yours", "yes", "cloud", "extra", "drawer"}
    plain = lambda w: w in common
    check("his own words", written("I showed it to Yvuz and Yovuz's friend, in Excaladr and cloud code, on kubernetes.", own, plain), "I showed it to Yavuz and Yavuz's friend, in Excalidraw and Claude Code, on Kubernetes.")
    check("his own words leave others alone", written(flat + " Is this yours? The cloud is an extra drawer.", own, plain), flat + " Is this yours? The cloud is an extra drawer.")
    file_too = dictate.both_lists(dictate.word_list("shivaun = Siobhan\nYavuz"), dictate.word_list("Shivaun\nyavuz\nsiobhan = Shivon\nYAVUZ = Yavus\nZsofia\nmarlo = Marlow"))
    check("words.txt adds to his words and never turns one of them back", file_too, [("shivaun", "Siobhan"), ("", "Yavuz"), ("", "Zsofia"), ("marlo", "Marlow")])
    def with_file(model, text, more=dictate.word_list("Zsofia\nWill\nTerp Lab\ncloud code = Claude Code")):
        s, d, _ = pad(); d.drop(); d = dictate.Dictation(s); d.begin = lambda *a: None; d.start(True, dict(words="Yavuz"), model, None, more); d.on = False; return written(text, d.own, d.ordinary)
    knows = Fake(hf_tokenizer=Fake(encode=lambda w, **k: Fake(ids=[1] if w.strip() in ("will", "I", "ask", "about", "and") else [1, 2]))); said = "I will ask Zsofya and Yavus about cloud code and terp lab."
    check("a name from words.txt is written right, and his Will is not put into I will", with_file(knows, said), "I will ask Zsofia and Yavuz about Claude Code and Terp Lab.")
    check("nobody can tell what is an everyday word: no single word from that file", with_file(None, said), "I will ask Zsofya and Yavuz about Claude Code and Terp Lab.")
    # App names as they are misheard. The same words in an ordinary sentence stay as they are
    for said, want in (("Open cloud code and tell it to run the tests.", "Open Claude Code and tell it to run the tests."), ("Ask cloud and codecs what they think.", "Ask Claude and Codex what they think."), ("Open cloud, please.", "Open Claude, please."), ("Did cloud code finish?", "Did Claude Code finish?"),
                       ("which is better, Chat G P T or cloud?", "which is better, ChatGPT or Claude?"), ("Ask chat GBT.", "Ask ChatGPT."), ("Open code X.", "Open Codex."), ("tell Grok but to check the posts", "tell Grokbot to check the posts"), ("Ask grog to explain it.", "Ask Grok to explain it."),
                       ("Hey, Turpilot, stop.", "Hey, TerpPilot, stop."), ("Hey twerp, open this cord.", "Hey Terp, open Discord."), ("play jazz on spot a fly", "play jazz on Spotify"), ("Open vs. code.", "Open VS Code."), ("search for desks on read it", "search for desks on Reddit"), ("open git hub and you tube", "open GitHub and YouTube"),
                       ("post it on linked in", "post it on LinkedIn"), ("Open anti-gravity.", "Open Antigravity.")):
        check(f"app names, misheard: {said}", words.names(said), want)
    for said in ("Open cloud storage settings.", "open cloud", "Our cloud code runs on AWS.", "We want an open cloud.", "Back it up to the cloud. Codex reads it.", "Ask cloud support to call me.", "Tell cloud from fog.", "I like Grok but it's slow.", "Grok bought a company.", "Install the video codecs.", "The error code X means nothing.",
                 "the anti-gravity scene in the film", "He had a TURP last year.", "Hey, turf wars are back.", "the terp levels", "grow bought plants", "Shuffle the deck of cards.", "Plug in this cord.", "open discard pile", "Can you spot a fly on the wall?", "no-code vs. code", "Open it and read it.", "Go on, read it.", "Search the page and read it for me.",
                 "The file is linked in the footer.", "What's app development like?", "Tick tock goes the clock.", "I need to scale draw the kitchen.", "a short-term pilot"):
        check(f"no app name: {said}", words.names(said), said)
    slow = time.perf_counter(); words.names("search for a on " * 190); words.names("x " * 1500); check("app names: a very long text takes no time", time.perf_counter() - slow < 1)
    d = dictate.Dictation(Fake()); d.old = "- Milk\n- " + flat + "\n- Eggs"; check("a list goes on: no point loses its dash", d.all("and bread"), d.old + " and bread")
    d.old = ""; check("a dash the listener puts in front is still taken away", d.all("- Hello there."), "Hello there.")
    for word, heard, want in (("Yavuz", "Yavuz is here.", "Yavuz is here."), ("Kubernetes", "Kubernetes is down in Kubernetes on Azure.", "Kubernetes is down in Kubernetes on Azure."), ("Astrid", "I see it as Astrid does.", "I see it as Astrid does."), ("Kubernetes", "The kubernete is down.", "The Kubernetes is down."),
                              ("Anna Berg", "Tell Anna Berg to call me, and Anna Burg as well.", "Tell Anna Berg to call me, and Anna Berg as well."), ("Excalidraw", "Open Excali draw to sketch.", "Open Excalidraw to sketch."), ("Yavuz", "Ask Yovuz to come.", "Ask Yavuz to come.")):
        check("no small word beside his own is swallowed: " + heard, written(heard, dictate.word_list(word)), want)
    for text in ("I take vitamin A, a good one.", "He got an A, a very good mark.", "Plan A a day later."): check("the letter A is no word said twice: " + text, written(text), text)
    for heard, want in (("It is a, a cat.", "It is a cat."), ("A, a cat sat there.", "A cat sat there."), ("Yes. A a cat.", "Yes. A cat."), ("Vitamin A, a a good one.", "Vitamin A, a good one.")): check("but a word said twice still is: " + heard, written(heard), want)
    for text in ("Use .NET for it.", ".NET is what I use.", "Save it as a .PDF file."): check("the dot stays with its word: " + text, (written(text), dictate.words.names(text)), (text, text))
    check("and a mark that slipped still goes where it belongs", [dictate.words.names(t) for t in (". And then .So we go", "Hi , Bob", "And .Network is down")], ["And then. So we go", "Hi, Bob", "And. Network is down"])
    check("a word spelled out", [dictate.new_word(t) for t in ("Add Y-A-V-U-Z to my words.", "add Terp Pilot to my word list", "Add milk to the list.")], ["Yavuz", "Terp Pilot", None])
    said, same = "so i think we should not pay the 40 dollars because the lamp is broken", dictate.same_meaning
    check("tidying may mend", same("so i think we we should not pay the 40 dollars because the lamp is broke", "I think we should not pay the 40 dollars because the lamp is broken."))
    for name, neat in dict(a_not_is_gone="I think we should pay the 40 dollars because the lamp is broken.", another_number="I think we should not pay the 45 dollars because the lamp is broken.",
                           more_than_he_said="I think we should not pay the 40 dollars because the lamp is broken. Please refund me.", less="I think we should not pay the 40 dollars.", nothing="", an_answer="Sure! Here is the text.").items():
        check("tidying may not: " + name, same(said, neat), False)
    for one, two, ok in (("Tom owes Anna 5 dollars", "Anna owes Tom 5 dollars.", False), ("he said she is coming", "She said he is coming.", False), ("call Anna today", "Call Annabel today.", False), ("we meet next month", "We meet next Monday.", False),
                         ("i'm not sure he don't want it", "I am not sure he doesn't want it.", True), ("so basically the the files is ready and I sended them to Anna yesterday", "The files are ready and I sent them to Anna yesterday.", False), ("Can you send me the file, I need it before 3 because the meeting start at 3 and I don't have nothing to show", "Can you send me the file? I need it before 3 because the meeting starts at 3 and I don't have anything to show.", True),
                         ("I think I think the plan is good. It save us like two hours every week, and Tom don't need to drive to Boston no more.", "I think the plan is good. It saves us like two hours every week, and Tom doesn't need to drive to Boston anymore.", True),
                         ("the lamp is here. it work good.", "The lamp is here. It works well.", True), ("I have nothing for Tom", "I have anything for Tom.", False), ("I can't not use it", "I can't use it.", False), ("the lamp work but it need a new bulb", "The lamp works, but it needs a new bulb.", True)):
        check(f"tidying: {two}", same(one, two), ok)
    check("live words wait until two readings agree", dictate.agreed("I think we shoot", "I think we should go to the"), "I think we")
    check("a command is not shown half", dictate.agreed("Dear Anna, new line", "Dear Anna, new line"), "Dear Anna")
    check("keys", [dictate.combo(k) for k in ("Ctrl+Alt+D", "F9", "D", "Shift + D", "Space", "Ctrl + Win + Space", "", "Ctrl + Foo", "Ctrl+C")], [(3, 68), (0, 120), None, None, None, (10, 32), None, None, None])


def pad(tidy=None, **settings):
    """A pretend box, and the call around it."""
    class Page:
        def __init__(p): p.at, p.text, p.keys, p.row = dict(window_id=1), "", 0, dict(id=1, role="Edit")
        tap = None
        def read(p): return p
        def cursor(p): return p.row
        def lines(p, box): return True
        def write(p, text, many): p.text += text
        def key(p, k): p.text, p.keys = p.text[:-1], p.keys + 1
        def hears(p): return True
    page, pushed, over = Page(), [], []
    s = Fake(desktop=Fake(current=lambda: page), hands=None, terppilot=Fake(risk=lambda step, w: None), push=lambda **m: pushed.append(m), log=lambda *a, **k: pushed.append(dict(t="log", a=a, **k)), dictated=over.append, pushed=pushed, over=over,
             host=Fake(brain=lambda kind: Fake(ask=lambda text: dict(final=tidy(text))), system=Fake(clip=Fake(text=lambda t: pushed.append(dict(t="clip", text=t))))))
    d = dictate.Dictation(s); d.start(settings=settings); return s, d, page


def go():
    s, d, p = pad(); dictate.Box.untouched, was = lambda b: True, dictate.Box.untouched
    for t in ("Hello Sam.", "The lamp is here.", "Scratch that."): d.add(t)
    check("scratch that takes the last sentence", p.text, "Hello Sam."); d.s.desktop.front = None
    d.add("No, make that Tom."); check("a correction reaches back", p.text, "Hello Tom."); dictate.Box.untouched = lambda b: False
    p.text += " (mine)"; d.add("No, make that Jerry."); check("but never through what he wrote himself", p.text.startswith("Hello Tom. (mine)"), True)
    s, d, p = pad(); d.add("Hello Sam."); d.add("The lamp is here."); p.text += " (mine)"; d.add("Scratch that."); d.add("Now go on please and call me."); check("nor does scratch that: he is told, and the next sentence is all there", (p.text, [m["text"] for m in s.pushed if m["t"] == "mode"][-1:]), ("Hello Sam. The lamp is here. (mine) Now go on please and call me.", ["I could not change it. It stays as it was"])); dictate.Box.untouched = was
    d.add("I'm done."); check("done ends it", d.on, False)
    s, d, p = pad(); p.row = None; d.add("Nobody is here."); d.add("Done.")
    check("no box: nothing is lost", [m["text"] for m in s.pushed if m["t"] == "clip"], ["Nobody is here."]); check("and he is told", s.over, ["Click into the box first. It is copied"])
    s, d, p = pad(); p.row = None; d.add("Late box."); p.row = dict(id=1, role="Edit"); d.add("Here it is."); check("words wait for a box", p.text, "Late box. Here it is.")
    s, d, p = pad(); s.terppilot.risk = lambda step, w: "Type in the terminal"; d.add("Remove everything."); check("never into a terminal", p.text, "")
    s, d, p = pad(); p.row = dict(id=1, role="Edit", is_password=True); d.add("secret"); check("never into a password box", p.text, ""); d.add("Done."); check("and not onto the clipboard", [m for m in s.pushed if m["t"] == "clip"], [])
    s, d, p = pad(); p.row = dict(id=1, role="Button"); d.add("press me"); check("never onto a button", p.text, "")
    s, d, p = pad(); d.key = True; d.add("Done."); check("with the key held, done is a word like any other", (d.on, d.text), (True, "Done."))
    s, d, p = pad(); d.key, d.text = True, "Half a letter."; d.follow = lambda: 1 / 0; d.listen(); check("it breaks off: what he said is not lost", (s.over, [m["text"] for m in s.pushed if m["t"] == "clip"]), (["Dictation broke off. It is copied"], ["Half a letter."]))
    # the call around it: what the usual ears still had when it began
    import queue, threading, numpy as np, app
    from pathlib import Path
    real, sent, late = app.Session.__new__(app.Session), [], []; real.alone = False
    real.push, real.log, real.lane, real.data, real.pending, real.active, real.state = lambda **m: sent.append(m), lambda *a, **k: None, threading.RLock(), Path("nowhere"), None, None, "live"
    real.terppilot, real.desktop, real.head, real.voice, real.speak, real.host = Fake(risk=lambda step, w: None, roll=Fake(on=False)), s.desktop, None, Fake(know=lambda t: None), sent.append, s.host
    real.ears = Fake(model=object(), sound=queue.Queue(), feed=late.append, up=threading.Event()); real.forget(); p.row, p.text = dict(id=1, role="Edit"), ""
    begun, dictate.Dictation.listen = dictate.Dictation.listen, lambda d: None
    try:
        for n in (1, 2): real.ears.sound.put((0.0, np.full(4, n, np.float32)))
        real.moded("Type what I say.", "here"); check("words right behind \"type what I say\" are not lost", ([int(x[0]) for x in real.dictation.sound.queue], real.ears.sound.qsize()), ([1, 2], 0))
        real.moded("Open the door.", "here"); check("what the ears heard before is not typed", p.text, ""); real.dictation.drop("Stopped"); check("and the call goes on", real.mode, "")
        real.key_held(True); check("the key in a call: half a sentence is ended there", (real.mode, len(late), any(late[0])), ("dictate", 1, False)); real.dictation.drop(); real.key_held(False)
        modes = lambda: [m["to"] for m in sent if isinstance(m, dict) and m.get("t") == "mode"]
        real.key_held(True); one = real.dictation; real.held -= 1; real.key_held(False); sent.clear(); real.key_held(True); two = real.dictation; two.feed(bytes(1024)); one.on = False; real.dictated("Done")
        check("held again while the last one is still being read: both count, and the microphone stays open", (two is not one, two.on, two.sound.qsize(), real.mode, set(modes())), (True, True, 1, "dictate", {"dictate"}))
        two.drop(); check("and after that it is as it was before both", (real.mode, modes()[-1]), ("", "")); real.key_held(False)
        real.key_held(True); one = real.dictation; real.held -= 1; real.key_held(False); real.key_held(True); two = real.dictation; two.drop(); real.key_held(False); check("stopped with two of them going: both end", (one.on, two.on, real.mode), (False, False, ""))
        real.voice.hang_up, real.file = lambda: None, None; real.key_held(True); real.key_held(False); one = real.dictation; real.finish("The connection dropped", kept=True)
        check("the call drops while he dictates: the dictation ends as well", (bool(one.ending), real.mode), (True, "")); one.drop()
        real.state = "live"; both = []
        for _ in (1, 2): real.key_held(True); real.held -= 1; real.key_held(False); both.append(real.dictation)
        real.finish("The connection dropped", kept=True); sent.clear(); both[0].tell("Dictating"); both[0].on = False; real.dictated("Done"); both[1].tell("Dictating")
        check("it drops with two of them still being written: nothing opens the microphone again", (both[0] is not both[1], both[1].on, modes()), (True, True, [])); both[1].drop(); check("  and then it is over", real.dictation.on, False)
    finally:
        dictate.Dictation.listen = begun
    # two of them, and he goes to another window meanwhile
    hand, dictate.touched = dictate.touched, lambda s: getattr(s.desktop, "front", None)
    def moves(let_go_first):
        s, d, p = pad(); d.drop(); s.over.clear(); s.pushed.clear(); s.desktop.front = 2; one, two = dictate.Dictation(s), dictate.Dictation(s); one.on = True; two.start(True, {}, None, one)
        if let_go_first: two.end(); time.sleep(.4)
        s.desktop.front = 1; time.sleep(.15); two.end(); one.on = False; time.sleep(.1); two.raw = "This is for the letter."; two.finish(); return p.text, [m["text"] for m in s.pushed if m["t"] == "clip"]
    check("he has let go and goes to a chat while the one before it is still being read: not into the chat", moves(True), ("", ["This is for the letter."])); check("but while he holds the key it goes where he goes", moves(False), ("This is for the letter.", [])); dictate.touched = hand
    # a reading that takes long
    s, d, p = pad(); d.drop(); d, r, heard, hear = dictate.Dictation(s), np.random.default_rng(1), [], dictate.hear; dictate.hear = lambda model, x: (time.sleep(0 if heard else .6), heard.append(len(x) // 512), "All of it.")[2]
    talk = lambda: [d.feed((r.normal(0, .05 if i % 6 < 4 else .0005, 512) * 32767).astype(np.int16).tobytes()) for i in range(25)]; d.start(True, {}, object()); talk(); time.sleep(.15); talk(); d.end(); end = time.time() + 5
    while d.on and time.time() < end: time.sleep(.01)
    dictate.hear = hear; check("he lets go while a slow reading is on: what waited meanwhile is heard as well", heard[-1] > 45)
    # how often the model reads: every reading takes a quarter of a second without a graphics card, and he waits for it
    def reads(pieces, now=None, key=True):
        """The text and the readings when he takes a breath behind the last of these pieces, each so many seconds long. now: the last look was at just this sound."""
        s, d, p = pad(); d.drop(); d, r, got, hear = dictate.Dictation(s), np.random.default_rng(2), [], dictate.hear; d.on, d.key, d.model = True, key, object()
        dictate.hear = lambda model, x: (got.append(len(x)), f"Part {len(x) // 16000} is here.")[1]
        try:
            d.cur = [[30 + i, r.normal(0, .05, int(n * 16000)).astype(np.float32)] for i, n in enumerate(pieces)]
            if now: d.heard(np.concatenate([x[1] for x in d.cur])); got.clear()
            d.breath(40); return d.text, [round(n / 16000) for n in got]
        finally: dictate.hear = hear; d.on = False
    check("one short piece is read once", reads([2]), ("Part 2 is here.", [2])); check("not at all when the last look was at just that", reads([2], True), ("Part 2 is here.", []))
    check("a short piece behind another: alone, for it may be a command, and together", reads([5, 2]), ("Part 7 is here.", [2, 7]))
    check("too long for one reading: both halves, and never all of it", reads([9, 4, 8]), ("Part 13 is here. Part 8 is here.", [13, 8])); check("and a short one at its end: that one alone, then the halves", reads([12, 6, 2]), ("Part 12 is here. Part 8 is here.", [2, 12, 8]))
    s, d, p = pad(); d.drop(); d, r, looks, hear = dictate.Dictation(s), np.random.default_rng(1), [], dictate.hear; dictate.hear = lambda model, x: (looks.append((bool(d.ending), len(x))), time.sleep(.1), "All of it.")[2]
    d.start(True, {}, object())
    for i in range(60):
        if i == 40: d.end()
        if not d.on: break
        d.feed((r.normal(0, .05 if i % 6 < 4 else .0005, 512) * 32767).astype(np.int16).tobytes()); time.sleep(.032)
    end = time.time() + 3
    while d.on and time.time() < end: time.sleep(.01)
    dictate.hear = hear; check("once he has let go it reads once more at most", (len([1 for late, _ in looks if late]) <= 1, len(looks) > 1), (True, True))
    # a page that takes its keys one after the other
    before = dictate.Box.before; had = "Hi Ana, I looked at the offer again and I think we should take it, because the paper is better and they can deliver it long before the fair begins in May"; want = had.replace("Ana", "Anna") + ". Tell me."
    def slow(most=9999):
        """most: after that many backspaces it hangs."""
        s, d, p = pad(); todo, write, key = queue.Queue(), p.write, p.key; dictate.Box.before = lambda b, k: b.window.text[-k:] if k else ""
        p.write, p.key = lambda text, many: todo.put((0, write, text, many)), lambda k: todo.put((.005, key, k))
        def slowly():
            while x := todo.get():
                time.sleep(x[0])
                if x[1] is not key or p.keys < most: x[1](*x[2:])
        threading.Thread(target=slowly, daemon=True).start(); d.show(had); time.sleep(.1); d.add(want)
        while todo.qsize(): time.sleep(.01)
        time.sleep(.05); todo.put(None); return s, d, p
    s, d, p = slow(); check("a slow page, and an early word is put right: nothing is lost", p.text, want); d.drop()
    s, d, p = slow(20); d.finish(); check("a page that hangs in the middle of it: no more is taken away, he is told, and all of it is copied", (p.text, s.over, [m["text"] for m in s.pushed if m["t"] == "clip"]), (had[:-20], ["The page did not keep up. It is copied"], [want])); dictate.Box.before = before
    # a window that came up by itself: he presses the key when he has seen it
    s, d, p = pad(); d.drop(); got = []; s.desktop.__dict__.update(watching=True, look=lambda: 2, up=2, behind=None, gone=None, prior=None)
    for key, ago in ((True, 1), (True, .1), (False, 1)):
        s.desktop.front, s.desktop.since = 1, time.monotonic() - ago; d = dictate.Dictation(s); d.start(key); got.append(d.where); d.on = False; time.sleep(.05)
    check("he presses the key a second after a new window came up: he means that one, but not one that has only just come, and by voice it stays as it was", got, [2, 1, 1])


class Edit:
    """An edit box of Windows' own, as far as it is written to here. stall: for so many ms its program answers nobody. most: how much it takes in. What was sent too early is still done afterwards."""
    def __init__(e, text="", most=30000, stall=0, style=0): e.text, e.a, e.b, e.most, e.stall, e.style = text, len(text), len(text), most, stall, style

    def __call__(e, hwnd, message, a, b, how, wait, out):
        late, e.stall = e.stall > wait, max(0, e.stall - wait); c, size = dictate.c, len(e.text)
        if message == 0xB0 and not late: c.c_uint.from_address(a).value, c.c_uint.from_address(b).value = e.a, e.b
        elif message == 0xB1: at = [size if x < 0 or x > size else x for x in (a, b)]; e.a, e.b = min(at), max(at)
        elif message == 0xC2: new = c.wstring_at(b)[:max(0, e.most - size + e.b - e.a)]; e.text = e.text[:e.a] + new + e.text[e.b:]; e.a = e.b = e.a + len(new)
        out._obj.value = size if message == 0xE else 0; return int(not late)


def native_box(edit, *said):
    """These sentences into such a box. Gives what stands in it, what he was told at the end, and what was copied."""
    u, B = dictate.native.u, dictate.Box; was = u.SendMessageTimeoutW, u.GetWindowLongW, B.native, B.before, B.here
    def into(b, hwnd): b.hwnd, b.rich, b.at_once, b.many, b.el = 7, False, True, False, None; return False
    u.SendMessageTimeoutW, u.GetWindowLongW, B.native, B.before, B.here = edit, lambda *a: edit.style, into, lambda b, k: edit.text[max(0, edit.b - k):edit.b], lambda b, s: True
    s, d, p = pad(); keep = type(p).tap; del type(p).tap
    try:
        for t in said: d.add(t)
        d.add("Done."); return edit.text, s.over, [m["text"] for m in s.pushed if m["t"] == "clip"]
    finally: type(p).tap = keep; d.drop(); u.SendMessageTimeoutW, u.GetWindowLongW, B.native, B.before, B.here = was


def windows():
    his = "All of this is his own text, and it was here first. "; two = "We meet on Tuesday.", "No, make that Friday."
    check("a usual box: a word is put right", native_box(Edit(his), *two)[0], his + "We meet on Friday.")
    class Slow(Edit):
        def __call__(e, hwnd, message, a, b, how, wait, out):
            if message == 0xB0 and "Tuesday" in e.text and not hasattr(e, "was"): e.was, e.stall = True, 400        # busy for a moment, right when the word is to be put right
            return Edit.__call__(e, hwnd, message, a, b, how, wait, out)
    check("the program is busy for a moment: his own text stays, and the word is still put right", native_box(Slow(his), *two)[0], his + "We meet on Friday.")
    class Stuck(Edit):
        def __call__(e, hwnd, message, *more): e.stall = 10 ** 6 if message == 0xB0 else 0; return Edit.__call__(e, hwnd, message, *more)
    check("it answers no more: nothing is touched, he is told, and it is copied", native_box(Stuck(his), "Call me."), (his, ["The program did not keep up. It is copied"], ["Call me."]))
    check("a box that takes only so many letters: the rest is not lost, and he is told", native_box(Edit(most=20), "We meet on Friday at the old harbour."), ("We meet on Friday at", ["No more fits into that box. The rest is copied"], ["the old harbour."]))
    check("  the same in the middle of a word", native_box(Edit(most=22), "We meet on Friday at the old harbour.")[2], ["the old harbour."])
    check("a full one: all of it is copied", native_box(Edit(his, most=len(his)), "Call me."), (his, ["No more fits into that box. It is copied"], ["Call me."]))
    check("one that can only be read is left as it is", native_box(Edit(his, style=0x800), "Call me."), (his, ["That box can only be read. It is copied"], ["Call me."]))


def emoji():
    """Browsers take a heart, a family or a flag away with one backspace, however many characters it is made of. They come from his saved texts."""
    import styles
    heart, family, flag, thumb = "\u2764\ufe0f", "\U0001f468\u200d\U0001f469\u200d\U0001f467", "\U0001f1e9\U0001f1ea", "\U0001f44d\U0001f3fd"; his = "This is his own text. "; reads = dictate.Box.before
    def scratched(ends, looks):
        s, d, p = pad(); p.text = his
        def key(k): p.keys += 1; p.text = p.text[:-len(next((x for x in (heart, family, flag, thumb, "\U0001f600") if p.text.endswith(x)), "x"))]
        p.key = key; dictate.Box.before = (lambda b, k: p.text[-k:] if k else "") if looks else (lambda b, k: None); hands, dictate.Box.untouched = dictate.Box.untouched, lambda b: True
        out, styles.outward = styles.outward, lambda *a: None; real, styles.kept.marked = styles.kept.marked, lambda text, had, whole=True: (text.replace("Signature", chr(styles.SIGN)), [ends])
        try: d.add("Signature."); full = p.text; d.add("Scratch that."); return ends in full, p.text
        finally: styles.outward = out; styles.kept.marked, dictate.Box.before, dictate.Box.untouched = real, reads, hands; d.drop()
    for name, x in dict(heart=heart, family=family, flag=flag, thumb=thumb, smile="\U0001f600", many=("Best, Terp " + heart + family + flag + thumb) * 4).items():
        for looks in (True, False): check(f"a saved text with emoji is taken back, and nothing of his: {name}, {'a box that can be read' if looks else 'one that cannot'}", scratched("Best " + x, looks), (True, his))


def halfway():
    """The browser stops answering between two lines. What is there already is not typed again when it goes on."""
    s, d, p = pad(); p.text, reads, write, broke = "Mine. ", dictate.Box.before, p.write, []; dictate.Box.before = lambda b, k: p.text[-k:] if k else ""
    def once(text, many):
        if "\n" in text and not broke: broke.append(1); write(text.split("\n")[0], many); raise RuntimeError("the browser did not keep up")
        write(text, many)
    p.write = once
    try: d.add("Dear Ada. New line. The lamp is here."); half = p.text; d.add("Call me."); check("the browser stops in the middle of a text and goes on: nothing stands there twice, and nothing is missing", (half, p.text), ("Mine. Dear Ada.", "Mine. Dear Ada.\nThe lamp is here. Call me."))
    finally: dictate.Box.before = reads; d.drop()
    s, d, p = pad(); p.text, late, write, broke = "Mine. ", [], p.write, []; dictate.Box.before = lambda b, k: p.text[-k:] if k else ""
    def stuck(text, many):
        if "\n" in text and not broke: broke.append(1); late.append(text.split("\n")[0]); raise RuntimeError("the browser did not keep up")
        through(); write(text, many)        # what waits in the browser comes before anything newer
    def through():
        while late: write(late.pop(), True)
    p.write, p.hears = stuck, through
    try: d.add("Dear Ada. New line. The lamp is here."); half = p.text; d.add("Call me."); check("  also when what was typed before it stopped only shows once it goes on", (half, p.text), ("Mine. ", "Mine. Dear Ada.\nThe lamp is here. Call me."))
    finally: dictate.Box.before = reads; d.drop()


def streams():
    """A long text goes into a usual window while it is still being written, and he may click somewhere else in that window meanwhile."""
    import pilot, steps
    real, text = pilot.chords.focus, "Dear Ada, the lamp is here and it works. " * 6
    def typed(focus):
        """focus: the box with the cursor, for each look at it."""
        got, seen = {}, []; pilot.chords.focus = lambda hwnd: (seen.append(1), focus[min(len(seen), len(focus)) - 1])[1]
        flow = steps.Flow(""); flow.pieces = lambda check=None: ((time.sleep(.13), text[i:i + 40])[1] for i in range(0, len(text), 40))
        send = lambda window, tool, **a: (got.update({focus[min(len(seen), len(focus)) - 1]: got.get(focus[min(len(seen), len(focus)) - 1], "") + a["text"]}), dict(ok=True, text="", ms=1))[1]
        r = pilot.TerpPilot.pour(Fake(check=lambda: None, send=send, first=None, began=0.0, waited=0.0), dict(do="type", text=flow), Fake(at=dict(window_id=5), rows={}), flow); return got, r["ok"]
    try:
        check("a usual window: a text that is still being written goes in piece by piece", typed([7]), ({7: text}, True)); check("  also in one that does not say where its cursor is", typed([None]), ({None: text}, True))
        got, ok = typed([7, 7, 7, 8]); check("he clicks into another box of it meanwhile: nothing lands there, and it is no success", (8 in got, bool(got.get(7)) and text.startswith(got[7]), ok), (False, True, False))
    finally: pilot.chords.focus = real


def pages():
    """Letters are posted and a chord is sent, and Windows gives a window what was sent first."""
    import threading, collections, page
    class Browser:
        def __init__(b, stall): b.sent, b.posted, b.text, b.on, b.until, b.shift = collections.deque(), collections.deque(), "", True, time.perf_counter() + stall, False; threading.Thread(target=b.pump, daemon=True).start()
        def PostMessageW(b, hwnd, message, a, x): b.posted.append((message, a)); return 1
        def SendMessageTimeoutW(b, hwnd, message, a, x, how, wait, out): done = threading.Event(); b.sent.append((message, a, done)); return int(done.wait(wait / 1000))
        def pump(b):
            while b.on:
                if time.perf_counter() < b.until: time.sleep(.001); continue
                if b.sent: message, a, done = b.sent.popleft(); b.take(message, a, True); done.set()
                elif b.posted: b.take(*b.posted.popleft(), False)
                else: time.sleep(.0005)
        def take(b, message, a, sent): b.text = b.text[:-1] if message == 0x100 and a == 8 else b.text + "\n" if message == 0x100 and a == 13 else b.text + chr(a) if message == 0x102 and a >= 32 else b.text
        def __getattr__(b, name): return lambda *a: 1
    def typed(text, many=True, stall=0.0, then=None):
        P = page.Page.__new__(page.Page); P.at, P.fox, P.quit, P.body, P.stir = dict(window_id=5), False, lambda: False, [], lambda: None; b = Browser(stall); real, page.u = page.u, b
        try:
            P.write(text, many)
            if then: P.chord("end"); b.until = time.perf_counter() + .3; then(P)
        finally:
            end = time.time() + 3
            while (b.sent or b.posted) and time.time() < end: time.sleep(.005)
            time.sleep(.01); b.on, page.u = False, real
        return b.text
    page.Page.fox, fox = False, page.Page.__dict__["fox"]
    try:
        text = "The first line of it, which is long enough to be posted in pieces.\nThe second one.\nAnd the third."
        check("a page takes lines as they are", typed(text), text); check("a browser that is busy for a moment gets the new lines where they belong", typed(text, stall=.3), text)
        check("a tab is no letter to a page, so the words beside it do not grow together", (typed("Name\tCity", False), typed("def f():\n\treturn 1")), ("Name City", "def f():\n    return 1"))
        redo = lambda P: (P.key("backspace"), P.key("backspace"), P.chord("shift+enter"), P.chars("b", True)); check("letters are taken back and a new line follows while it is busy: the new line does not come first", typed("aXY", then=redo), "a\nb")
    finally: page.Page.fox = fox
def onward():
    """All of it is read again with every sentence that is added. What is right already has to stay as it is."""
    def said(*all_, **settings):
        s, d, p = pad(**settings); [d.add(t) for t in (*all_, "Done.")]; return p.text
    was, dictate.Box.untouched = dictate.Box.untouched, lambda b: True
    try:
        check("a word that stands in what is written for it is put in once, however often he goes on", said("I work at acme in the usa.", "Write to my mail.", "See you.", words="acme = Acme Corp\nusa = USA\nmy mail = my mail sam@example.com\ncloud code = Cloud"),
              "I work at Acme Corp in the USA. Write to my mail sam@example.com. See you.")
        check("a word of his that ends in signs does not get more of them with every sentence", said("I write C++ on my MV7+ at Yahoo!", "See you.", "Bye.", words="C++\nMV7+\nYahoo!"), "I write C++ on my MV7+ at Yahoo! See you. Bye. ".strip())
        check("nor of signs in front of it, or when they were heard small", said("I use .NET at @home.", "And c++ and mv7+.", "Bye.", words=".NET\n@home\nC++\nMV7+"), "I use .NET at @home. And C++ and MV7+. Bye.")
        check("two words of his that differ in their signs stay two", said("I write C++ and C#.", "Bye.", words="C++\nC#"), "I write C++ and C#. Bye.")
        check("a list that he begins with keeps its first dash", said("Bullet point milk.", "Next bullet point eggs."), "- Milk\n- Eggs")
        check("and also when he takes a breath behind it", said("Bullet point.", "Milk.", "Next bullet point.", "Eggs."), "- Milk\n- Eggs")
        check("a new paragraph as the first thing he says stays", said("New paragraph.", "See you."), "\n\nSee you.")
        points = [f"Next bullet point {w} is a fairly long point about the lamp and the table in the kitchen." for w in "Anna Ben Carl Dora Emil Fay Gus Hal".split()]
        check("a long list keeps its dashes, however far back they are", [x[:2] for x in said("To do:", *points).split("\n")[1:]], ["- "] * 8)
        check("what is said for a scratched point takes its place", said("Bullet point milk.", "Scratch that.", "Bread."), "- Bread")
        check("and with the list ended nothing of it is left", said("Bullet point milk.", "Scratch that.", "End list.", "Hello Sam."), "Hello Sam.")
        check("marks at the start of what was only heard still go", said(". And then", "- we go."), "And then we go.")
    finally:
        dictate.Box.untouched = was


def speech():
    """Every clip is fed at the speed it was spoken. When do the first words stand there, and when the last?"""
    import numpy as np, ears, dictate_say as D
    model, rng = ears.load(), np.random.default_rng(1); first, late, let_go, taken, right, total, words_ok, words_all = [], [], [], [], 0, 0, 0, 0
    before = dictate.Box.before
    for key in (False, True):
        for voice in D.VOICES:
            for name, (_, want) in D.SAID.items():
                s, d, p = pad(); d = dictate.Dictation(s); marks, write, tail = [], p.write, 3200 if key else 24000
                p.write = lambda text, many: (marks.append(time.perf_counter()), write(text, many)); dictate.Box.before = lambda b, k: p.text[-k:]     # a box that can be looked into, as nearly all can
                a = np.concatenate((np.zeros(8000), D.clip(name, voice), np.zeros(tail))).astype(np.float32); a += rng.normal(0, .0005, len(a)).astype(np.float32)
                d.start(key, dict(words="Yavuz\nExcalidraw"), model); t0 = time.perf_counter()
                for i in range(0, len(a), 512):
                    d.feed((np.clip(a[i:i + 512], -1, 1) * 32767).astype(np.int16).tobytes()); wait = t0 + (i + 512) / 16000 - time.perf_counter(); wait > 0 and time.sleep(wait)
                stop = time.perf_counter(); d.end(); end = time.time() + 5
                while not s.over and time.time() < end: time.sleep(.003)
                spoken = t0 + (len(a) - tail) / 16000; plain = lambda t: t.casefold().replace("nine", "9"); exact = plain(p.text) == plain(want)
                w, g = words.clean(plain(want)), words.clean(plain(p.text)); words_ok += sum(b.size for b in difflib.SequenceMatcher(None, w, g).get_matching_blocks()); words_all += len(w); total += 1; right += exact; taken.append(p.keys)
                if marks: (let_go if key else late).append(marks[-1] - (stop if key else spoken)); key or first.append(marks[0] - t0 - .5)
                if not exact: print("  not exactly:", "key " if key else "free", voice, name, repr(p.text), [m for m in s.pushed if m["t"] == "log"][:2], flush=True)
    dictate.Box.before = before; m = lambda x: f"{1000 * float(np.median(x)):.0f} ms (worst {1000 * max(x):.0f})"
    print(f"{right} of {total} exactly right, {words_ok} of {words_all} words; first words {m(first)} after he begins, last change {m(late)} after the last word; with the key {m(let_go)} after letting go; letters taken back: median {int(np.median(taken))}, most {max(taken)}")
    check("nearly all exactly right", right >= .9 * total); check("the text is there soon after the key is let go", float(np.median(let_go)) < .5)


def boxes():
    """Real boxes on the hidden desktop: a window of its own and the test Chrome."""
    import functools, http.server, threading
    from pathlib import Path
    import desk, lab_chrome as lc, numpy as np, page as pages, ears, dictate_say as D
    from hands import Hands; from pilot import TerpPilot, Window
    h = Hands("dictationlab"); risk = TerpPilot(h, None, lambda *a: False).risk
    def fresh(window, **settings):
        s, d, _ = pad(**settings); s.hands = h; s.terppilot.risk = risk; s.desktop = Fake(current=window, front=None); return s, d
    def later(get, want, wait=1.5):
        end = time.time() + wait
        while (got := get()) != want and time.time() < end: time.sleep(.03)
        return got
    # a key nobody has; that it was pressed is only told to the thread that waits for it
    seen = []; key = dictate.Key("Ctrl+Alt+Shift+F24", seen.append); check("the key is taken", key.name, "Ctrl+Alt+Shift+F24"); check("and can be changed", key.change("Ctrl+Alt+Shift+F23"), "Ctrl+Alt+Shift+F23"); check("nonsense leaves the old one", key.change("Shift+Q"), "Ctrl+Alt+Shift+F23")
    dictate.native.u.PostThreadMessageW(key.thread, 0x312, 7, 0); check("down, and up", later(lambda: list(seen), [True, False]), [True, False])
    try:
        k = desk.Desk("pad", "pad.ps1"); x = next(x for x in h.call("list_windows")["data"]["windows"] if x["pid"] == k.pid and x["title"])
        def window(): made = Window(h, k.pid, x["window_id"]); made.app = "pad"; return made
        def into(name): Path(f"{k.path}.go").write_text(name); time.sleep(.25)
        for name, many in (("plain", True), ("rich", True), ("one", False)):
            into(name); s, d = fresh(window); box = lambda: k.state()[name].replace("\r\n", "\n"); t = time.perf_counter()
            d.show("I think we"); d.show("I think we should"); d.add("I think we should go."); d.add("New line. Call Ada on Tuesday."); d.add("No, make that Friday."); took = time.perf_counter() - t
            check(f"window, {name}: lines and a correction", later(box, "I think we should go.\nCall Ada on Friday." if many else "I think we should go. Call Ada on Friday."), "I think we should go.\nCall Ada on Friday." if many else "I think we should go. Call Ada on Friday.")
            want = "I think we should go." + ("\n" if many else " "); d.add("Scratch that."); check(f"window, {name}: scratch that, and the new line stays", later(box, want), want); print(f"      {name}: four changes in {1000 * took:.0f} ms")
        into("secret"); s, d = fresh(window); d.add("Open sesame."); check("window: never into a password box", (later(lambda: k.state()["secret"], ""), d.wrong), ("", "Not into a password box"))
        into("plain"); s, d = fresh(window); d.add("And more."); check("a sentence behind a sentence", later(lambda: k.state()["plain"], "I think we should go.\r\nAnd more."), "I think we should go.\r\nAnd more.")
        into("rich"); d.add("Now here."); check("he clicks into another box: it goes on there", later(lambda: k.state()["rich"].replace("\r\n", "\n"), "I think we should go.\nNow here."), "I think we should go.\nNow here."); check("and the first one stays", k.state()["plain"], "I think we should go.\r\nAnd more.")
        k.close()
        quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)); web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(Path(__file__).parent)))
        threading.Thread(target=web.serve_forever, daemon=True).start(); pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{web.server_port}/write.html"); time.sleep(1.5)
        here = lambda: [p for p in lc.pages() if "write.html" in p["url"]]; later(lambda: bool(here()), True); tab = lc.Tab(here()[0]["webSocketDebuggerUrl"]); value = lambda id: tab.js(f'(e=>e.value??e.innerText)(document.getElementById("{id}"))').rstrip("\n")
        def window(): made = pages.Page(h, pid, hwnd); made.app = "chrome.exe"; return made
        def into(name): tab.js(f"document.getElementById('{name}').focus()"); time.sleep(.3)
        for name, many in (("body", True), ("rich", True), ("to", False)):
            into(name); s, d = fresh(window); want = "Dear Ada,\nthe lamp is here.\nCall me on Friday." if many else "Dear Ada, the lamp is here. Call me on Friday."; t = time.perf_counter()
            d.show("Dear Ada"); d.show("Dear Ada the lamp"); d.add("Dear Ada, new line, the lamp is here. New line. Call me on Tuesday."); d.add("No, make that Friday."); took = time.perf_counter() - t
            if not many: want = want[:-1] if want.count(".") == 1 else want
            check(f"page, {name}: lines and a correction", later(lambda: value(name), want), want); d.add("Scratch that."); want = want[:want.index("here.") + 5]
            if not many: want = want[:-1]           # one line and one sentence: no full stop
            check(f"page, {name}: scratch that", later(lambda: value(name), want), want); print(f"      {name}: four changes in {1000 * took:.0f} ms")
        into("body"); tab.js("(e=>{e.value='I think we';e.setSelectionRange(10,10)})(document.getElementById('body'))"); time.sleep(.2); s, d = fresh(window); d.add("Should go now."); check("page: goes on in the middle of a sentence", later(lambda: value("body"), "I think we should go now."), "I think we should go now.")
        tab.js("(e=>{e.value='AB';e.setSelectionRange(1,1)})(document.getElementById('body'))"); time.sleep(.2); d.add("Wait."); d.add("No, make that Friday."); later(lambda: "Friday." in value("body"), True); check("page: his own letters are never taken back", {"A", "B"} <= set(value("body")) and value("body").count("B") == 1, True)
        def neat(text): return "I think we should not go, because the lamp is broken." if "lamp" in text else "Something else entirely."
        tab.js("document.getElementById('body').value=''"); s, d = fresh(window, tidy=neat); d.neat = True; d.add("I think we we should not go because the the lamp is broken"); d.add("Done."); check("tidied up at the end", (later(lambda: value("body"), neat("lamp")), s.over), (neat("lamp"), ["Tidied up"]))
        tab.js("document.getElementById('body').value=''"); s, d = fresh(window, tidy=neat); d.neat = True; d.add("Please call Ada about the invoice today."); d.add("Done."); check("but not into something else", (later(lambda: value("body"), "Please call Ada about the invoice today."), s.over), ("Please call Ada about the invoice today.", ["Left as you said it"]))
        # and the real thing: speech, letter by letter into a page
        model = ears.load()
        for key in (False, True):
            tab.js("document.getElementById('body').value='';T.body=[]"); into("body"); s, d = fresh(window); d = dictate.Dictation(s); s.over.clear(); d.start(key, {}, model); a = np.concatenate((np.zeros(4000), D.clip("day"), np.zeros(3200 if key else 16000)))
            t0 = time.time()
            for i in range(0, len(a), 512): d.feed((a[i:i + 512] * 32767).astype(np.int16).tobytes()); wait = t0 + (i + 512) / 16000 - time.time(); wait > 0 and time.sleep(wait)
            stop = time.time(); d.end(); end = time.time() + 5
            while not s.over and time.time() < end: time.sleep(.01)
            check(f"speech into a page, {'with the key' if key else 'as he speaks'}", later(lambda: value("body"), D.SAID["day"][1]), D.SAID["day"][1]); T = tab.js("T.body"); print(f"      first letter {T[0][0] / 1000 - t0 - .25:.2f} s after he begins, last {T[-1][0] / 1000 - stop:+.2f} s after the {'key is let go' if key else 'clip is over, which is 1 s after the last word'}")
        tab.close()
    finally:
        lc.stop(); h.close(); "k" in locals() and k.p.poll() is None and k.close()


def bar():
    """The real bar, its microphone replaced by a clip, the app's own way from there to the box, and the settings page. No call."""
    import shutil, subprocess, threading
    from pathlib import Path
    import app, app_test, stage, ears, dictate_say as D
    from lab_chrome import port
    D.clip("day"); D.clip("line", "Zira")          # the window plays the files, so they have to be there
    out = Path(SCRATCH + "/bar"); shutil.rmtree(out, ignore_errors=True); (out / "data").mkdir(parents=True)
    server = app.Server(port=port(), logs=out / "data/calls", clips=D.OUT); server.set(words="Yavuz"); s, _, box = pad(); real = app.Session.__new__(app.Session); real.alone = False
    real.push, real.log, real.lane, real.data, real.pending, real.active, real.state, real.host, real.terppilot, real.desktop = server.push, lambda *a, **k: None, threading.RLock(), out / "data", None, None, "idle", s.host, s.terppilot, s.desktop
    heard = []; real.door, real.head, real.own, s.host.clicked = threading.Lock(), None, set(), lambda d: None; real.voice, real.ears, real.call, real.moved = Fake(know=lambda t: None), Fake(model=ears.load(), up=threading.Event(), feed=lambda d: heard.append(d)), "", 0; real.forget(); server.session = real
    server.run(); p = stage.shell(server.port, server.key, out / "data/shell.json", "--show-in-captures=1", "--test"); at = [0]
    def js(code, window="capsule"):
        at[0] += 1; server.push(t="shell", do="test", id=at[0], window=window, js=code); end = time.time() + 8
        while time.time() < end:
            for _, m in list(server.seen.queue):
                if m.get("t") == "test" and m.get("id") == at[0]: return m["out"]
            time.sleep(.01)
        raise RuntimeError(code)
    def until(ok, wait=6):
        end = time.time() + wait
        while not ok() and time.time() < end: time.sleep(.02)
        return bool(ok())
    shot = lambda name: (app_test.picture(server.windows["capsule"], "x"), shutil.move(app_test.OUT / "x.png", out / f"{name}.png"))
    look = lambda: js("[document.body.className.split(' ')[0],$('main').hidden?'':$('main').textContent,!!mic,text[0],text[1]]")
    before, dictate.Box.before = dictate.Box.before, lambda b, k: box.text[-k:]
    try:
        until(lambda: getattr(server, "windows", None) and server.socket, 15); server.push(t="ready"); js("navigator.mediaDevices.getUserMedia=async()=>pretend();1"); time.sleep(.5); check("nothing is open before", look()[2], False)
        t = time.perf_counter(); real.key_held(True); until(lambda: js("!!mic")); print(f"      microphone (a pretend one) open {1000 * (time.perf_counter() - t):.0f} ms after the key"); time.sleep(.2)
        check("the key is held: lit, and it says what to do", look(), ["on", "Done", True, "Listening", "Let go to type it"]); shot("held"); js("feed('day-David');1"); check("his words show in the bar", until(lambda: "coffee" in js("text[0]"), 12)); shot("words")
        until(lambda: any(m.get("t") == "clip end" for _, m in list(server.seen.queue)), 1); time.sleep(1); check("nothing is typed while the key is down", box.text, ""); t = time.perf_counter(); real.key_held(False)
        check("let go: it is typed", until(lambda: box.text == D.SAID["day"][1]), True); print(f"      typed {1000 * (time.perf_counter() - t):.0f} ms after letting go: {box.text!r}")
        check("and the microphone is closed", until(lambda: not js("!!mic||own")) and real.mode, ""); time.sleep(.3); check("the bar rests", look()[0], "off"); shot("after")
        box.text = ""; real.key_held(True); real.key_held(False); until(lambda: js("!!mic")); check("a tap: it goes on", (real.dictation.on, look()[4]), (True, "Press the key again to end")); js("feed('line-Zira');1"); check("words appear while he speaks", until(lambda: box.text.startswith("Dear"), 5))
        until(lambda: "regards" in box.text, 12); time.sleep(.5); js("$('main').click();1"); check("its button ends it", until(lambda: not real.dictation.on)); check("all of it", box.text, D.SAID["line"][1])
        box.text = ""; real.key_held(True); until(lambda: js("!!mic")); time.sleep(1); real.key_held(False); until(lambda: not real.dictation.on); check("he held it and said nothing: nothing is typed", box.text, "")
        real.pending = object(); real.key_held(True); real.key_held(False); check("not while a yes is open", real.dictation.on, False); real.pending = None; check("the usual ears heard none of it", heard, [])
        box.text = ""; real.key_held(True); until(lambda: js("!!mic")); real.dictation.drop(); real.key_held(False); check("stopped: closed, nothing typed", (until(lambda: not js("!!mic")), box.text), (True, ""))
        js("window.was=navigator.mediaDevices.getUserMedia;navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('','NotFoundError')};1"); real.key_held(True); check("no microphone: he is told", until(lambda: "No microphone" in js("text[0]") and not js("own")) and real.dictation.on, False); real.key_held(False); js("navigator.mediaDevices.getUserMedia=was;1")
        real.ears = Fake(model=None, up=threading.Event()); real.ears.up.set(); real.key_held(True); check("no ears: he is told, and no microphone", (real.dictation.on, js("!!mic"), until(lambda: "ears are off" in js("text[0]"))), (False, False, True)); real.key_held(False)
        # in a call: the voice service gets silence, the microphone stays, and afterwards it hears him again
        js("window.track=1;mic=pretend();pc={getSenders:()=>[{replaceTrack:async t=>{window.track=t}}],close(){}};mood='listening';1"); server.push(t="mode", to="dictate", text="Dictating"); time.sleep(.2); a = js("[window.track===null,!!mic]"); server.push(t="mode", to="", text=""); time.sleep(.2); check("in a call: silence for the voice service only while it lasts", (a, js("[window.track===mic.getAudioTracks()[0],!!mic]")), ([True, True], [True, True]))
        silent = lambda: js("window.track===null"); got = []
        for m in (dict(to="hold", here=True), dict(to=""), dict(to="hold"), dict(to=""), dict(to="hold", here=True), "a question", dict(to="")):
            if m == "a question": server.push(t="hold", what="Send it", item=""); time.sleep(.2); server.push(t="held", yes=False)
            else: server.push(t="mode", text="", **m)
            time.sleep(.2); got.append(silent())
        check("on hold: the voice service gets silence when this PC's ears wait for him, also after a question, and hears him again when he is back", got, [True, False, False, False, True, True, False])
        js("pc=null;mic=null;way='';1"); server.push(t="hold", what='Send "I will come" in Chat', item=""); time.sleep(.2); asks = js("text[0]"); server.push(t="mode", to="dictate", text="send it yes please"); time.sleep(.2); server.push(t="mode", to="", text="Done"); time.sleep(.2)
        check("a question is never covered by his words", ("Send" in asks, js("[text[0],holding]")), (True, [asks, True])); server.push(t="held", yes=False)
        server.push(t="mode", to="", text="Changed", sub='Say "undo that" for the old text'); time.sleep(.3); check("a changed text: the bar says how it comes back", js("[text[0],text[1]]"), ["Changed", 'Say "undo that" for the old text']); shot("changed")
        server.session = None; server.push(t="shell", do="open-panel", page="settings"); until(lambda: server.windows.get("panel"), 10); time.sleep(2.5); P = lambda code: js(code, "panel"); app_test.picture(server.windows["panel"], "x"); shutil.move(app_test.OUT / "x.png", out / "settings.png")
        check("settings: his words are there", P("document.getElementById('own').value"), "Yavuz"); P("(e=>{e.value='Yavuz\\ncloud code = Claude Code';e.onchange()})(document.getElementById('own'));1"); check("and are kept", until(lambda: "cloud code" in server.settings["words"]))
        P("(b=>{b.click();b.onkeydown(new KeyboardEvent('keydown',{key:'F9',code:'F9'}))})(document.querySelector('[aria-label=\"Change the key for dictation\"]'));1"); check("another key", until(lambda: server.settings["hold"] == "F9")); check("his page shows it", P("document.querySelector('[aria-label=\"Change the key for dictation\"]').textContent"), "F9")
        trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the window", trouble, [])
    finally:
        dictate.Box.before = before; subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)


def main():
    if "speech" in sys.argv: speech()
    elif "boxes" in sys.argv: boxes()
    elif "bar" in sys.argv: bar()
    else: rules(); go(); windows(); emoji(); halfway(); streams(); pages(); onward()
    print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.stdout.flush(); os._exit(bool(bad))


if __name__ == "__main__": main()
