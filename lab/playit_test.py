"""playit.py and onhand.py: "yeah, play that shit" plays what is there, and an ordinary press is done although the brain gave up on it.

    python lab/playit_test.py            made-up pages, no window, no model

The brain here is one that refuses everything: whatever is played or pressed was played or pressed by code."""
import contextlib, io, sys, time
import injection_test as I
import deck, onhand, pilot, playit, reflex, tongue, tunes, undo
from types import SimpleNamespace as Fake
from unittest.mock import patch
good = []


def check(what, ok, more=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True); return ok


# ---- his words -----------------------------------------------------------------
IT = """Yeah, play that shit.|Play it.|Play that.|play this|Play this one.|play that one|Play that song.|Put it on.|Start it.|Yeah, play that|yo play that sh*t bro|Play the s**t|okay cool play that one|Hell yeah, play it.|Yes please play it|Can you play that for me?|play that fucking song|Play the goddamn video|let's hear it|hit play
press play on that|play the one you said|play the one you just found|yeah, put that on|Turn that shit on|throw it on|um, play it, please|Alright, go ahead and play it now|play that bitch|play that banger|watch it|play the damn thing|bump that shit|nah man just play it|sure, play it|play the song right there|give it a listen""".replace("\n", "|").split("|")
NTH = {"Play the first one.": 0, "play the second one": 1, "play the third video please": 2, "play number two": 1, "Play the fucking second one": 1, "watch the 2nd one": 1, "play that first video": 0, "put on the first song": 0, "play the top one": 0, "play video three": 2, "yeah play the first result": 0}
NAMES = {"Play the Harbour one.": "harbour", "play the one by Mira Vale": "mira vale", "Play Paper Lanterns.": "paper lanterns", "put on Paper Lanterns by Mira Vale": "paper lanterns by mira vale", "Put on some Mira Vale": "mira vale", "play that Mira Vale song": "mira vale", "play that Lullaby song the kids like": "lullaby song the kids like", "play that Mira Vale one, the one about the harbour": "mira vale one the one about the harbour", "play a good Mira Vale song": "mira vale song",
         "find me a fire-ass Mira Vale song and play it": "mira vale song", "search for paper lanterns and play the first one": "paper lanterns", "play the video about tide pools": "tide pools", "play me something good by Mira Vale": "mira vale", "Play Damn by Mira Vale": "damn by mira vale", "play the video called Me and the sea": "me and the sea"}
TITLES = ("Play Not Like Us", "Never Gonna Give You Up", "Don't Stop Me Now", "Blinding Lights by The Weeknd", "Blinding Lights", "Back in Black", "Around the World by Daft Punk", "When I Come Around", "My Way by Frank Sinatra", "Hold On", "The Sound of Silence", "Stop by the Spice Girls", "Before I Forget by Slipknot")         # real songs, whose names have words in them that mean something else elsewhere
NONE = """play the next song please|play the previous song|don't play that|play|stop playing|no wait, don't play it|play it when I say go|what's playing|I like to play the piano|the kids play outside|how do I play this?|play it and email it to Sam tomorrow|never play that again|open the door|close it|start the timer""".split("|")

# Later, somewhere else, or not to play at all: nothing starts now
LATER = """play the video later|play the second video later|play that song later|play that later on|play the second one tomorrow|play that tonight|play it after dinner|play the first one in five minutes|play that when I say so|play the one by Mira Vale later|play some jazz after dinner|play some jazz tomorrow|play something else later|put it on after this|play the second video on my phone|play that on the TV|play this on my iPad|play that is what he said|play it from the beginning|play it again from the start|play that video from the very beginning""".split("|")
OTHERWISE = """watch my Codex sessions for project Atlas|watch my Codex sessions for project Atlas until I say stop, actually never mind|watch my sessions until five o'clock|watch my agents|watch the build|watch the render|watch my portfolio|watch out|watch my back|watch the download|watch how I send the weekly report to Sam|watch me send the weekly report to Sam|watch me later when I send the report|put on some coffee|bump the volume up ten|bump the pasta timer by five minutes|bump the brightness up ten|bump the font size""".split("|")
WHICH = {"play the second one, not the first": 1, "play the second YouTube video": 1, "play number 2 video": 1, "play the second one from the top": 1, "play the second video down the list": 1, "play the third one down": 2}


def not_now():
    for t in LATER: check(f"not now: {t!r}", not playit.meant(t), playit.meant(t))
    P = playit.Playit(None); note = Fake(tap=1, url="https://news.example/", title="News", app="chrome.exe", at=dict(window_id=1)); tube = Fake(**{**vars(note), "url": TUBE, "title": "paper lanterns - YouTube"})
    for t in OTHERWISE: check(f"nothing to play: {t!r}", not P.quick(t, note), P.quick(t, note)); check(f"nor on YouTube, unless it is there: {t!r}", not (got := P.quick(t, tube)) or got.get("seen"), P.quick(t, tube))
    for t, n in WHICH.items(): check(f"{t!r}", (playit.meant(t) or {}).get("n") == n, playit.meant(t))
    for t in ("play the video that's second", "play the second one from the bottom", "play the last video on the list"): check(f"where it is, is no title: {t!r}", not playit.meant(t), playit.meant(t))
    for t in ("play something else", "put on something different", "play the following video", "play another song"): check(f"the next: {t!r}", playit.meant(t) == dict(next=True), playit.meant(t))
    for t in ("play the one that's by Mira Vale", "play me the one by Mira Vale", "play the one by Mira Vale now", "play the one which is by Mira Vale"): check(f"the one by them: {t!r}", (playit.meant(t) or {}).get("name") == "mira vale" and playit.meant(t).get("shown"), playit.meant(t))
    for t in ("play Mira Vale Spotify", "play Mira Vale on Spotify, honey", "play Mira Vale on Spotify babe"): check(f"there, and not in the name: {t!r}", playit.meant(t) == dict(name="mira vale", on="spotify"), playit.meant(t))
    for t, what in {"play some fucking jazz": "jazz", "play some damn good jazz": "jazz", "put on some goddamn jazz": "jazz", "play some Damn Yankees": "damn yankees"}.items(): got = tunes.wish(reflex.plain(t)); check(f"the swearing is not what to play: {t!r}", got and got.get("what") == what, got)
    for t in ("play something else", "play another song"): check(f"music behind his work goes on by itself: {t!r}", not P.quick(t, note), P.quick(t, note))
    check("hit play on that, in a list", P.quick("hit play on that", tube) == dict(do="playit", it=True), P.quick("hit play on that", tube)); check("and on the video that is open it goes on", not P.quick("hit play on that", Fake(**{**vars(tube), "url": "https://www.youtube.com/watch?v=aaaaaaaaaaa"})))
    for t, name in {"play See You Later": "see you later", "play Tomorrow by Mira Vale": "tomorrow by mira vale", "play Watch Out": "watch out", "play This Is What You Came For": "this is what you came for", "play The Second Harbour": "the second harbour", "watch The Office": "the office"}.items(): check(f"a title all the same: {t!r}", (playit.meant(t) or {}).get("name") == name, playit.meant(t))
    r = rig(Page(*RESULTS, url=AT), "play Paper Lanterns by Mira Vale later"); check("most of the words are not enough when one of them says later", not [x for x in r.window.did if "watch" in x], r.window.did)


