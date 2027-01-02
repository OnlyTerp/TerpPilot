"""How src/inkling.npz is made: what it learns from, how it learns, and how it is measured. Nobody needs this to run TerpPilot.

    python lab/inkling_build.py FOLDER fetch          the open data, about 150 MB
    python lab/inkling_build.py FOLDER learn first    a net that has only read lab/inkling. It says which of our wishes a sentence of the open data is, where people's own label for it allows that
    python lab/inkling_build.py FOLDER learn 1        one net, some minutes on four cores; then learn 2 for the other
    python lab/inkling_build.py FOLDER write          src/inkling.npz
    python lab/inkling_build.py FOLDER measure        on what it never read. What the real program then does with it: lab/inkling_test.py

Needs "pip install torch" for learning only.

What it learns from:
    lab/inkling/wishes.tsv   what is wanted, who wrote it (1 to 6), and a sentence with places for values. Written by six Claude agents, each as other kinds of speakers, who saw nothing but lab/inkling/intents.tsv
    lab/inkling/others.tsv   sentences that sound like a wish and must not be carried out as one: "write to Mia that I muted the call". Written by three more
    values, politeness, fillers, reasons, slips of a speech model and corrections are put in below, at random, and so are two wishes at once, wishes for later, and wishes inside something to write
    MASSIVE 1.1 en-US (Amazon, CC BY 4.0, from SLURP, CC BY 4.0), CLINC150 (CC BY 3.0) and Taskmaster-1 (Google, CC BY 4.0): what people wrote or said to assistants, and to each other
    every second line of lab/plaintalk.txt
Nobody's calls, logs or recordings are in it. Claude's terms allow its sentences for a small sorter of this kind, and not for a model that competes with it: support.claude.com, article 12326764.

What it is measured on, and never read: lab/inkling/held.tsv, by an agent who did not see the others; the other lines of plaintalk.txt; the dev part of MASSIVE and CLINC150; other dialogues of Taskmaster-1; and lab/everyday.
"""
import collections, functools, json, multiprocessing, os, random, re, sys, tarfile, time as clocks, urllib.request, zlib
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "src")]
import inkling
HERE = ROOT / "lab/inkling"
if __name__ == "__main__" and len(sys.argv) > 2: os.environ["INKLING_WORK"] = str(Path(sys.argv[1]).resolve())          # the processes it starts read it too
WORK = Path(os.environ.get("INKLING_WORK", ".")); R = random
TAGS = ["-", "n", "dur", "time", "day", "what", "item", "list", "app", "place", "q"]; NAMES = ["none", *inkling.PLAIN]; MOST = 40


# ---- made-up values, and what people put around a wish ---------------------------------
ONES = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))