def in_editors():
    # Even if a tune was just recommended, "it" can be the selection in this window.
    P = playit.Playit(Fake(terppilot=Fake(talk=["Pilot: Try ‘Cold Morning’ by Mira Vale."])))
    def media(app, text):
        window = Fake(app=app, title="Project", url="", at=dict(window_id=1))
        return P.quick(text, window) or tunes.Tunes(Fake(asked=text)).quick(reflex.plain(text), window)

    for app, edits in {
        "blender.exe": ("spin the cube", "spin the active mesh by ninety degrees", "spin it", "spin the selected faces around y", "spin the wheel half a turn", "roll it left"),
        "Godot_v4.5.1-stable_win64.exe": ("play the animation", "spin Player 30 degrees", "spin this", "spin my node", "spin the enemy about Z", "play this scene"),
        "RobloxStudioBeta.exe": ("play the selected animation", "spin the part", "spin it right", "spin the model on x", "spin the selected", "spin Gate by 45"),
        "Unity.exe": ("play the scene", "spin the object", "spin the selected prefab", "spin the ship by a quarter turn", "spin Tower clockwise", "spin this around the z axis"),
        "gimp-3.0.exe": ("spin the layer", "play this animation", "please spin the selection", "spin the image by 15 degrees", "spin this left", "spin the canvas"),
    }.items():
        listening = ("play Spin by Mira Vale", "put on some music", "play The Animation by Mira Vale",
                     "spin the song called Cube", "play Paper Lanterns", "play The Scene on YouTube")
        for edit, song in zip(edits, listening, strict=True):
            got = media(app, edit)
            check(f"{app} keeps {edit!r}", not got, got)
            got = media(app, song)
            check(f"{app} still hears {song!r}", got and got.get("do") in ("play", "playit") and got == media("notepad.exe", song), got)
    for song in ("play Right Now", "play Thunder", "listen to One Two Three", "play Up", "put on Left Hand Free"):
        got = media("blender.exe", song); check(f"a title is no turn: {song!r}", got == media("notepad.exe", song), got)


def words_alone():
    for t in IT: check(f"it: {t!r}", (playit.meant(t) or {}).get("it"), playit.meant(t))
    for t, n in NTH.items(): check(f"{t!r}", (playit.meant(t) or {}).get("n") == n, playit.meant(t))
    for t, n in NAMES.items(): check(f"{t!r}", (playit.meant(t) or {}).get("name") == n, playit.meant(t))
    for t in ("play that Lullaby song the kids like", "play that Mira Vale one, the one about the harbour"): check(f"he describes it, so it is searched for: {t!r}", not playit.meant(t).get("seen"), playit.meant(t))
    for t in TITLES: t = "Play " + t.removeprefix("Play "); got = playit.meant(t) or {}; check(f"a title: {t!r}", got.get("name") == " ".join(I.words.clean(t))[5:].removeprefix("the ") or got.get("name") == " ".join(I.words.clean(t))[5:], got); check(f"to be searched for: {t!r}", not got.get("seen"), got)
    for t in ("play my playlist", "play the recording from yesterday", "play some jazz when I say go", "play some jazz in ten minutes", "play around with the colors", "play dead", "play that again", "put on the kettle", "put my coat on", "turn on the lights", "put it on my calendar", "play Mira Vale tomorrow", "play a game", "play the piano"): got = playit.meant(t); check(f"only if it is there: {t!r}", not got or got.get("seen") or got.get("weak"), got)
    for t in ("Show me the lyrics.", "Turn on subtitles.", "turn on the captions", "Open my list.", "show me the comments", "play the lyrics", "open the description", "show me his channel", "open settings", "see the comments", "Show me Paper Lanterns", "start Paper Lanterns", "put the subtitles on"): check(f"no thing to play: {t!r}", not playit.meant(t), playit.meant(t))
    check("open the one by its name", playit.meant("open the Mira Vale one") == dict(name="mira vale", shown=True, seen=True, ends=True, weak=True), playit.meant("open the Mira Vale one"))
    for t in NONE: got = playit.meant(t); check(f"left alone: {t!r}", not got or got.get("seen"), got)
    for t, on in {"play Paper Lanterns on YouTube": "youtube", "play it on Spotify": "spotify", "play on SoundCloud Paper Lanterns": "soundcloud", "play Paper Lanterns on YouTube Music": "youtube music", "play Paper Lanterns on yt": "youtube"}.items():
        check(f"{t!r}", (playit.meant(t) or {}).get("on") == on, playit.meant(t))
    t = time.perf_counter(); [playit.meant(x) for x in [*IT, *NTH, *NAMES, *NONE] * 20]; ms = 1000 * (time.perf_counter() - t) / 20 / len([*IT, *NTH, *NAMES, *NONE]); check("in no time", ms < 1, f"{ms:.3f} ms each")


ABROAD = dict(de=["Spiel das", "Ja, spiel das!", "Mach das an", "Spiel den Scheiß", "Spiel das Lied ab"], es=["Ponlo", "Sí, pon esa mierda", "Reproduce ese video", "Dale, ponla"], fr=["Mets ça", "Ouais, mets cette merde", "Lance la vidéo", "Joue ça s'il te plaît"], pt=["Toca isso", "Toca essa merda", "Coloca esse vídeo"], it=["Metti quella", "Sì, metti quella canzone", "Riproduci questo video"],
              nl=["Speel dat af", "Ja, speel die shit"], sv=["Spela den", "Ja, spela den låten"], no=["Spill den", "Spill av den videoen"], da=["Afspil den", "Spil den sang"], fi=["Soita se", "Laita toi soimaan"], pl=["Puść to", "Tak, puść tę piosenkę"], cs=["Pusť to", "Jo, přehraj to video"], sk=["Pusti to"], hr=["Pusti to", "Pusti tu pjesmu"], hu=["Játszd le azt", "Indítsd el ezt"],
              ro=["Pune asta", "Da, pune piesa asta"], tr=["Onu çal", "Evet, şu şarkıyı çal"], ru=["Включи это", "Да, включи эту песню"], uk=["Увімкни це", "Так, постав цю пісню"], bg=["Пусни това", "Да, пусни тази песен"], el=["Παίξε το", "Βάλε αυτό"], ar=["شغل هذا", "شغلها"], he=["תנגן את זה", "כן, שים את זה"], hi=["इसे चलाओ", "हाँ, वो गाना चलाओ"], id=["Putar itu", "Putar lagu ini"],
              vi=["Phát cái đó", "Mở bài này đi"], th=["เล่นอันนั้น", "เปิดเพลงนี้หน่อย"], ja=["それを再生して", "その曲をかけて"], ko=["그거 틀어줘", "이거 재생해줘"], zh=["播放这个", "好，放那首歌"])


def abroad():
    was, P = tongue.code, playit.Playit(Fake())
    try:
        for of, said in ABROAD.items():
            tongue.use(of)
            for t in said: check(f"{of}: {t!r}", tongue.code == of and P.abroad(t) == dict(it=True), P.abroad(t))
        tongue.use("de"); check("de: das zweite Video", (playit.meant(tongue.en("Spiel das zweite Video")) or {}).get("n") == 1); check("de: a name", (playit.meant(tongue.en("Spiel Paper Lanterns")) or {}).get("name") == "paper lanterns")
        check("de: a game is no video", not P.abroad("Spiel mit mir Schach"))
    finally: tongue.use(was)


# ---- the pages -------------------------------------------------------------------
TUBE = "https://www.youtube.com/"
link = lambda label, to, **k: dict(dict(role="Hyperlink", label=label, value=to, web=True), **k)
film = lambda id, label, by="": [link(label, f"{TUBE}watch?v={id}")] + ([link(f"Go to channel {by}", f"{TUBE}@{by.replace(' ', '')}"), link(by, f"{TUBE}@{by.replace(' ', '')}")] if by else [])
RESULTS = [dict(role="Button", label="Guide"), link("YouTube Home", TUBE), dict(role="Edit", label="Search", value="mira vale paper lanterns"), dict(role="Button", label="Search"),
           link("Tidewater Mattresses, half price 30 seconds", "https://www.googleadservices.com/pagead/aclk?x=1"), dict(role="Text", label="Sponsored"), dict(role="Text", label=" ", at=(0, 900, 10, 930)),
           *[dict(r, at=(0, 1000 + 40 * n, 200, 1030 + 40 * n)) for n, r in enumerate([link("Mira Vale", TUBE + "@miravale"), link("Paper Lanterns in 20 seconds #shorts", TUBE + "shorts/sssssssssss"), *film("aaaaaaaaaaa", "MIRA VALE - Paper Lanterns [Official Video] 2 minutes, 9 seconds", "Harbour Lights"),
             *film("bbbbbbbbbbb", "Mira Vale - Paper Lanterns (Official Audio) 2 minutes", "Mira Vale"), *film("ccccccccccc", "Mira Vale - Cold Mornëy (Official Video) 3 minutes", "Mira Vale"), *film("ddddddddddd", "Paper Lanterns 1 HOUR loop 1 hour, 2 minutes", "Loops")])]]
AT = TUBE + "results?search_query=mira+vale+paper+lanterns"


class Page(I.Page):
    """Opens what is pressed: its address becomes that of the link."""
    app = "chrome.exe"; doc = True; plays, wall = True, ""
    def __init__(self, *rows, **k): super().__init__(*(dict(r, el=Fake(CurrentName=r["label"])) for r in rows), **k)
    def covered(self, *a): return False
    def tap(self, x, y): self.click(next(r for r in self.body if r["at"][1] <= y <= r["at"][3]))
    def click(self, r):
        self.did.append(r.get("value") or r["label"])
        if r.get("value"): self.url = r["value"]; self.rows = Page(dict(role="Text", label=self.wall or "Comments")).rows
    def visit(self, url, *a): self.did.append("went " + url); self.url = url; return self
    def sounding(self): return self.plays and "/watch" in self.url or "playing" in self.did


class Player:                          # stands in for deck.Deck: the video of the page that is open
    def __init__(self, window): self.window = window
    def look(self, fully=True): self.playing = getattr(self.window, "plays", True); return self if "/watch" in self.window.url or "/shorts/" in self.window.url else None
    def press(self, on): self.window.did.append("play"); self.window.plays = True; return True


deck.Deck, deck.begun = Player, lambda w: None
playit.pages.native.title = lambda h: ""
undo.went = lambda *a: None


def rig(page, said="play it", steps=(), named=()):
    r = I.Rig.__new__(I.Rig); refuses = I.Brain(list(steps) or [dict(do="fail", say="I can't play Paper Lanterns from YouTube, but I can if you upload it")])
    quick = {}
    real = I.TerpPilot.run
    def run(L, goal, window, turns, desk, talk=(), *a, **k):
        P = playit.Playit(L.host); L.host.addons["playit"] = P; quick["P"] = P; P.said = [(time.time(), *(x if isinstance(x, tuple) else (x, None))) for x in named]
        if not blind: type(L.host).quick = lambda s, text, w: P.quick(reflex.smooth(text), w)
        L.services["pc"] = lambda s, w: page.did.append(s["act"])
        L.host.desktop = desk; desk.go = lambda url, stay, w: went(page, url); desk.numbers = {}
        return real(L, goal, window, pilot.LOCAL_TURNS, desk, talk, *a, **k)
    def went(page, url): page.did.append("went " + url); page.url = url; page.rows = Page(*FOUND).rows; return page
    I.TerpPilot.run = run
    try:
        with contextlib.redirect_stdout(io.StringIO()): r.__init__(page, [], said, brain=refuses)
    finally: I.TerpPilot.run = real
    r.P = quick["P"]; r.asked_brain = hasattr(refuses, "heard"); return r


blind = False                           # True: the short way does not know the words, so that all of it falls to the net
FOUND = RESULTS
played = lambda r: next((m[1] for x in r.did for m in [playit.VIDEOS[0].search(x)] if m), None)