def spell(n):
    if n < 1: return "zero"
    if n < 20: return ONES[n - 1]
    if n == 100: return R.choice(["a hundred", "one hundred", "hundred"])
    t = [w for w, v in TENS.items() if v == n // 10 * 10][0]
    return t if n % 10 == 0 else f"{t} {ONES[n % 10 - 1]}"


def num(n): return spell(n) if R.random() < .6 else str(n)
def level():
    n = R.choice([5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100, R.randint(1, 99)])
    return num(n) + R.choice(["", "", "", " percent"])  if R.random() < .93 else R.choice(["half", "a quarter", "a third", "three quarters", "halfway"])


def dur(short=False):
    r = R.random()
    if short: return R.choice([f"{num(R.choice([5, 10, 15, 20, 30, 40, 45, 90]))} {R.choice(['seconds', 'secs', 'seconds'])}", f"{num(R.randint(2, 12))} {R.choice(['minutes', 'mins'])}", "a minute", "half a minute", "one minute", "ten seconds", "thirty seconds", "a couple of minutes", "a few seconds"])
    if r < .6: return f"{num(R.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 18, 20, 25, 30, 35, 40, 45, 50, 90]))} {R.choice(['minutes', 'minutes', 'minutes', 'mins', 'minute'])}"
    if r < .7: return f"{num(R.randint(2, 9))} {R.choice(['hours', 'hours', 'hrs'])}"
    if r < .8: return f"{num(R.choice([10, 20, 30, 45, 60, 90]))} {R.choice(['seconds', 'secs'])}"
    return R.choice(["half an hour", "an hour", "a minute", "an hour and a half", "a quarter of an hour", "one hour", "two and a half minutes", "three and a half minutes", "one and a half hours", "an hour and twenty minutes", "two hours and ten minutes", "a couple of minutes", "half a minute", "forty five minutes"])


DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
def day(): return R.choice(["tomorrow", "tomorrow", "tonight", "today", "this afternoon", "this evening", "this weekend", "tomorrow morning", "tomorrow night", "tomorrow afternoon", "later today", "on the weekend", "next week", "this morning", "right now",
                            "on " + R.choice(DAYS), "on " + R.choice(DAYS), "this " + R.choice(DAYS), R.choice(DAYS), "next " + R.choice(DAYS), R.choice(DAYS) + " morning"])


def clock():
    h, r = R.randint(1, 12), R.random(); w = spell(h) if R.random() < .6 else str(h)
    if r < .4: t = w
    elif r < .5: t = f"{w} o'clock"
    elif r < .7:
        m = R.choice([5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55]); t = R.choice([f"{h}:{m:02}", f"{h}:{m:02}", f"{spell(h)} {spell(m)}" if m > 5 else f"{spell(h)} oh five"])
    elif r < .95: t = f"{R.choice(['half', 'quarter', 'a quarter', 'ten', 'twenty', 'five'])} {R.choice(['past', 'past', 'to'])} {w}".replace("half to", "half past")
    else: return R.choice(["noon", "midnight", "midday"])
    return t + R.choice(["", "", "", "", " am", " pm", " in the morning", " in the evening", " sharp", " tonight"])


def time():
    r = R.random()
    if r < .4: return R.choice(["at ", "at ", "at ", "", "around ", "by "]) + clock()
    if r < .6: return R.choice(["tomorrow", "tomorrow", "on " + R.choice(DAYS), "tonight", "tomorrow morning", R.choice(DAYS), "this evening"]) + R.choice([" at ", " at ", " "]) + clock()
    if r < .75: return "at " + clock().split(" in the")[0].split(" ton")[0] + R.choice([" tomorrow", " on " + R.choice(DAYS), " tomorrow morning", " tonight", " today"])
    if r < .95: return "in " + dur()
    return dur() + " from now"


APPS = """spotify|discord|chrome|firefox|edge|brave|steam|obs|word|excel|outlook|powerpoint|teams|slack|zoom|notepad|calculator|paint|photoshop|premiere|blender|unity|visual studio code|vs code|vscode|notion|obsidian|telegram|whatsapp|signal|skype|vlc|itunes|youtube|netflix|twitch|gmail|reddit|twitter|x|facebook|instagram|amazon|ebay|github|file explorer|explorer|the browser|my browser|task manager|settings|the terminal|terminal|powershell|the calendar|my calendar|my mail|my email|the calculator|the store|epic games|the epic launcher|battle net|roblox|minecraft|fortnite|valorant|league|audacity|gimp|figma|canva|davinci|davinci resolve|adobe reader|acrobat|libreoffice|one note|onenote|onedrive|dropbox|google docs|google drive|google maps|maps|trello|jira|linear|chat gpt|chatgpt|claude|cursor|filmora|capcut|streamlabs|the xbox app|geforce experience|nvidia control panel|afterburner|wikipedia|hacker news|pinterest|linkedin|tiktok|paypal|the bbc|disney plus|hulu|prime video|deezer|tidal|soundcloud|winamp|foobar|kodi|plex|sticky notes|snipping tool|photos|the camera|control panel|device manager|word pad|media player|quickbooks|sketchup|autocad|matlab|rstudio|pycharm|eclipse|android studio|xcode|docker|postman|filezilla|putty|virtualbox|bitwarden|one password|evernote|todoist|zotero|kindle|calibre|anki|duolingo""".split("|")
SYL = "ba be bo da do fa fi ga go ka ki ko la li lo ma mi mo na ni no pa pi ra ri ro sa si so ta ti to va vi vo za zo tron lex mix pad flow base ly fy hub cast desk note quill bird fox".split()
def fake(): return "".join(R.sample(SYL, R.choice([2, 2, 3])))
def app(): return R.choice(APPS) if R.random() < .9 else fake()
PLACES = "lisbon london paris berlin new york|chicago|miami|madrid|rome|oslo|bergen|vienna|prague|tokyo|osaka|seoul|sydney|melbourne|toronto|vancouver|mexico city|lima|bogota|cape town|nairobi|cairo|istanbul|athens|dublin|cork|edinburgh|glasgow|manchester|leeds|brighton|boston|denver|austin|dallas|houston|phoenix|seattle|portland|san francisco|los angeles|san diego|las vegas|new orleans|atlanta|orlando|honolulu|anchorage|montreal|barcelona|valencia|porto|milan|naples|zurich|geneva|munich|hamburg|cologne|frankfurt|warsaw|krakow|budapest|bucharest|sofia|helsinki|stockholm|copenhagen|reykjavik|dubai|mumbai|delhi|bangkok|singapore|hanoi|manila|jakarta|auckland|buenos aires|santiago|rio|sao paulo".replace("lisbon london paris berlin new york", "lisbon|london|paris|berlin|new york").split("|")
FOOD = "milk eggs bread butter cheese bananas apples oranges lemons limes tomatoes potatoes onions garlic carrots rice pasta flour sugar salt pepper coffee tea juice water beer wine yogurt cream chicken beef fish salmon tofu beans lentils spinach lettuce cucumbers mushrooms cereal oats honey jam chocolate cookies crisps chips nuts soap shampoo toothpaste batteries sponges napkins ketchup mustard mayo vinegar cinnamon basil parsley avocados grapes strawberries blueberries melons".split() + \
       "toilet paper|paper towels|olive oil|dish soap|cat food|dog food|bin bags|light bulbs|oat milk|orange juice|peanut butter|ice cream|washing powder|laundry detergent|frozen peas|baking powder|sour cream|brown sugar|green tea|tin foil|a birthday card|some flowers|two lemons|a dozen eggs|six eggs|three onions|a bag of rice|a loaf of bread|two cartons of milk|a pound of butter".split("|")
def food():
    n = R.choice([1, 1, 1, 1, 2, 2, 3]); x = R.sample(FOOD, n); return x[0] if n == 1 else f"{', '.join(x[:-1]) if R.random() < .4 else ' '.join(x[:-1])} and {x[-1]}"
VERBS = """call {who}|ring {who}|text {who}|email {who}|write back to {who}|pay the {bill} bill|pay the {bill}|book the {appt}|book a {appt} appointment|pick up {thing}|pick up the kids|pick up the dry cleaning|drop off {thing}|return {thing}|buy {thing}|order {thing}|water the plants|feed the {pet}|walk the {pet}|take out the trash|take the bins out|put the bins out|take my pills|take my vitamins|take the {dish} out of the oven|take the {dish} out|check the oven|check the {dish}|turn off the oven|move the car|move the laundry|start the dishwasher|empty the dishwasher|do the laundry|fold the washing|clean the kitchen|clean the bathroom|vacuum the hallway|renew my passport|renew the insurance|cancel the gym|send the invoice|send the report|finish the {doc}|review the {doc}|print the {doc}|hand in the {doc}|read the {doc}|go to the {appt}|leave for the {appt}|leave|stretch|drink some water|stand up|get up|join the call|join the standup|check on {who}|wish {who} a happy birthday|give {who} the keys back|ask {who} about the {doc}|talk to {who} about the {doc}|back up my files|update the website|charge my headphones|fix the {thing2}|look for my keys|get gas|wash the car|defrost the chicken|marinate the chicken|sign the permission slip|register for the {appt}|get the {who} present""".split("|")
WHO = "mom dad sam lena maya kim priya ben ana oscar theo rosa marcus dana felix nora omar yuki grandma|the plumber|the landlord|the school|the bank|the dentist|the doctor|my sister|my brother|my boss|aunt carol|the garage|the vet|the office".replace(" ", "|", 18).split("|")
def verb():
    t = R.choice(VERBS)
    for k, v in dict(who=WHO, bill="gas water electricity phone internet rent credit card insurance".split(), appt="dentist doctor haircut vet meeting concert interview yoga class course".split(), thing="the parcel|a new charger|the cake|the tickets|the library books|a present|the car|some paint|new shoes|the medicine|a screwdriver".split("|"), pet="cat dog fish rabbit hamster".split(), dish="pizza bread cake roast pasta rice lasagna chicken pie cookies".split(),
                     doc="report essay contract slides homework spreadsheet presentation proposal thesis budget letter form".split(), thing2="tap bike door shelf printer fence lamp".split()).items():
        t = t.replace("{" + k + "}", R.choice(v))
    return t
FACTS = """{who} is allergic to nuts|my dog is called {pet}|my cat is called {pet}|i park on level three|i parked on level {n}|the spare key is under the {place}|the wifi password is on the {place}|the meeting got moved to {day}|{who}'s birthday is in {month}|{who} likes {food}|i hate {food}|i prefer window seats|i take my coffee black|my shoe size is {n}|the garage code is {n}|my desk is number {n}|the rent is due on the first|{who} moved to {town}|the boiler was serviced in {month}|i work from home on {day}|the plumber comes on {day}|we use the blue template for invoices|the client wants it in {food2}|{who} doesn't eat meat|my locker is number {n}|the lease ends in {month}|trash day is {day}|my favorite color is {food2}|{who} works at the {place2}|the kids finish school at {clock}|the good scissors are in the {place}|i call {who} the boss|we agreed on {n} percent|the printer needs the thick paper|the gate closes at {clock}|my car is a grey one|i sit in row {n}|the backup runs on {day}""".split("|")
def fact():
    t = R.choice(FACTS)
    while "{" in t:
        k = t[t.index("{") + 1:t.index("}")]
        v = dict(who=lambda: R.choice(WHO), pet=lambda: R.choice("biscuit miso luna max pepper rocky daisy coco".split()), n=lambda: num(R.randint(2, 99)), place=lambda: R.choice("fridge mat flowerpot kitchen drawer shelf desk garage hallway".split()), place2=lambda: R.choice("bakery library hospital bank school".split()), day=lambda: R.choice(DAYS), month=lambda: R.choice("january march may june august october december".split()), food=lambda: R.choice(FOOD[:50]), food2=lambda: R.choice("blue green red yellow grey".split()), town=lambda: R.choice(PLACES), clock=clock)[k]()
        t = t.replace("{" + k + "}", v, 1)
    return t
ARTISTS = "taylor swift|daft punk|queen|the beatles|miles davis|radiohead|drake|adele|metallica|bad bunny|abba|the rolling stones|billie eilish|kendrick lamar|coldplay|nirvana|fleetwood mac|johnny cash|bach|mozart|chopin|vivaldi|lana del rey|the weeknd|pink floyd|led zeppelin|david bowie|prince|beyonce|rihanna|arctic monkeys|gorillaz|hans zimmer|ludovico einaudi|dua lipa|elton john|bob marley|nina simone|frank sinatra|ed sheeran|linkin park|tame impala|the cure|depeche mode|massive attack".split("|")
GENRES = "jazz|lofi|lo-fi beats|techno|classical music|classical|rock|metal|hip hop|house music|chill music|some blues|country|reggae|k pop|eighties music|nineties hits|piano music|focus music|rain sounds|workout music|christmas songs|ambient|drum and bass|funk|soul|indie|movie soundtracks|bossa nova|opera|punk|something calm|something upbeat|dinner music|party music|sleep sounds|white noise".split("|")
SONGS = "bohemian rhapsody|hey jude|blinding lights|dancing queen|smells like teen spirit|africa|take on me|hotel california|billie jean|thriller|wonderwall|mr brightside|clocks|imagine|yesterday|hallelujah|purple rain|bad guy|levitating|despacito|smooth operator|the four seasons|moonlight sonata|rolling in the deep|shape of you|space oddity|stairway to heaven|clair de lune|sweet caroline|stand by me|shake it off".split("|")
def tune():
    r = R.random()
    return R.choice(ARTISTS) if r < .3 else R.choice(GENRES) if r < .6 else R.choice(SONGS) if r < .75 else f"{R.choice(SONGS)} by {R.choice(ARTISTS)}" if r < .9 else R.choice(["the new {} album", "something by {}", "some {}", "the latest {} song", "the best of {}"]).replace("{}", R.choice(ARTISTS))
QUERIES = """best pizza in {town}|cheap flights to {town}|how to tie a tie|how to boil an egg|how to clean a cast iron pan|hotels in {town}|used bikes|{artist} tour dates|{artist} live|lofi hip hop|cat videos|funny cat videos|guitar lessons for beginners|a banana bread recipe|a recipe for {food} soup|{food} recipes|the capital of peru|train times to {town}|running shoes|noise cancelling headphones|a good laptop under a thousand|python tutorials|excel pivot table tutorial|how to change a tire|how long to roast a chicken|the weather radar|symptoms of a cold|standing desks|weather in {town}|the opening hours of the museum in {town}|a dentist near me|pizza near me|vintage lamps|{artist} interview|minecraft redstone tutorials|elden ring boss guide|how to fix a leaking tap|yoga for beginners|the history of {town}|jobs in {town}|electric cars|second hand sofas|wedding venues|gluten free bakeries|knitting patterns|{food} nutrition|what year the titanic sank|how tall the eiffel tower is|local news|football results|the {town} marathon|drone footage of {town}|speedruns|a tutorial on blender materials|the fastest way to peel garlic|unreal engine lighting|documentaries about whales|ten minute workouts""".split("|")
def query():
    t = R.choice(QUERIES)
    for k, v in dict(town=PLACES, artist=ARTISTS, food=FOOD[:50]).items(): t = t.replace("{" + k + "}", R.choice(v))
    return t
LISTS = "packing|gift|wish|christmas|camping|holiday|work|party|movie|book|reading|birthday|ikea|hardware store|moving|garden|chores|weekend|school|bucket|travel|office|project|recipe|guest|cleaning|pharmacy".split("|")
TABS = "youtube|twitter|gmail|mail|email|github|invoice|spreadsheet|google docs|amazon|netflix|recipe|bank|reddit|wikipedia|calendar|docs|music|weather|news|trello|jira|flights|hotel|spotify|twitch|map|pull request|order|chat gpt|notion|linkedin|facebook|tax|homework|dashboard|analytics".split("|")
FOLDERS = "downloads|downloads|downloads|download|documents|documents|pictures|photos|videos|music|desktop|screenshots".split("|")
PAGES = "bluetooth|bluetooth|wifi|wi-fi|display|sound|mouse|keyboard|printer|battery|microphone|camera|update|updates|night light|power|storage|language|taskbar|privacy|notification|network|time|date and time|vpn|font|background|touchpad".split("|")
TOPICS = "my dog|my cat|the garage|{who}|{who}|my car|the apartment|my job|the kitchen project|our holiday|the invoice for {who}|my schedule|{who}'s birthday|the new client|the server|my diet|the landlord|the boiler|my shoe size|the school run|our budget|the band".split("|")
def topic(): return R.choice(TOPICS).replace("{who}", R.choice(WHO))


def fill(slot, intent):
    if slot == "n": return level()
    if slot == "dur": return dur(intent in ("ahead", "rewind"))
    if slot == "time": return time()
    if slot == "day": return day()
    if slot == "what":
        if intent == "timer_for": return R.choice(["the pasta", "pasta", "the eggs", "eggs", "the pizza", "the tea", "tea", "the rice", "the oven", "the laundry", "my break", "a nap", "the bread", "the cookies", "homework", "reading", "the washing machine", "stretching", "my workout", "the chicken", "the cake", "studying", "meditation", "the roast", "the potatoes"])
        if intent == "remind": return verb() if R.random() < .75 else anything("wish")
        if intent == "remember" and R.random() < .5: return anything("fact")
        return fact() if intent == "remember" or R.random() < .7 else ("to " if R.random() < .3 else "") + verb()
    if slot == "item" and R.random() < .3: return anything("thing" if intent.startswith("shop") else "wish")
    if slot == "item": return food() if intent.startswith("shop") else verb() if intent.startswith("todo") else R.choice([lambda: R.choice(["sunscreen", "a tent", "socks", "a phone charger", "dune", "the matrix", "a scarf for mom", "screws", "a drill", "passports", "swimsuits", "a lego set", "paint", "curtains", "fairy lights", "aspirin", "plasters", "the hobbit", "invite the neighbours", "hand cream", "a raincoat", "toothbrushes", "headphones", "candles"]), food, verb])()
    if slot == "list": return R.choice(LISTS)
    if slot == "app": return app()
    if slot == "place": return R.choice(PLACES)
    if intent == "play": return tune()
    if intent in ("search", "search_youtube"): return query() if R.random() < .5 else anything("question") if R.random() < .7 else "how to " + anything("wish")
    if intent == "goto_tab": return R.choice(TABS)
    if intent == "open_folder": return R.choice(FOLDERS)
    if intent == "settings": return R.choice(PAGES)
    if intent == "recall": return topic()
    raise KeyError((slot, intent))


HEAD = "hey|okay|ok|ok so|okay so|um|uh|so|right|alright|well|oh|hey terp|terp|hi|yo|please|can you|could you|can you please|could you please|would you|would you mind|can you just|could you just|just|quickly|hey can you|uh can you|i need you to|i want you to|i'd like you to|go ahead and|let's|yeah|actually|now|oh and|listen|ugh|sorry|excuse me|be a dear and|when you have a second|hey could you".split("|")
IMPER = {x for x in HEAD if x.split()[-1] in ("you", "just", "to", "and", "please", "mind", "let's")}
TAIL = "please|thanks|thank you|for me|for me please|would you|will you|real quick|quickly|now|right now|okay|if you can|if you don't mind|cheers|man|bro|dude|terp|then|again please|mate|if that's okay|would ya|when you get a chance|there|yeah|ok|you know".split("|")
WHY = """i can't hear myself think|my ears hurt|the baby is asleep|she's sleeping|i'm on the phone|someone's at the door|the phone's ringing|the neighbours are complaining|it's getting late|my eyes are killing me|i've got a headache|it's too dark in here|i can barely see|i can't see a thing|i can't read this|it's giving me a headache|i'm in a meeting|the meeting's about to start|i'm late already|i'm in the middle of something|my hands are full|my hands are wet|i'm cooking|i'm driving in a bit|i'll be back in a minute|i'm about to head out|we have guests|it's all in the way|i have too much open|it's eating my memory|i'm done with it|i'm finished here|i don't need it anymore|i need the space|i want to concentrate|i need to focus|i wanted to check something|i keep forgetting|before i forget|i always forget|i have no idea|just curious|i lost track|i lost my place|i got distracted|i missed that|i zoned out|that was too fast|he talks so fast|i love this one|this is my jam|i'm bored|it's boring|this one's annoying|i hate this song|i've heard it a hundred times|it's stuck|it's acting weird|nothing's happening|it won't load|the kids are here|dinner's nearly ready|i'm starving|we ran out|we're almost out|there's none left|it's on the way|my boss is coming|he's calling in five minutes|i'm presenting in a minute|it's distracting|that'd be great|that would help a lot|i can't find it|i don't know where it went|it was here a second ago|i closed it by accident|the whole office can hear it|my roommate's asleep|i'm trying to work here|i'm tired|it's been a long day|i'm so behind today|there's too much going on|i think that's enough for now|i'm going out later|i have a flight to catch|i need it for work|it's for my daughter|i'm building a shelf|i'm moving stuff around|the font is tiny|the screen is so bright|it's midnight here|it's like a cave in here|it's freezing in here|the sun's right in my face""".split("|")


@functools.cache
def pool(kind):
    """What stands in a value can be about anything, also about what is a wish elsewhere: "put close the account on my to-do list", "google how to mute a trumpet"."""
    if kind == "wish": return [t for i, t, _ in wishes() if "{" not in t and not ASK.match(t) and 2 <= len(t.split()) <= 7 and t.split()[0] not in SAID_FIRST]
    if kind == "question": return [t for label, toks, _ in clinc("train") if 3 <= len(toks) <= 11 and (t := " ".join(w for w, _ in toks)).split()[0] in ("how", "what", "what's", "why", "where", "who", "when", "best", "is", "are", "can", "do", "does")]
    said = [" ".join(tokens(l)).rstrip(" .,") for l in chatter() + talk()]
    if kind == "thing": return [t for t in said if 1 < len(t.split()) <= 3 and not re.search(r"[.,?!']|\b(?:yes|no|ok|okay|thanks|thank|you|i|is|are|it|that|please|sure|for|and|or|not|the)\b", t)]
    return [t for t in said if 4 <= len(t.split()) <= (13 if kind == "fact" else 10) and re.match(r"(?:i|i'm|i've|i'll|my|we|we're|he|he's|she|she's|they|they're|there's|it's|the)\b", t) and not re.search(r"[?]|\b(?:would like|want you|can you|could you|please|you)\b", t)]
def anything(kind): return R.choice(pool(kind))
SAID_FIRST = set("i i'm i've it it's this the my there there's we he she they that that's uh um hey yo bro okay ok so please can could would will no not oh ugh and right well dear sorry excuse let me".split())


# ---- sentences out of them ---------------------------------------------------------------
def tokens(text): return [t.replace("’", "'") for t in inkling.TOKEN.findall(text.lower())]
def tidy(toks):                      # what stands between two clauses, as one mark
    out = []
    for t, g in toks:
        t = {"!": ".", ";": ",", ":": ","}.get(t, t)
        if t in ".,?" and (not out or out[-1][0] in ".,?"): continue
        out.append((t, g))
    while out and out[-1][0] in ".,?": out.pop()
    return out


@functools.cache
def wishes(): return [(i, t, int(w)) for i, w, t in (l.split("\t") for l in (HERE / "wishes.tsv").read_text("utf-8").splitlines())]
@functools.cache
def others(): return [l.split("\t")[1] for l in (HERE / "others.tsv").read_text("utf-8").splitlines()]
@functools.cache
def talk(learn=True): return [l for l in (ROOT / "lab/plaintalk.txt").read_text("utf-8").splitlines() if l.strip()][0 if learn else 1::2]


PREP = {"at", "for", "by", "around", "about", "in", "on", "till", "until", "from"}
def render(template, intent):
    """A phrasing with its slots filled: [(token, tag)]."""
    out = []
    for part in re.split(r"(\{\w+\})", template):
        if m := re.fullmatch(r"\{(\w+)\}", part):
            v = fill(m[1], intent)
            if m[1] == "time" and out and out[-1][0] in PREP and v.split()[0] in PREP: v = v.split(" ", 1)[1]
            if m[1] == "what" and out and out[-1][0] == "for" and v.startswith("to "): v = v[3:]
            out += [(t, m[1]) for t in tokens(v)]
            if m[1] == "n" and template[template.index(part) + len(part):].lstrip().startswith("percent"): out = [x for x in out if x != ("percent", "n")]
        else: out += [(t, "-") for t in tokens(part)]
    return out


flat = lambda text: [(t, "-") for t in tokens(text)]
NEAR = dict(u="iy", i="ue", e="ia", a="es", o="ip", t="ry", n="m", m="n", s="a", r="t", d="sf")
SOUNDS = [("to", "two"), ("two", "to"), ("too", "to"), ("for", "four"), ("four", "for"), ("the", "a"), ("this", "the"), ("that", "the"), ("write", "right"), ("right", "write"), ("their", "there"), ("volume", "volumes"), ("down", "town"), ("up", "of"), ("mute", "mood"), ("tab", "tap"), ("scroll", "scrawl"), ("close", "clothes"), ("pause", "paws"), ("add", "at"),
          ("wake", "weak"), ("timer", "time her"), ("window", "windows"), ("quieter", "quiet her"), ("louder", "loud her"), ("page", "paige"), ("next", "necks"), ("skip", "skips"), ("open", "opened"), ("week", "weak"), ("off", "of"), ("raise", "race"), ("turn", "tern"), ("it's", "its"), ("i'm", "im"), ("what's", "whats"), ("don't", "dont"), ("can't", "cant"), ("i'll", "ill"), ("let's", "lets")]
SOUNDS_OF = collections.defaultdict(list)
for a, b in SOUNDS: SOUNDS_OF[a].append(b)


def noisy(toks, p):
    """What a speech model, or a stutter, does to a sentence. Values of slots stay as they are."""
    out = []
    for k, (t, g) in enumerate(toks):
        r = R.random()
        if g == "-" and r < p * .12 and t in SOUNDS_OF: out += [(x, g) for x in R.choice(SOUNDS_OF[t]).split()]; continue
        if g == "-" and r < p * .02 and len(t) > 4: j = R.randrange(1, len(t)); out.append((t[:j] + t[j + 1:], g)); continue
        if r < p * .04 and t not in ".,?": out.append(("um" if R.random() < .5 else "uh", g if g != "-" and k and toks[k - 1][1] == g else "-"))
        if g == "-" and r > 1 - p * .03 and t not in ".,?": out.append((t, g))          # a word said twice
        out.append((t, g))
    if len(out) > 4 and R.random() < p * .05 and out[0][1] == "-": out = out[1:]
    return out


def dressed(core, plain, imperative=True):
    """The wish with what people say around it. Nothing that is added changes what is meant."""
    out = list(core); mark = lambda: R.choice([[], [], [(",", "-")], [(".", "-")]])
    r = R.random()
    if r < .35:
        h = R.choice(HEAD)
        if h not in IMPER or imperative: out = flat(h) + (mark() if h not in IMPER else []) + out
        if R.random() < .15: out = flat(R.choice(["um", "uh", "so", "hey", "okay", "oh"])) + out
    if R.random() < .25: out += mark() + flat(R.choice(TAIL))
    r = R.random(); why = lambda: flat(R.choice(WHY) if (z := R.random()) < .45 or not plain else R.choice(plain) if z < .6 else R.choice(["", "", "", "", "so ", "because "]) + anything("why") if z < .92 else R.choice(["so i can ", "i need to ", "i have to ", "i'm trying to ", "i want to "]) + (verb() if R.random() < .6 else anything("wish")))
    join = lambda: R.choice([[], [(",", "-")], [(".", "-")], flat("because"), flat("cause"), flat("since"), flat(", i mean")])
    if r < .24: out += R.choice([join, mark])() + why()
    elif r < .34: out = why() + R.choice([mark(), flat("so"), flat(", so"), flat("can you"), flat(". could you")] if imperative else [mark(), flat(", so")]) + out
    return out


def corrected(template, intent):
    """"Volume thirty, no wait, forty": the last one counts, and the first is no value."""
    m = re.search(r"\{(n|dur|time|app|place|item|q)\}", template)
    if not m: return None
    a, b = render(template[:m.start()], intent), render(template[m.end():], intent)
    x, y = (tokens(fill(m[1], intent)) for _ in range(2))
    slip = R.choice(["no wait", "no", "sorry", "i mean", "wait no", "no sorry", "make that", "actually", "uh no", "or no", "i meant", "actually make it", "no no", "wait"])
    v = [(t, "-") for t in x] + [(",", "-")] * (R.random() < .4) + flat(slip) + [(t, m[1]) for t in y]
    return a + v + b if R.random() < .7 else a + [(t, "-") for t in x] + b + flat(slip) + [(t, m[1]) for t in y]


ASK = re.compile(r"^(?:what|when|how|who|where|why|is|are|do|does|did|will|would|could|can|should|which|any|am|has|have|was)\b")
SAY = "write|write in the letter|write to {w}|write back to {w}|tell {w}|text {w}|message {w}|send {w} a message|reply|reply to {w}|answer {w}|post|tweet|type|say|put in the notes for {w}|add a comment|email {w}|let {w} know|ask {w}|leave a note for {w}|write a post|draft an email".split("|")
ONCE = "when {x}|if {x}|as soon as {x}|once {x}|every time {x}|whenever {x}|after {x}|before {x}|the moment {x}|until {x}|unless {x}".split("|")
XS = "the download is done|he calls|i leave|i get home|the meeting starts|the video ends|it rains|she writes back|i say so|the build is green|i open discord|the song is over|the match starts|my mom calls|the timer rings|the battery is low|someone joins|i come back|the render is finished|it gets dark|i go to bed|the page has loaded|the kids are home|i start streaming|the price drops|the ad is over".split("|")
EVERY = "every day|every morning|every evening at eight|every monday|on weekdays|every hour|each night|daily at nine|every friday at five|always|from now on|every ten minutes".split("|")
NOT = "don't|do not|please don't|no don't|never|you don't have to|there's no need to|no need to|don't you dare|you shouldn't|i didn't ask you to|i never said to|not yet don't|whatever you do don't|stop trying to|i don't want you to|we don't need to".split("|")
PAST = "i already|she|he|they|we|yesterday i|my brother|nobody|somebody|i used to|you just|the update".split("|")
HOW = "how do i|how can i|how would i|what happens if i|why would anyone|is there a way to|what's the shortcut to|is it bad to|how long does it take to|can other people see it when i|do you know how to|should i|what's the point if i|is it possible to|show me how to|teach me how to|why can't i|where do i".split("|")


# close to a wish, and another one: a place in a film, the date of another day, the time elsewhere
ELSE = """{go} the {dur} mark|{go} {dur} in|{go} minute {n}|{go} {clock} in the video|{go} the part at {clock}|{go} the {n} minute mark in this video|start from minute {n}|{go} chapter {n}|{go} the part where he talks about it|what's the date on {day}|what date is {day}|what's the date a week from {day}|what date is it in {n} days|what day is the {n}th|which day does the {n}th fall on|what day is {month} {n}|what day was {month} {n}|how many days until {month}|what's the date of {who}'s birthday|
    what day is easter|what time is it in {place}|what's the time in {place} right now|what time does the shop open|what time does it close|what time does {who} land|what time is the match on {day}|what time was it when {who} called|when does the sun set in {month}|what was the weather like in {place} last week|is it warmer in {place} than in {place}|how long until {clock}|how much time until {day}|how long did i sleep|how long is this video|how long does it take to get to {place}""".replace("\n    ", "")
ELSE = [x.replace("{go}", g) for x in ELSE.split("|") for g in (("go to", "jump to", "skip to", "take me to", "skip forward to", "fast forward to", "start at", "get me to") if "{go}" in x else ("",))]


HALT = ", no|, no no|no|no no|nah|nah wait|no wait|wait no|wait|, wait|, actually|, actually no|oh no|hmm|hm no|, sorry|, hang on|, hold on|oh wait|ah no|, oh|or|uh no|. no|. no wait|. actually|, scratch that".split("|")
BACK = """forget it|never mind|don't|leave it|leave it as it is|leave it like that|keep it|keep it going|keep it like this|keep it on|let it run|let it play|stay here|stay on this one|stay there|i still need it|i still need this|i was still using that|i'm not done with it|not yet|not now|maybe not|maybe later|it's fine|it's fine like this|that's fine as it is|it's good like this|i changed my mind|i was wrong|don't do that|do nothing|just kidding|i take it back|cancel that|
    this is a good one|i like this one|i want to hear this|i want to see this|i'm still reading|i'm still watching|that's the wrong one|not that one|that was the right one|i didn't mean that|i'll do it myself|i got it|i've got it already|it's done already|it stopped by itself|hold off on that""".replace("\n    ", "").split("|")


def none_from(cores):
    """Sentences with the words of a command that must not be carried out as that command. cores: [(tokens, intent, template)]."""
    (a, ia, ta), (b, ib, tb) = R.sample(cores, 2); bare = [(t, "-") for t, _ in a]; other = [(t, "-") for t, _ in b]; w = R.choice(WHO); r = R.random()
    ask = bool(ASK.match(ta))
    if r < .05: return flat(R.choice(ELSE).replace("{clock}", clock()).replace("{day}", day()).replace("{place}", R.choice(PLACES)).replace("{dur}", dur(True)).replace("{n}", num(R.randint(2, 40))).replace("{who}", w).replace("{month}", R.choice("january march april june july august october december".split())))
    if r < .3:
        if ia == ib or {ia, ib} <= {"weather", "rain", "umbrella", "coat"}: return none_from(cores)
        return bare + flat(R.choice(["and", "and then", "then", "and also", ", then", "and after that", ". and", ", and", "but first", "plus", ".", ","])) + other
    if r < .5: return flat(R.choice(SAY).replace("{w}", w) + R.choice([" that", " ", " saying", " to", ":", " ,"])) + bare
    if r < .65: x = R.choice(ONCE).replace("{x}", R.choice(XS)); return flat(x) + R.choice([[], [(",", "-")]]) + bare if R.random() < .5 else bare + flat(x)
    if r < .72: x = flat(R.choice(EVERY)); return x + bare if R.random() < .4 else bare + x
    if ask: return none_from(cores)
    if r < .82: return flat(R.choice(NOT)) + bare
    if r < .88: return flat(R.choice(HOW)) + bare
    return bare + flat(f"{R.choice(HALT)} {R.choice(BACK)}")


# ---- the open data ----------------------------------------------------------------------
ALLOW = dict(audio_volume_mute="mute", audio_volume_up="louder volume_max volume_set", audio_volume_down="quieter volume_set", alarm_set="alarm", alarm_query="alarms", datetime_query="clock date", weather_query="weather rain umbrella coat sunset", play_music="play", lists_query="shop_read todo_read",
             lists_remove="shop_remove todo_remove", lists_createoradd="shop_add todo_add list_add", calendar_query="my_day next_meeting", music_settings="loop",
             change_volume="louder quieter volume_set volume_max", timer="timer timer_for", alarm="alarm", time="clock", date="date", weather="weather rain umbrella coat", next_song="next_song", shopping_list="shop_read", shopping_list_update="shop_add shop_remove", todo_list="todo_read", todo_list_update="todo_add todo_remove", repeat="say_again", what_can_i_ask_you="help", reminder_update="remind")
SKIP = set("audio_volume_other calendar_set play_radio general_quirky general_greet music_query calendar_remove alarm_remove play_podcasts play_audiobook play_game datetime_convert music_likeness reminder calendar calendar_update play_music timezone maybe yes no greeting cancel spelling translate reset_settings meeting_schedule update_playlist".split()) - {"play_music"}
SPAN = dict(alarm=dict(time="time", date="time", timeofday="time"), weather=dict(place_name="place", date="day", time="day", timeofday="day"), play=dict.fromkeys("artist_name song_name music_genre playlist_name music_descriptor music_album".split(), "q"))


def massive(part):
    for line in open(WORK / "1.1/data/en-US.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r["partition"] != part: continue
        toks, names = [], set()
        for m in re.finditer(r"\[(\w+) : ([^\]]+)\]|[^\[\]]+", r["annot_utt"]):
            if m[1]: names.add(m[1]); toks += [(t, m[1]) for t in tokens(m[2])]
            else: toks += [(t, "-") for t in tokens(m[0])]
        yield r["intent"], toks, names


def clinc(part):
    d = json.load(open(WORK / "clinc.json", encoding="utf-8"))
    for text, label in d[part] + d.get("oos_" + part, []): yield label, [(t, "-") for t in tokens(text)], set()


def opened(part):
    """(source, its label, tokens with our tags, our intents that it may be, are the tags to be trusted)"""
    for src, it in (("massive", massive(part)), ("clinc", clinc(dict(dev="val").get(part, part)))):
        for label, toks, names in it:
            if not toks or label in SKIP or src == "clinc" and label == "play_music": continue
            may = ALLOW.get(label, "").split()
            if label == "datetime_query" and names & {"place_name", "time_zone"}: may = []          # the time elsewhere is not on our list
            if label == "datetime_query" and "date" in names and not {"today"} & {t for t, _ in toks}: may = []
            if label == "play_music" and not names & set(SPAN["play"]): continue
            kind = "alarm" if label == "alarm_set" else "weather" if label == "weather_query" else "play" if label == "play_music" else None
            tags, sure = [(t, SPAN[kind].get(g, "-") if kind else "-") for t, g in toks], bool(kind) or not may or not set(may) & {"volume_set", "timer", "shop_add", "shop_remove", "todo_add", "todo_remove", "list_add", "remind", "alarm"}
            if kind == "play":          # from the first name to the last
                at = [k for k, (_, g) in enumerate(tags) if g == "q"]; tags = [(t, "q" if at[0] <= k <= at[-1] else "-") for k, (t, _) in enumerate(tags)]
            yield src, label, tidy(tags), may, sure


@functools.cache
def chatter(learn=True):
    """What people said to each other in Taskmaster-1. Seven of ten dialogues to learn from, the others to measure on."""
    out = {True: set(), False: set()}
    for f in ("self-dialogs.json", "woz-dialogs.json"):
        for d in json.loads((WORK / f).read_text("utf-8")):
            out[zlib.crc32(d["conversation_id"].encode()) % 10 < 7] |= {t for u in d["utterances"] if 2 <= len((t := " ".join(u["text"].split())).split()) <= 30}
    some = sorted(out[True] if learn else out[False] - out[True]); random.Random(4).shuffle(some); return [l for l in some[:60000 if learn else 20000] if not WISH.search(l)]


WISH = re.compile(r"(?i)\b(?:repeat|say (?:that|it) again|didn'?t (?:catch|hear|get)|speak up|weather|remind me|what time is it|pardon|volume|louder|one more time)\b")          # in there some of it really is one
OPEN = {"1.1.tar.gz": "https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz", "clinc.json": "https://raw.githubusercontent.com/clinc/oos-eval/master/data/data_full.json",
        **{f: f"https://raw.githubusercontent.com/google-research-datasets/Taskmaster/master/TM-1-2019/{f}" for f in ("self-dialogs.json", "woz-dialogs.json")}}


def fetch():
    WORK.mkdir(parents=True, exist_ok=True)
    for name, url in OPEN.items(): (WORK / name).exists() or urllib.request.urlretrieve(url, WORK / name); print(name)
    with tarfile.open(WORK / "1.1.tar.gz") as t: t.extract("1.1/data/en-US.jsonl", WORK, filter="data")


# ---- what one round of learning gets to read ---------------------------------------------
def make(job):
    """n rows: (words with their tags, what is wanted, are the tags to be learnt from)."""
    seed, n, writers, first, skip = job; R.seed(seed); out = []; by = collections.defaultdict(list)
    for i, t, w in wishes():
        if w in writers: by[i].append(t)
    names, near, plain, said = list(by), [t for k, t in enumerate(others()) if not skip or k % 5], talk(), chatter()
    while len(out) < n:
        r = R.random()
        if r > .45:
            i = R.choice(names); t = R.choice(by[i]); core = R.random() < .06 and corrected(t, i) or render(t, i)
            out.append((tidy(noisy(core if R.random() < .25 else dressed(core, plain, not ASK.match(t)), R.choice([0, 0, 1, 1, 2]))), i, 1))
        elif r > .2: out.append((tidy(noisy(none_from([(render(t, i), i, t) for i in R.sample(names, 6) for t in [R.choice(by[i])]]), R.choice([0, 0, 1]))), "none", 1))
        else:
            z = R.random(); t = R.choice(near) if z < .62 else R.choice(said) if z < .92 else R.choice(plain); row = flat(t)
            out.append((tidy(noisy(dressed(row, plain, not ASK.match(t)) if R.random() < .3 else row, R.choice([0, 0, 1]))), "none", 1))
    return out


def pack(rows, vocab):
    n = len(rows); W, G, T, Y, S = np.zeros((n, MOST), np.int32), np.zeros((n, MOST, inkling.PIECES), np.int16), np.zeros((n, MOST), np.int8), np.zeros(n, np.int16), np.zeros(n, np.float32)
    for k, (toks, i, sure) in enumerate(rows):
        Y[k], S[k] = NAMES.index(i), sure
        for j, (t, g) in enumerate(toks[:MOST]): W[k, j] = vocab.get(t, 1); h = inkling.pieces(t, GRAMS); G[k, j, :len(h)] = h; T[k, j] = TAGS.index(g)
    return W, G, T, Y, S


# ---- the net, as inkling.Net has it ------------------------------------------------------
GRAMS, SIZE, WIDE, STEPS = 8192, 64, 128, (1, 2, 4)
def net(words):
    import torch, torch.nn as nn
    class Net(nn.Module):
        def __init__(s):
            super().__init__(); s.word, s.gram = nn.Embedding(words, SIZE, padding_idx=0), nn.Embedding(GRAMS, SIZE, padding_idx=0)
            for e in (s.word, s.gram): nn.init.normal_(e.weight, 0, .1); e.weight.data[0] = 0
            s.into, s.conv = nn.Linear(SIZE, WIDE), nn.ModuleList(nn.Conv1d(WIDE, WIDE * 2, 3, padding=d, dilation=d) for d in STEPS)
            s.look, s.intent, s.means, s.tag, s.drop = nn.Linear(WIDE, 4), nn.Linear(WIDE * 5, len(NAMES)), nn.Embedding(len(NAMES), WIDE), nn.Linear(WIDE, len(TAGS)), nn.Dropout(.2)
        def forward(s, w, g, want=None):
            mask = (w > 0).float()[..., None]; n = (g > 0).float().sum(-1, keepdim=True).clamp(min=1); x = s.into(s.drop(s.word(w) + s.gram(g).sum(2) / n)) * mask
            for c in s.conv: a, b = c(s.drop(x).transpose(1, 2)).transpose(1, 2).chunk(2, -1); x = (x + torch.tanh(a) * torch.sigmoid(b)) * mask
            seen = torch.einsum("btk,btd->bkd", torch.softmax(s.look(x).masked_fill(mask == 0, -1e4), 1), x).flatten(1); y = s.intent(s.drop(torch.cat([seen, x.masked_fill(mask == 0, -1e4).amax(1)], 1)))
            return y, s.tag(s.drop(torch.relu(x * s.means(y[:, 1:].argmax(1) + 1 if want is None else want)[:, None])))
    return Net()


def learn(which, writers=(1, 2, 3, 4, 5, 6), skip=False, to=None):
    """which: "first", or the number of a net. skip: a fifth of the sentences in others.tsv is left out, to measure on."""
    import torch, torch.nn.functional as F
    first = which == "first"; seed = 9 if first else int(which); cores = max(1, (os.cpu_count() or 2) // 2 if os.environ.get("INKLING_HALF") else os.cpu_count() or 2); torch.set_num_threads(cores); each, rounds = (6000, 4) if first else (25000, 3)
    with multiprocessing.get_context("spawn").Pool(cores) as pool: rows = [r for x in pool.map(make, [(seed * 1000 + k, each, writers, first, skip) for k in range(16)]) for r in x]
    if not first: more = told(); R.seed(seed); rows += [r for r in more for _ in range(3 if r[1] != "none" else 1)]; R.shuffle(rows)
    count = collections.Counter(t for toks, _, _ in rows for t, _ in toks); vocab = {t: k + 2 for k, (t, c) in enumerate(count.most_common(6000)) if c >= 8}
    torch.manual_seed(seed); m = net(len(vocab) + 2); W, G, T, Y, S = (torch.from_numpy(x) for x in pack(rows, vocab)); lens = (W > 0).sum(1); opt = torch.optim.AdamW(m.parameters(), lr=2e-3, weight_decay=.01)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=rounds * (len(rows) // 256) + 1, pct_start=.1); began = clocks.time()
    for e in range(rounds):
        order = torch.cat([c[lens[c].argsort()] for c in torch.randperm(len(rows)).split(256 * 40)]); batches = list(order[:len(order) // 256 * 256].split(256)); R.shuffle(batches); total = 0          # rows of about one length together
        for b in batches:
            L = int(lens[b].max()); w, g, t, y = W[b, :L].long(), G[b, :L].long(), T[b, :L].long(), Y[b].long(); w = torch.where((torch.rand(w.shape) < .1) & (w > 1), 1, w)          # a word that it does not know: its pieces have to do
            wish, tags = m(w, g, y); on = (w > 0).float() * S[b][:, None] * (y > 0).float()[:, None]
            loss = F.cross_entropy(wish, y, label_smoothing=.03) + (F.cross_entropy(tags.flatten(0, 1), t.flatten(), reduction="none").view(t.shape) * on).sum() / on.sum().clamp(min=1)
            opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1.); opt.step(); plan.step(); total += loss.item()
        print(f"round {e + 1} of {rounds}: {total / len(batches):.3f}, {clocks.time() - began:.0f} s", flush=True)
    np.savez(WORK / (to or f"net-{which}.npz"), **shipped(m, vocab))


def small(x):
    """Eight bits for each number, and one scale for each row."""
    top = np.abs(x).max(-1, keepdims=True) / 127 + 1e-12; return np.round(x / top).astype(np.int8), top.astype(np.float32)


def shipped(m, vocab):
    out, s = {}, {k: v.numpy() for k, v in m.state_dict().items()}
    for k in range(len(STEPS)): w = s[f"conv.{k}.weight"]; s[f"conv{k}.weight"], s[f"conv{k}.bias"] = w.transpose(0, 2, 1).reshape(len(w), -1), s[f"conv.{k}.bias"]
    for k in ("word", "gram", "means", "into", "look", "intent", "tag", *(f"conv{n}" for n in range(len(STEPS)))):
        out[k], out[k + ".x"] = small(s[k + ".weight"])
        if k + ".bias" in s: out[k + ".b"] = s[k + ".bias"].astype(np.float32)
    return dict(out, steps=np.array(STEPS), vocab=np.frombuffer("\n".join(sorted(vocab, key=vocab.get)).encode(), np.uint8))


def write(nets=(1, 2), to=ROOT / "src/inkling.npz"):
    out = {f"{n}.{k}": v for n, which in enumerate(nets) for k, v in np.load(WORK / f"net-{which}.npz").items()}
    np.savez_compressed(to, **out, names=np.array(" ".join(NAMES)), tags=np.array(" ".join(TAGS)), nets=np.array(len(nets))); print(to, Path(to).stat().st_size)


# ---- asking it, as the program does --------------------------------------------------------
_asked = None
def started(path): global _asked; _asked = inkling.Model(path)
def answer(said): return _asked.guess(said) if said else ("none", 0., {})
def ask(rows, path):
    """(what it names, how sure, where the values are) for each list of words."""
    with multiprocessing.get_context("spawn").Pool(os.cpu_count(), started, (path,)) as pool: return pool.map(answer, [r[:MOST] for r in rows], 200)


def told():
    """The open data with our wishes, where the first net names one that people's label allows."""
    write(("first",), WORK / "first.npz"); R_ = list(opened("train")); out = []
    for (src, label, toks, may, sure), (name, much, _) in zip(R_, ask([[t for t, _ in r[2]] for r in R_], WORK / "first.npz")):
        if not may: out.append((toks, "none", 1))
        elif name in may and much > .5: out.append((toks, name, int(sure)))
    print("open data:", len(out), collections.Counter(i for _, i, _ in out).most_common(12)); return out


def held():
    """held.tsv: [(words with their tags, what is wanted)]."""
    out = []
    for l in (HERE / "held.tsv").read_text("utf-8").splitlines():
        i, s = l.split("\t", 1); out.append((tidy([(t, m[1] or "-") for m in re.finditer(r"\[(\w+):([^\]]+)\]|[^\[\]]+", s) for t in tokens(m[2] or m[0])]), i))
    return out


def bare(words): return re.sub(r"^(?:at|for|by|around|the|on|to|that|a|some) |^, | [.,?]", "", " ".join(words))
def judged(rows, path):
    """(how sure, what it named, was that right with all its values, what was wanted, the sentence, the values) for rows of (words with their tags, what is wanted)."""
    out = []
    for (toks, want), (name, sure, at) in zip(rows, ask([[t for t, _ in toks] for toks, _ in rows], path)):
        need = {g: bare([t for t, h in toks if h == g]) for g in {g for _, g in toks} - {"-"}}; got = {g: bare([t for t, _ in toks[a:b]]) for g, (a, b) in at.items()}
        out.append((sure, name, name == want and need == got, want, " ".join(t for t, _ in toks), got))
    return out


def counted(title, rows, bars=(.5, .7, .8, .9, .95, .98)):
    yes, no = [r for r in rows if r[3] != "none"], [r for r in rows if r[3] == "none"]; print(f"{title}: {len(yes)} wishes, {len(no)} that are none")
    for bar in bars:
        said = [r for r in yes if r[0] >= bar and r[1] != "none"]; right = sum(r[2] for r in said); false = sum(r[0] >= bar and r[1] != "none" for r in no)
        print(f"    sure {bar}: right {right} ({100 * right / max(1, len(yes)):.1f} %), wrong {len(said) - right} ({100 * (len(said) - right) / max(1, len(yes)):.2f} %), and {false} ({100 * false / max(1, len(no)):.2f} %) of the others taken for a wish")


def measure(path=ROOT / "src/inkling.npz"):
    none = lambda texts: [(x, "none") for t in texts if (x := tidy(flat(t)))]
    for title, rows in (("held.tsv", held()), ("plaintalk.txt, the lines it did not read", none(talk(False))), ("MASSIVE and CLINC150, dev, what is none of ours", [(r[2], "none") for r in opened("dev") if not r[3]]), ("Taskmaster-1, other dialogues", none(chatter(False)))): counted(title, judged(rows, path))


if __name__ == "__main__":
    what = sys.argv[2:] or ["measure"]
    dict(fetch=fetch, learn=lambda: learn(what[1]), write=write, measure=measure)[what[0]]()