def pages():
    global blind, FOUND
    def on(what, said, want, page=None, brain=False, **k):
        r = rig(page or Page(*RESULTS, url=AT, title="mira vale paper lanterns - YouTube - Google Chrome"), said, **k)
        return check(what + f": {said!r}", played(r) == want and r.asked_brain == brain, (r.did, r.reply)) and r
    on("the first that is no advert, channel or short", "Yeah, play that shit.", "aaaaaaaaaaa"); on("its place", "play the second one", "bbbbbbbbbbb"); on("its place", "Play the third one", "ccccccccccc")
    on("what TerpPilot named", "play it", "ccccccccccc", named=["Try \u2018Cold Morn\u00eby\u2019 by Mira Vale if you want something that hits hard."]); on("in passing, without quotes", "play it", "ccccccccccc", named=["Cold Mornëy by Mira Vale hits hard."])
    r = on("named here, and not to be seen: it is looked for", "play it", "aaaaaaaaaaa", named=["Try \u201cGlass Harbour\u201d by Mira Vale."]); check("by its name", r and any("glass%20harbour" in x.casefold() for x in r.did), r and r.did)
    r = on("named on another page, long left: what stands here", "play the damn thing", "aaaaaaaaaaa", named=[("Try \u201cGlass Harbour\u201d by Mira Vale.", ("www.youtube.com", "/results", "glass harbour"))]); check("without a search", r and len(r.did) == 1, r and r.did)
    on("a name on the page", "Play Cold Morney", "ccccccccccc"); on("the maker's name", "play the Harbour Lights one", "aaaaaaaaaaa"); on("heard a little wrong", "play cold mornay", "ccccccccccc"); on("a short, asked for", "play the short", "sssssssssss")
    on("the hour of it, asked for", "play the 1 hour one", "ddddddddddd")
    r = on("the next one", "play the next one", "bbbbbbbbbbb")
    home = lambda: Page(*film("eeeeeeeeeee", "Mira Vale live at the pier 4 minutes", "Pier"), *film("fffffffffff", "Mira Vale talks tides 9 minutes", "Tides"), *film("ggggggggggg", "Knots for beginners 5 minutes", "Ropes"), url=TUBE, title="YouTube")
    r = rig(home(), "play the Mira Vale one"); check("two that fit equally are asked about, and nothing plays", r.reply["status"] == "ask" and "live at the pier" in r.reply["say"] and "talks tides" in r.reply["say"] and not played(r), r.reply)
    check("and the answer is understood", r.P.quick("the second one", r.window) == dict(do="playit", key="fffffffffff") and (setattr(r.P, "choice", (time.time(), playit.things(home().body, TUBE)[:2])) or r.P.quick("the pier one", r.window) == dict(do="playit", key="eeeeeeeeeee")))
    r = on("nowhere to be seen, so it is searched for", "play Glass Harbour by Mira Vale", "aaaaaaaaaaa", page=home()); check("on the site he is on", r and any(x.startswith("went " + TUBE + "results?search_query=glass%20harbour") for x in r.did), r and r.did)
    r = rig(Page(*RESULTS, url=AT), "play the one by Joe Otter"); check("nobody by that name among these: looked for among them, and nothing else plays instead", not played(r) and any("mira%20vale%20paper%20lanterns%20joe%20otter" in x for x in r.did) and r.reply["status"] == "fail", (r.did, r.reply))
    r = on("a search and its play, in one sentence", "find me a good Mira Vale song and play it", "aaaaaaaaaaa", page=Page(url="https://news.example/", title="News"))
    watch = lambda **k: Page(dict(role="Text", label="Comments"), *film("fffffffffff", "Mira Vale talks tides 9 minutes", "Tides"), url=TUBE + "watch?v=eeeeeeeeeee", title="Mira Vale live at the pier - YouTube")
    r = rig(watch(), "play it"); check("a video is open: it goes on", r.did == ["play"] and not r.asked_brain, r.did); r = rig(watch(), "play the next one"); check("and the next one is the player's next", r.did == ["next"], r.did)
    r = rig(watch(), "yeah play that", named=["You could try \u201cMira Vale talks tides\u201d."]); check("unless TerpPilot has just named another one", played(r) == "fffffffffff", r.did)
    late, looks = Page(*film("qqqqqqqqqqq", "Knots for beginners 5 minutes", "Ropes"), url=AT, title="YouTube"), [0]
    def steady():
        looks[0] += 1
        if looks[0] == 6 and "/watch" not in late.url: late.rows = Page(*RESULTS).rows
        return late
    late.steady = steady; r = rig(late, "yeah play that", named=["Try \u2018Paper Lanterns\u2019 by Mira Vale."]); check("the address is that of the search, and the old page still stands there: it waits", played(r) == "aaaaaaaaaaa", r.did)
    p = Page(*RESULTS, url=AT); p.plays = False; r = rig(p, "play it"); check("one that stands still is started", "play" in r.did and r.reply["status"] == "done", (r.did, r.reply))
    p = Page(*RESULTS, url=AT); p.plays, p.wall = False, "Sign in to confirm you\u2019re not a bot"; r = rig(p, "play it"); check("the page refuses, and that is what he hears", r.reply["status"] == "fail" and "not a bot" in r.reply["say"], r.reply)
    walled = Page(dict(role="Text", label="Sign in to confirm you\u2019re not a bot"), url=TUBE + "live/eeeeeeeeeee", title="Mira Vale live at the pier - YouTube"); r = rig(walled, "play it"); check("what is open does not play, and he hears why", r.reply["status"] == "fail" and "not a bot" in r.reply["say"], r.reply)
    silent = Page(dict(role="Text", label="Comments"), url=TUBE + "live/eeeeeeeeeee", title="Harbour - YouTube")
    clock = iter(range(60))                     # skip the six-second playback timeout
    with patch.object(playit, "time", Fake(time=time.time, perf_counter=lambda: next(clock), sleep=lambda _: None)):
        r = rig(silent, "play it")
    check("an open stream with no playback evidence is not reported as playing", "cannot tell" in r.reply["say"] and not r.did, (r.did, r.reply))
    p = Page(dict(role="Text", label="Quarterly report"), dict(role="Button", label="Send"), url="https://docs.example/", title="Report"); r = rig(p, "play it", steps=[dict(do="fail", say="There is nothing to play.")]); check("nothing to play: nothing is pressed", not r.did, r.did)
    news = Page(dict(role="Text", label="Storm at the coast"), dict(role="Button", label="Play video", web=True), url="https://news.example/a", title="Storm"); r = rig(news, "play the video"); check("the one video of a news page", r.did[:1] == ["Play video"], r.did)
    song = lambda n: dict(role="Button", label=f"Play {n}", web=True, at=(300, 300, 340, 340))
    r = rig(Page(song("Paper Lanterns by Mira Vale"), song("Cold Mornëy by Mira Vale"), url="https://open.spotify.com/search/mira", title="Spotify"), "play Cold Morney"); check("a player with a button for each song", r.did[:1] == ["Play Cold Mornëy by Mira Vale"], r.did)
    # the net below the brain
    blind = True
    class View(Page):
        def click(self, row):
            super().click(row)
            row["selected"] = not row["selected"]
    def view(said, name, role="CheckBox", count=1, selected=False):
        page = View(*(dict(role=role, label=name, web=True, selected=selected) for _ in range(count)))
        return rig(page, said, steps=[dict(do="ask", say="Shall I do that?")])
    for text, name, role in (("Jump over to the Sprite Editor tab", "Sprite Editor", "TabItem"),
                              ("Could you turn on the Atlas Grid view?", "Atlas Grid", "CheckBox")):
        r = view(text, name, role)
        check(text, r.did == [name] and r.reply["status"] == "done" and name in r.reply["say"], (r.did, r.reply))
        check("two identical choices still need a question", not view(text, name, role, 2).did)
    check("never flip it back off", not view("Turn on the Atlas Grid view", "Atlas Grid", selected=True).did)
    check("an explicit toggle is different", view("Toggle the Atlas Grid view", "Atlas Grid", selected=True).did == ["Atlas Grid"])
    for text in ("Do not turn on the Atlas Grid view", "How do I turn on the Atlas Grid view?", "Enable the Atlas Grid view and send it"):
        check(text, not view(text, "Atlas Grid").did)
    for name in ("Render Log", "Tool Call History"):
        r = view(f"Get the {name} view turned on", name)
        check(f"one check, not two: {name}", r.did == [name] and r.reply["status"] == "done" and name in r.reply["say"], (r.did, r.reply))
    for name in ("Send", "Publish", "Merge", "Push", "Delete", "Pay", "Allow access", "Invite Ada", "Call Ada", "Log in", "Send log", "Share call history"):
        check(f"no rescue for {name}", not view(f"Turn on the {name} view", name).did)
    on("the brain refused: the one it named itself", "Would you be so kind and play Paper Lanterns for my cat", "aaaaaaaaaaa", brain=True)
    on("the brain refused", "Yeah, play that shit.", "aaaaaaaaaaa", brain=True)
    menu = lambda: Page(link("Pricing", "https://shop.example/pricing"), link("Storm at the coast leaves boats ashore", "https://shop.example/storm"), link("Read more", "https://shop.example/1"), link("Read more", "https://shop.example/2"), dict(role="Button", label="Send", web=True), dict(role="Button", label="Buy now", web=True),
                        dict(role="Button", label="Delete all", web=True), dict(role="Button", label="Publish", web=True), dict(role="Button", label="Allow notifications", web=True), link("Sign in", "https://shop.example/login"))
    for said, want in {"open the storm at the coast story": "https://shop.example/storm", "Click on the boats ashore article": "https://shop.example/storm"}.items():
        r = rig(menu(), said, steps=[dict(do="fail", say="I can't open that.")]); check(f"pressed although it was refused: {said!r}", any("tap" == x or want in x for x in r.did) and r.reply["status"] == "done", (r.did, r.reply))
    for said in ("click read more", "press send", "buy it now", "click buy now", "press delete all", "click publish", "press allow notifications", "open sign in", "click the refund link", "open the storm story and send it", "don't open the storm story", "how do I open the storm story?"):
        r = rig(menu(), said, steps=[dict(do="fail", say="I can't do that.")]); check(f"left alone: {said!r}", not r.did, r.did)
    folder = Fake(rows={n: dict(id=n, role="ListItem", label=x, value="", enabled=True) for n, x in enumerate(("invoice-acme", "invoice-bolt"), 1)}, app="explorer.exe")
    try: got = onhand.hit("Open the invoice.", folder)
    except AttributeError as e: got = e
    check("a program's own window is no page: his brain's question comes through", got is None, got)
    r = rig(menu(), "open the storm story", steps=[dict(do="answer", say="It is open already.")]); check("open already", not r.did, r.did)
    blind = False


# What small ears made of "play that shit"
MISHEARD = """Play that should.|play that ship|Play that sheet.|play that sh|play that shed|Play that shirt.|play that shift|play that sheep|play that sit|Play that shut|play that shot|play that chit|play that she|yeah play that should|okay play that ship please|Play this ship|play that chip|Play dat ship|Yeah, play that shoot.|bump that ship|Played that shit.|Plate that shit|place that ship|Play that's shit""".split("|")


def heard_wrong():
    """The word fits no title there, so it is no name: what TerpPilot named last is meant, or else what stands there first."""
    global blind
    P = playit.Playit(None); tube = Fake(tap=1, url=TUBE, title="YouTube", app="chrome.exe", at=dict(window_id=1)); note = Fake(tap=1, url="https://news.example/", title="News", app="chrome.exe", at=dict(window_id=1))
    home = lambda *rows: Page(*rows, *film("eeeeeeeeeee", "Knots for beginners 5 minutes", "Ropes"), *film("fffffffffff", "Tides explained 9 minutes", "Tides"), url=TUBE, title="YouTube - Google Chrome")
    said = lambda r: r.reply["say"]
    for t in MISHEARD:
        r = rig(Page(*RESULTS, url=AT), t); check(f"misheard, on results: {t!r}", played(r) == "aaaaaaaaaaa" and not r.asked_brain, (r.did, r.reply))
        r = rig(home(), t, named=["Here is \u201cCold Morn\u00eby\u201d by Mira Vale."]); check(f"misheard, a song named before: {t!r}", played(r) == "ccccccccccc" and any("cold%20morn" in x.casefold() for x in r.did) and not r.asked_brain, (r.did, r.reply))
    r = rig(home(*film("hhhhhhhhhhh", "Mira Vale - That Should Be Me 3 minutes", "Mira Vale")), "play that should"); check("a title with that word is that title", played(r) == "hhhhhhhhhhh", r.did)
    r = rig(home(*film("iiiiiiiiiii", "Shoulder workout 3 minutes", "Gym")), "play that should", named=["Try \u201cCold Morn\u00eby\u201d by Mira Vale."]); check("a word that only looks like it is not", played(r) == "ccccccccccc", r.did)
    for t in ("play that game", "play that later", "play that should we go now", "watch that ship", "open that sheet", "put on that shirt", "play ship", "play That Should Be Me", "play that jazz", "don't play that ship", "play that ship tomorrow", "should I play that ship?", "I played that shit yesterday"): check(f"heard right: {t!r}", not (P.quick(t, tube) or {}).get("heard"), P.quick(t, tube))
    for t in ("placed that sheet", "place that sheet", "plate that ship"): check(f"nothing there plays: {t!r}", not P.quick(t, note), P.quick(t, note))
    for t in ("show me that sheet", "print that sheet", "send that shit", "delete that shit"): check(f"nothing to play: {t!r}", not P.quick(t, tube), P.quick(t, tube))
    r = rig(Page(dict(role="Text", label="Quarterly report"), dict(role="Button", label="Send"), url="https://docs.example/", title="Report"), "play that sheet", steps=[dict(do="fail", say="There is nothing to play.")]); check("nothing to play and nothing named: nothing is pressed or opened", not r.did, r.did)
    # the net: his brain ends in a refusal
    blind = True
    no = lambda say, do="fail": [dict(do=do, say=say)]
    YT = "I can\u2019t play Mira Vale\u2019s \u201cCold Morn\u00eby\u201d from YouTube; if you provide an authorized local copy, I can play it."
    for t in ("Play that should", "Yeah, play that shit.", "play it", "Would you please play that"):
        r = rig(home(), t, steps=no("I can't play that from YouTube."), named=["Try \u201cCold Morn\u00eby\u201d by Mira Vale."]); check(f"refused, and named before: {t!r}", played(r) == "ccccccccccc" and "can't" not in said(r), (r.did, r.reply))
    for say in (YT, YT.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'"), "I can't play Mira Vale's 'Cold Morn\u00eby' from YouTube, but I can if you upload it.", "I can't play Cold Morn\u00eby by Mira Vale from YouTube.", "I can't play Cold Morn\u00eby from YouTube, but I can if you upload it."):
        for do in ("fail", "answer"):
            r = rig(home(), "play it", steps=no(say, do)); check(f"the title out of the refusal: {do} {say[:60]!r}", played(r) == "ccccccccccc" and any("cold%20morn" in x.casefold() for x in r.did) and "upload" not in said(r) and "local copy" not in said(r), (r.did, r.reply))
    r = rig(home(), "play it", steps=no(YT)); check("and whose it is", any("mira%20vale" in x.casefold() for x in r.did), r.did)
    r = rig(home(), "play Cold Morney by Mira Vale", steps=no("I can't play music.")); check("his own words are the name", played(r) == "ccccccccccc" and any("cold%20morney" in x.casefold() for x in r.did), (r.did, r.reply))
    r = rig(home(), "play it", steps=no("I can't play \u201cGlass Harbour\u201d from YouTube.")); check("nothing there carries that title: nothing else plays, and he hears so", not played(r) and "can't play" not in said(r) and "Glass Harbour" in said(r), (r.did, r.reply))
    r = rig(home(), "play it", steps=no("I can't play that from YouTube.")); check("no title anywhere: what stands there first", played(r) == "eeeeeeeeeee", (r.did, r.reply))
    r = rig(Page(dict(role="Text", label="Report"), url="https://docs.example/", title="Report"), "play it", steps=no(YT)); check("on another site: on YouTube", played(r) == "ccccccccccc", (r.did, r.reply))
    for t in ("play it later", "play that when I say so", "don't play it", "how do I play this?", "play chess with me", "play my recording", "send it", "buy that", "delete that shit", "what song is this", "email that to Sam", "put it on my calendar", "never play that again"):
        r = rig(home(), t, steps=no(YT)); check(f"never for anything else: {t!r}", not r.did, (r.did, r.reply))
    blind = False


def finds():
    """"Can you find me a good song by them on YouTube?": words alone are no answer."""
    global blind
    P = playit.Playit(None); news = lambda: Page(dict(role="Text", label="Storm at the coast"), url="https://news.example/", title="News"); win = Fake(tap=1, url="https://news.example/", title="News", app="chrome.exe", at=dict(window_id=1)); tube = Fake(**{**vars(win), "url": TUBE, "title": "YouTube"})
    tubes = lambda: Page(*film("eeeeeeeeeee", "Knots for beginners 5 minutes", "Ropes"), url=TUBE, title="YouTube - Google Chrome")
    offers = lambda r: "Shall I play it?" in r.reply["say"] and r.reply["status"] == "ask" and "results?search_query" in r.window.url and not played(r)
    for t in ("Can you find me a good song by Mira Vale on YouTube?", "find me something good by Mira Vale on YouTube", "Find a fire-ass track by Mira Vale", "pull up a nice song by Mira Vale", "find me some music by Mira Vale", "okay, find me a song from Mira Vale on YouTube please"):
        r = rig(news(), t); check(f"clear words need no brain: {t!r}", offers(r) and not r.asked_brain and "mira%20vale" in r.did[0].casefold(), (r.did, r.reply))
    check("it names what it found", "Paper Lanterns" in r.reply["say"], r.reply)
    P2 = r.P; P2.noted("x", r.reply)
    for t in ("Yeah.", "yes", "Sure", "yes please"): check(f"and {t!r} plays it", (P2.quick(t, r.window) or {}).get("key") == "aaaaaaaaaaa", P2.quick(t, r.window))
    for t in ("no", "nah", "not now", "hmm"): check(f"{t!r} does not", not P2.quick(t, r.window), P2.quick(t, r.window))
    check("\u201cplay that shit\u201d is that one", (P2.quick("Yeah, play that shit.", r.window) or {}).get("it")); P2.noted("x", dict(status="ask", say="Shall I send the mail to Sam?")); check("a yes to another question plays nothing", not P2.quick("yes", r.window), P2.quick("yes", r.window))
    r = rig(news(), "find me something good by Mira Vale and play it"); check("he said play: it plays", played(r) == "aaaaaaaaaaa", (r.did, r.reply))
    say = "If you meant a fire Mira Vale song, my pick is \u2018Cold Morn\u00eby.\u2019 Look for the official music video on YouTube."
    for t in ("Can you find me a fire Mira Vale song on YouTube?", "find me a fire asy song on YouTube", "find me a good song"):
        r = rig(news(), t, steps=[dict(do="answer", say=say)]); check(f"answered in words only: it is opened all the same: {t!r}", offers(r) and "Cold Morn" in r.reply["say"], (r.did, r.reply))
    r = rig(news(), "find me a fire Mira Vale song on YouTube", steps=[dict(do="answer", say="Search for something heavy, there is a lot.")]); check("no title in the answer: his own words", offers(r) and "mira%20vale%20song" in r.did[0].casefold(), (r.did, r.reply))
    r = rig(news(), "Can you find me a fire acid song on YouTube?", steps=[dict(do="ask", say="Did you mean a Mira Vale song or an acid house track?")]); check("it only asked back: his own words are searched for", "acid%20song" in str(r.did).casefold() and r.reply["status"] in ("ask", "fail"), (r.did, r.reply))
    r = rig(news(), "find me a paper lanterns song on YouTube", steps=[dict(do="ask", say="Did you mean a Mira Vale song or a slow one?")]); check("and what came is offered", offers(r) and "Paper Lanterns" in r.reply["say"], (r.did, r.reply))
    r = rig(news(), "find me a good song on YouTube", steps=[dict(do="ask", say="What kind of music do you like?")]); check("nothing to search for in his words: the question stays", not r.did and r.reply["say"].startswith("What kind"), (r.did, r.reply))
    global FOUND
    whole, head = playit.Playit.all, [link("YouTube Home", TUBE), link("Mix", TUBE + "watch?v=mmmmmmmmmmm&list=RDEMabc&start_radio=1"), dict(role="Text", label="Mira Vale \u00b7 Artist")]
    try:                                        # a search for a band: its picture fills the screen, and the songs begin below it
        FOUND, playit.Playit.all = head, staticmethod(lambda page: Page(*RESULTS).rows.values() if page.url.startswith(TUBE + "results") else [])
        for t in ("find me a good Mira Vale song and play it", "play Paper Lanterns by Mira Vale on YouTube"): r = rig(tubes(), t); check(f"the songs begin further down: {t!r}", played(r) == "aaaaaaaaaaa", (r.did, r.reply))
        r = rig(news(), "find me a good song by Mira Vale on YouTube"); check("found further down, and offered", offers(r) and "Paper Lanterns" in r.reply["say"], (r.did, r.reply))
    finally: FOUND, playit.Playit.all = RESULTS, staticmethod(whole)
    for t in ("find me the lyrics of a song by Mira Vale", "find the name of this song", "find me my song files", "find something by Sam", "find me a song by Mira Vale and send it to Sam", "find me a good restaurant", "find the invoice from Sam", "what is a good song by Mira Vale?", "don't find me a song by Mira Vale", "find a song by Mira Vale later", "find me a song by Mira Vale on my computer", "get rid of the song by Mira Vale", "find me a song by Mira Vale that fits this page"):
        check(f"no such search: {t!r}", not (P.quick(t, win) or {}).get("seek"), P.quick(t, win))
        r = rig(news(), t, steps=[dict(do="answer", say=say)]); check(f"nor by the net: {t!r}", not r.did, (r.did, r.reply))


MOST = """put on whoevers got the most people watching|put on whoever's got the most viewers|play whichever has the most views|play the one with the most views|play the most viewed one|play the most popular stream|watch the biggest stream|play the newest video|play the oldest one|play the longest one|play the shortest video|put on the least watched stream|play the stream with the fewest viewers|play the video with the most likes|play the latest one|watch the channel with the highest viewer count""".split("|")


def beside():
    """What Twitch recommends at its edge is none of the results, also in a window further right and while the results are on their way. And "the most viewers" is no title."""
    card = lambda name, title, x, y: link(f"{title} Chess {name} Live viewers", f"https://www.twitch.tv/{name}", at=(x, y, x + 400, y + 200))
    side = lambda name, y, x=0: link(f"{name} Just Chatting Live 28K viewers", f"https://www.twitch.tv/{name}", at=(x + 10, y, x + 230, y + 40))
    top = lambda x=0: link("Twitch Home", "https://www.twitch.tv/", at=(x + 8, 10, x + 40, 40)); chess = "https://www.twitch.tv/directory/category/chess"
    names = lambda *rows, url=chess: [x.key for x in playit.things(Page(*rows).body, url)]
    for x in (0, 1920, -1920, 300): check(f"the results without the edge, window at {x}", names(top(x), side("loudone", 100, x), side("bigone", 160, x), card("rookmaster", "Endgames", x + 260, 200), card("pawnqueen", "Openings", x + 700, 200)) == ["rookmaster", "pawnqueen"], names(top(x), side("loudone", 100, x), side("bigone", 160, x), card("rookmaster", "Endgames", x + 260, 200), card("pawnqueen", "Openings", x + 700, 200)))
    check("only the edge is there yet: nothing to play", names(top(), side("loudone", 100), side("bigone", 160)) == [], names(top(), side("loudone", 100), side("bigone", 160)))
    page = lambda: Page(top(), side("loudone", 100), side("bigone", 160), card("rookmaster", "Endgames", 260, 200), card("pawnqueen", "Openings", 700, 200), url=chess, title="Chess - Twitch - Google Chrome")
    results = lambda: Page(*RESULTS, url=AT, title="mira vale paper lanterns - YouTube - Google Chrome"); cloud = lambda: Page(link("Mira Vale", "https://soundcloud.com/miravale"), link("Paper Lanterns", "https://soundcloud.com/miravale/paper-lanterns"), link("Mira Vale", "https://soundcloud.com/miravale"), url="https://soundcloud.com/search/sounds?q=x", title="SoundCloud")
    for t in MOST:
        for name, make in (("Twitch", page), ("YouTube", results), ("SoundCloud", cloud)):
            r = rig(make(), t, steps=[dict(do="answer", say="I will sort them.")]); check(f"for the brain, on {name}: {t!r}", not r.did and r.asked_brain, (r.did, r.reply))
    for t, name in {"play The Best by Tina Vale": "the best by tina vale", "play Simply the Best": "simply the best", "play Most Girls": "most girls", "play Biggest Fan": "biggest fan", "play the most popular song by Mira Vale": "most popular mira vale", "play Longest Time": "longest time"}.items(): got = playit.meant(t) or {}; check(f"still a name: {t!r}", got.get("name") == name and not got.get("seen"), got)
    whole = playit.Playit.all
    try:
        playit.Playit.all = staticmethod(lambda p: Page(*RESULTS).rows.values())
        for t in ("play the shortest video", "play the second video later"): r = rig(Page(url=AT, title="YouTube"), t, steps=[dict(do="answer", say="I will look.")]); check(f"nor further down the page: {t!r}", not r.did, (r.did, r.reply))
    finally: playit.Playit.all = staticmethod(whole)
    r = rig(page(), "play the first one"); check("the first is the first result", any("rookmaster" in x for x in r.did) and not r.asked_brain, r.did)


def deeds():
    P = playit.Playit
    for t in ("Loop this shit", "loop it", "loop this song", "put it on loop", "Put this on repeat", "play that on repeat", "repeat this song", "keep playing this over and over", "Loop the video", "loop that sh*t please"): check(f"loop: {t!r}", P.other(t) == dict(do="playit", loop=True), P.other(t))
    for t in ("make this loop", "set this to loop", "enable loop", "play that on loop forever"): check(f"loop: {t!r}", P.other(t) == dict(do="playit", loop=True), P.other(t))
    for t in ("I want to see the lyrics", "I wanna see the lyrics", "show me the song lyrics"): check(f"{t!r}", P.other(t) == dict(do="playit", lyrics=True), P.other(t))
    for t in ("make the video loop in Premiere", "no more looping Sam in", "stop the loop when I say so", "enable loop in Ableton", "I want to see the lyrics of Hello"): check(f"left alone: {t!r}", not P.other(t), P.other(t))
    for t in ("stop the loop", "cancel the loop", "turn loop mode off", "stop looping", "turn off the loop", "stop repeating it"): check(f"no loop: {t!r}", P.other(t) == dict(do="playit", loop=False), P.other(t))
    for t in ("Show me the lyrics.", "pull up the lyrics to this song", "I need the lyrics"): check(f"{t!r}", P.other(t) == dict(do="playit", lyrics=True), P.other(t))
    for t, on in (("Turn on subtitles.", True), ("put subtitles on this video", True), ("display subtitles", True), ("gimme subtitles", True), ("kill the subtitles", False), ("subtitles off", False), ("take the subtitles off this video", False), ("turn the subtitles off", False), ("put some subs on", True), ("Can I get subtitles for this video", None), ("give me subtitles for this video", True), ("hide the cc", False)):
        check(f"{t!r}", P.other(t) == (dict(do="playit", subs=on) if on is not None else P.other(t)), P.other(t))
    def shown(was, takes):
        """The player's button, that calls them unavailable whatever is true."""
        now = [was]; me = Fake(check=lambda: None, past=Fake(count=0, done=[], drop=lambda d: None), act=lambda *_: takes and now.__setitem__(0, not now[0])); p = playit.Playit(Fake(terppilot=me)); p.ticked = lambda el: now[0]
        page_ = Fake(url="https://www.youtube.com/watch?v=abcdefghijk", body=[dict(id=1, role="Button", label="Subtitles/closed captions unavailable", el=object())])
        with patch.object(undo, "note"):
            try: p.subs(page_, True); return p.outcome
            except playit.Trouble as e: return str(e)
    check("subtitles that show, though the player calls them unavailable", shown(True, True) == "The subtitles are on already.")
    check("and that it switches on all the same", shown(False, True) == "The subtitles are on.", shown(False, True))
    check("only one that does not take it has none", "no subtitles" in shown(False, False))
    check('"find me a good song on YouTube" is no search for "me a good song"', not reflex.HUNT.fullmatch("find me a good song on youtube") and reflex.HUNT.fullmatch("find cats on youtube"))
    for t in ("Turn off the lyrics", "write me some lyrics", "show me the lyrics of Hello"): check(f"{t!r} is for the brain", not (P.other(t) or {}).get("lyrics"), P.other(t))
    for t in ("Download this video", "download that song", "download this shit"): check(f"{t!r}", P.other(t) == dict(do="playit", fetch=True), P.other(t))
    for t in ("repeat after me", "loop in Sam", "download the report", "repeat that", "save this"): check(f"left alone: {t!r}", not P.other(t), P.other(t))


def takes_back():
    """What "undo that" finds after each of them, and what it then does."""
    last = lambda r: (r.L.past.done or [None])[-1]
    r = rig(Page(dict(role="Text", label="Storm at the coast"), dict(role="Button", label="Play video", web=True), url="https://news.example/a", title="Storm"), "play the video"); d = last(r); check("a Play button was pressed: undo has a way back", d and d.back and d.kind == "sound", d)
    d and d.back and d.back(); check("and that pauses it", r.did[-1:] == ["pause"], r.did)
    r = rig(Page(dict(role="Text", label="Quarterly report"), url="https://docs.example/", title="Report"), "play it"); check("nothing was pressed: undo is about what came before", not last(r), last(r))
    P, page = r.P, Page(dict(role="CheckBox", label="Repeat"), url="https://soundcloud.com/miravale/paper-lanterns", title="x"); on = [False]; page.click = lambda row: on.__setitem__(0, not on[0]); P.ticked = lambda el: on[0]
    P.loop(page, True); d = last(r); check("a loop was switched on: noted, with a way back", on[0] and d and d.back, (on, d)); n = len(r.L.past.done)
    P.loop(page, True); check("it looped already: nothing to note", len(r.L.past.done) == n and on[0], r.L.past.done)
    d and d.back(); check("undo switches it off", not on[0], on)
    r = rig(Page(url=TUBE + "watch?v=eeeeeeeeeee", title="Mira Vale - YouTube"), "download this video"); check("no button for it: nothing to take back", not last(r) and "no download button" in r.reply["say"], (r.reply, last(r)))


def lists():
    """How other sites write what they have, as their pages said it in December 2026. The names are made up."""
    G = "https://www.google.com/goto?url="; text = lambda t: dict(role="Text", label=t, web=True); side = lambda n, y: link(f"{n} Chatting Live 4K viewers", f"https://www.twitch.tv/{n}", at=(0, y, 240, y + 40))
    T = lambda url, *rows: [(x.title, x.by, x.long) for x in playit.things(Page(*rows).body, url)]
    check("a search page that hides where its links lead", T("https://www.google.com/search?q=x", link("Settings", G + "a"), link("Paper Lanterns [Video] YouTube \u00b7 Harbour Lights 22.3M+ views \u00b7 5 years ago", G + "b"), link("Cold Morn (2021) by Mira Vale on SomeDb. Play on SomeDb. 2:36", G + "c")) == [("Paper Lanterns [Video]", "Harbour Lights", 0), ("Cold Morn (2021)", "Mira Vale", 156)])
    check("one that writes the length behind it", T("https://www.bing.com/videos/search?q=x", link("Paper Lanterns from YouTube \u00b7 Duration: 2 minutes 4 seconds \u00b7 1.4M views", "https://www.bing.com/videos/riverview/relatedvideo?q=x&&mid=89BE")) == [("Paper Lanterns", "", 124)])
    check("links without a name", T("https://duckduckgo.com/?q=x", link("", TUBE + "watch?v=aaaaaaaaaaa"), text("2:09"), text("Paper Lanterns (Official)"), dict(role="Button", label="Menu"), link("", TUBE + "watch?v=bbbbbbbbbbb"), text("Cold Morn live")) == [("Paper Lanterns (Official)", "", 0), ("Cold Morn live", "", 0)])
    check("the channels at the edge of the page are no results", T("https://www.twitch.tv/search?term=x", side("harbour", 200), side("tides", 260), link("miravale painting lanterns Art Live 300 viewers", "https://www.twitch.tv/miravale", at=(300, 200, 900, 400))) == [("miravale painting lanterns Art Live 300 viewers", "", 0)])
    check("pages about the site are no tracks", T("https://soundcloud.com/for-artists", link("Artist Resources", "https://soundcloud.com/for-artists/resources"), link("READ MORE", "https://soundcloud.com/for-artists/report")) == [])
    tab = playit.named_tab; check("the name of a page without the browser's", tab("Paper Lanterns and 2 more pages - Profile 1 - Microsoft\u200b Edge") == "Paper Lanterns" == tab("Paper Lanterns - YouTube - Google Chrome") == tab("Paper Lanterns - YouTube - Personal - Microsoft\u200b Edge"), tab("Paper Lanterns - YouTube - Personal - Microsoft\u200b Edge"))
    check("a player's own links", T("https://music.youtube.com/search?q=x", link("Play Paper Lanterns - Mira Vale", "https://music.youtube.com/watch?v=aaaaaaaaaaa")) == [("Paper Lanterns - Mira Vale", "", 0)])
    check("a mix or a playlist is not one of the videos", T(AT, link("Mix", TUBE + "watch?v=mmmmmmmmmmm&list=RDEMabc&start_radio=1"), link("Mix - Mira Vale", TUBE + "watch?v=mmmmmmmmmmm&list=RDEMabc&start_radio=1"), link("Tides, all parts", TUBE + "watch?v=nnnnnnnnnnn&list=PLabc"), link("Paper Lanterns 2 minutes", TUBE + "watch?v=aaaaaaaaaaa&list=RDaaaaaaaaaaa&start_radio=1")) == [("Paper Lanterns", "", 120)])
    check("tracks, not their makers", T("https://soundcloud.com/search/sounds?q=x", link("Mira Vale", "https://soundcloud.com/miravale"), link("Paper Lanterns", "https://soundcloud.com/miravale/paper-lanterns"), link("Mira Vale", "https://soundcloud.com/miravale"), link("Library", "https://soundcloud.com/you/library")) == [("Paper Lanterns", "Mira Vale", 0)])


def names():
    q = playit.quoted
    check("what a sentence names", q("Try \u2018Cold Mornëy\u2019 by Mira Vale if you want.")[0] == ["Cold Mornëy"] and q("Try \u2018Cold Mornëy\u2019 by Mira Vale if you want.")[1] == "Cold Mornëy by Mira Vale", q("Try \u2018Cold Mornëy\u2019 by Mira Vale if you want."))
    check("what it teaches him to say is no song", q("That did not work. An easy one to begin with: \u201cset a timer for ten minutes\u201d.") == ([], "") and q("Try \u201cOpen Your Eyes\u201d by Mira Vale.")[0] == ["Open Your Eyes"], q("An easy one to begin with: \u201cset a timer for ten minutes\u201d."))
    check("an apostrophe is no quote", q("It's Mira's best one, isn't it?") == ([], ""), q("It's Mira's best one, isn't it?"))
    few = [playit.Thing("a", "Rook Takes All", "", None), playit.Thing("b", "Give It To Me Now", "", None)]; check("a name of small words is all of them", playit.told(few, "You could go with \u201cTake On Me\u201d by A-Tide.") is None and playit.told([*few, playit.Thing("c", "A-Tide - Take On Me", "", None)], "Try \u201cTake On Me\u201d.").key == "c")
    T = lambda title, long=180, **k: playit.Thing(title, title, "", None, long, **k)
    pile = [T("Paper Lanterns (cover) by Joe"), T("Mira Vale - Paper Lanterns"), T("Paper Lanterns 10 hours", 36000)]; check("the song itself before a cover and a loop", playit.best(pile, "paper lanterns by mira vale").title == "Mira Vale - Paper Lanterns")
    check("a cover, if he says so", "cover" in playit.best(pile, "paper lanterns cover").title)


def subtitles():
    """The player's own button, pressed as every other step is: through pilot.act, where a stop, a "don't" and what needs a yes are looked at."""
    for on in (True, False):
        page = I.Page(dict(label="Subtitles/closed captions (c)"), title="Harbour - YouTube", url="https://www.youtube.com/watch?v=aB3dE5gH7jK"); now = [not on]
        page.click = lambda r, now=now, page=page: (page.did.append(r["label"]), now.__setitem__(0, not now[0]))
        L = pilot.TerpPilot(I.Driver(page), None, lambda *a: True); L.window = page; L.past.begin()
        part = playit.Playit(Fake(terppilot=L)); part.ticked = lambda el, now=now: now[0]; asked = []; act = L.act; L.act = lambda step, w, *a, **k: (asked.append(step["do"]), act(step, w, *a, **k))[1]
        L.host = part.host; part.host.addons, part.host.owner = {}, lambda do: None
        part.subs(page, on); check(f"subtitles {'on' if on else 'off'}: one press, and it goes through pilot.act", now == [on] and len(page.did) == 1 and asked == ["click"], (now, page.did, asked))
        done = L.past.done; check("  one thing to take back, and it says what", len(done) == 1 and done[0].kind == "sound" and done[0].back, [(d.kind, d.said) for d in done])
        part.subs(page, on); check("  so already: nothing is pressed", len(page.did) == 1, page.did)
        L.past.busy = True; done[0].back(); L.past.busy = False; check("  undo: as it was", now == [not on] and len(L.past.done) == 1, (now, page.did))
        L.halted = True
        try: part.subs(page, on); got = "pressed"
        except pilot.Halt: got = "stopped"
        check("  after a stop it presses nothing", got == "stopped" and now == [not on], (got, now))


if __name__ == "__main__":
    words_alone(); not_now(); in_editors(); abroad(); names(); lists(); deeds(); takes_back(); subtitles(); pages(); heard_wrong(); finds(); beside()
    print(f"{sum(good)} of {len(good)}"); sys.exit(not all(good))
