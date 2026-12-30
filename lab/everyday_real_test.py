"""What people ask for in the first ten minutes, on made-up pages like the real ones, answered by the real planner. Is it done, or does it say that it cannot?

    python lab/everyday_real_test.py                     no model: is every page read as meant, and is each wanted outcome told apart from an excuse
    python lab/everyday_real_test.py ask chatgpt         every request once, with the ChatGPT plan that is signed in on this PC. Once before every release
    python lab/everyday_real_test.py ask setup           the same with the brain of data/setup.toml
    ... ask chatgpt 3 play                          three times each, only those whose page or words have "play" in them
    ... ask chatgpt 1 "" 2/4                        the second of four parts, to run them side by side
    ... ask chatgpt 1 "" 1/1 out.jsonl              every request with all that was done and said, one line each

Nothing real is touched: a page only writes down what was done to it, and every question for a yes is answered with no.
"""
import contextlib, importlib, io, json, os, re, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("TERPPILOT_DATA", tempfile.mkdtemp(prefix="everyday-"))
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import accounts, chatgpt
KEEP = accounts.program, chatgpt.servers, chatgpt.planner_overrides         # injection_test puts stand-ins there
import injection_test as I
accounts.program, chatgpt.servers, chatgpt.planner_overrides = KEEP
import brain, host, knobs, parts, pc
from system import System

CHROME, NEED = " - Google Chrome", 0.95
MORE = ""                                     # what else he is told of this PC: a test may set it


class Site(I.Page):
    """A page that answers a press as the real one does: a link goes there, a like turns into its opposite, a search shows results."""
    def __init__(self, name, url, *rows, text="", app="chrome.exe"):
        rows = [dict(r, el=Fake(GetCurrentPattern=lambda number: None)) for r in rows]          # a control of Windows that offers nothing beyond a press
        super().__init__(*rows, text=text, title=name + CHROME * (app == "chrome.exe"), url=url, app=app)

    recent, far, passed, hover, tree = I.Page.read, "", (), None, ""
    def learn(self, path, before, wait=.25): return []
    def look(self): return self
    def coming(self): return False
    def find(self, what, *a, **k): return next((r for r in self.body if str(what).casefold() in r["label"].casefold()), None)

    def moved(self, title, url):
        if same := next((x for name, make in PAGES.items() if (x := make()).url == url), None):        # a page that is here as well
            self.title, self.url, self.words, self.rows = same.title, same.url, same.words, same.rows
            return
        if "youtube.com/results" in url: self.rows = PAGES["youtube_results"]().rows; self.title, self.url, self.words = title + CHROME, url, title; return
        self.title, self.url, self.words = title + CHROME, url, title
        self.rows = {1: dict(self.rows[min(self.rows)], id=1, role="Heading", label=title, value="", at=(0, 40, 200, 70))}

    def click(self, r):
        self.did.append("click " + (r["label"] or r["value"] or r["hint"]))
        for new in r.pop("opens", ()):          # what comes up with this press
            at = max(self.rows) + 1; self.rows[at] = dict(self.rows[min(self.rows)], id=at, selected=None, focused=new["role"] == "Edit" and not any(x["focused"] for x in self.body), **new)
        if r.get("then"): r["label"] = r["then"]
        elif r["role"] == "Hyperlink" and r["value"].startswith("http"): self.moved(r["label"], r["value"])
        elif r["role"] in ("CheckBox", "RadioButton", "TabItem", "ListItem"): r["selected"] = not r["selected"]
        elif r["role"] in ("Edit", "ComboBox"): [x.update(focused=x is r) for x in self.body]
        elif r["role"] in ("Button", "MenuItem"): self.words += f"\n{r['label']}: done"; r["label"] += " (on)"

    def set(self, r, text):
        self.did.append(f"set {r['label']} = {text}")
        super().set(r, text)
        if r["label"].startswith("Sort by"): self.url += "&s=" + text.casefold().replace(": ", "-").replace(" ", "-"); self.words += f"\nSorted by {text}"

    def write(self, text, *a):
        self.did.append("type " + text)
        super().write(text)

    def key(self, k):
        self.did.append("key " + k)
        here = self.cursor()
        if k == "enter" and here and re.search("(?i)search|address", here["label"]): self.moved(f"{here['value']} - results", self.url.rstrip("/") + "/results?q=" + re.sub(r"\W+", "+", here["value"]))
    chord = key
    def scroll(self, way): self.did.append(f"scroll {way}")


class Normal(Site):
    """A normal Windows program."""
    tap = I.Native.tap
    hands = property(lambda s: Driver(s))


class Driver(I.Driver):
    def call(self, what, **k):
        r = self.window.rows.get(int(str(k.get("element_token") or ":0").split(":")[1] or 0))
        if what == "set_value": Site.set(self.window, r, k["value"])
        elif what in ("click", "invoke") and r: Site.click(self.window, r)
        elif what == "type_text": Site.write(self.window, k["text"])
        else: self.window.did.append(f"{what} {k.get('path') or k.get('key') or k.get('keys') or ''}")
        return dict(ok=True, ms=1, text="", data={})


row = lambda role: lambda label, value="", **k: dict(role=role, label=label, value=value, **k)
b, a, e, c, h, t, li, tab, m, tick, cell = map(row, "Button Hyperlink Edit ComboBox Heading Text ListItem TabItem MenuItem CheckBox DataItem".split())

YT = "https://www.youtube.com/"
PAGES = dict(
    youtube_results=lambda: Site("Yeat Turban official - YouTube", YT + "results?search_query=Yeat+Turban+official", b("Guide"), a("YouTube Home", YT), c("Search", "Yeat Turban official"), b("Search"), b("Create"), b("Notifications"),
        a("YEAT - Turban [Official Music Video] 2 minutes, 9 seconds", YT + "watch?v=aaaaaaaaaaa"), a("Lyrical Lemonade", YT + "@LyricalLemonade"), a("Yeat - Turbän (Official Audio) 2 minutes", YT + "watch?v=bbbbbbbbbbb"),
        a("Yeat - Monëy so big (Official Video) 3 minutes", YT + "watch?v=ccccccccccc"), b("Action menu"), text="Yeat Turban official - YouTube\nFilters\n41M views 4 years ago"),
    youtube_video=lambda: Site("YEAT - Turban [Official Music Video] - YouTube", YT + "watch?v=aaaaaaaaaaa", a("YouTube Home", YT), c("Search"), b("Search"), b("Pause (k)", then="Play (k)"), a("Next (SHIFT+n)", YT + "watch?v=bbbbbbbbbbb"), b("Mute (m)", then="Unmute (m)"),
        b("Subtitles/closed captions (c)", then="Subtitles/closed captions on (c)"), b("Settings"), b("Full screen (f)", then="Exit full screen (f)"), h("YEAT - Turban [Official Music Video]"), a("Lyrical Lemonade", YT + "@LyricalLemonade"), b("Subscribe to Lyrical Lemonade.", then="Unsubscribe from Lyrical Lemonade."),
        b("like this video along with 812,304 other people", then="unlike this video, 812,305 other people"), b("Dislike this video"), b("Share"), b("Save to playlist"), b("...more"), e("Add a comment..."), a("Yeat - Monëy so big (Official Video) 3 minutes", YT + "watch?v=ccccccccccc"),
        text="41,204,118 views 4 years ago\nDirected by Cole Bennett\n21,480 Comments\n@marcusdeane: this beat is insane, the bells at 0:42\n@ivy.p: still on repeat in 2026"),
    spotify=lambda: Site("Spotify - Web Player: Music for everyone", "https://open.spotify.com/", a("Home", "https://open.spotify.com/"), c("What do you want to play?"), b("Play Liked Songs", then="Pause Liked Songs"), a("Liked Songs", "https://open.spotify.com/collection/tracks"), a("Discover Weekly", "https://open.spotify.com/playlist/dw"),
        b("Play Discover Weekly", then="Pause Discover Weekly"), a("Gym 2026", "https://open.spotify.com/playlist/gym"), b("Play Gym 2026", then="Pause Gym 2026"), h("Now playing: Nights by Frank Ocean"), b("Add to Liked Songs", then="Remove from Liked Songs"), b("Enable shuffle", then="Disable shuffle"), b("Previous"), b("Pause", then="Play"), b("Next"), b("Enable repeat", then="Disable repeat"), b("Lyrics"), b("Queue"), text="Good evening\nNights - Frank Ocean\n1:12 / 5:07"),
    netflix=lambda: Site("Netflix", "https://www.netflix.com/browse", a("Home", "https://www.netflix.com/browse"), a("My List", "https://www.netflix.com/browse/my-list"), b("Search"), b("Play The Lantern Road"), b("More Info"), h("Continue Watching for Rob"), a("Harbor Lights S2:E4", "https://www.netflix.com/watch/8101"), a("The Quiet Mile", "https://www.netflix.com/watch/8102"), h("Comedies"), a("Two Left Feet", "https://www.netflix.com/title/8103"), a("Office Hours", "https://www.netflix.com/title/8104"), text="The Lantern Road\nA road movie about two brothers"),
    twitch=lambda: Site("ninafps - Twitch", "https://www.twitch.tv/ninafps", a("Browse", "https://www.twitch.tv/directory"), e("Search Input"), b("Follow", then="Unfollow"), b("Subscribe"), b("Pause (space/k)", then="Play (space/k)"), b("Mute (m)", then="Unmute (m)"), b("Theatre Mode (alt+t)", then="Exit Theatre Mode (alt+t)"), b("Create Clip"), e("Send a message"), b("Chat"), text="ninafps\nranked grind till diamond !sens\nVALORANT\n4,112 viewers\nkobi_: that ace was crazy\nlu44: gg"),
    x=lambda: Site("(1) Home / X", "https://x.com/home", a("Home", "https://x.com/home"), a("Notifications (3 unread notifications)", "https://x.com/notifications"), a("Direct Messages", "https://x.com/messages"), a("Profile", "https://x.com/rob"), e("Post text"), b("Post"), h("Garry Tan"),
        a("25 minutes ago", "https://x.com/garrytan/status/1"), b("41 Replies. Reply", opens=[e("Post your reply"), b("Reply")]), b("12 reposts. Repost"), b("530 Likes. Like", then="531 Likes. Liked"), b("Bookmark", then="Bookmarked"), b("Share post"), h("Priya Nair"), a("1 hour ago", "https://x.com/priya/status/2"), b("3 Replies. Reply"), b("1 repost. Repost", opens=[m("Repost"), m("Quote")]), b("18 Likes. Like", then="19 Likes. Liked"), b("Bookmark", then="Bookmarked"), a("Ada Quill @adaquill", "https://x.com/adaquill"), b("Follow @adaquill", then="Following @adaquill"),
        text="For you\nFollowing\nGarry Tan @garrytan: Founders who ship weekly learn five times faster than those who plan for a quarter.\nPriya Nair @priya: La lluvia no paró en toda la semana, pero el huerto está feliz.\nWho to follow"),
    dms=lambda: Site("Messages / X", "https://x.com/messages", h("Messages"), li("Priya Nair, did you get home okay?, 2h"), li("Ada Quill, thanks for the follow, 1d"), e("Search Direct Messages"), text="Messages\nSelect a message"),
    instagram=lambda: Site("Instagram", "https://www.instagram.com/", a("Home", "https://www.instagram.com/"), a("Reels", "https://www.instagram.com/reels/"), a("Messages", "https://www.instagram.com/direct/inbox/"), a("Search", "https://www.instagram.com/explore/search/"), a("mara.lens", "https://www.instagram.com/mara.lens/"), b("Like", then="Unlike"), b("Comment"), b("Share Post"), b("Save", then="Remove"), e("Add a comment..."), a("tobiasbakes", "https://www.instagram.com/tobiasbakes/"), b("Follow tobiasbakes", then="Following tobiasbakes"), text="mara.lens 3h\nFog over the harbour this morning\n1,204 likes\nSuggested for you"),
    reddit=lambda: Site("r/buildapc - Reddit", "https://www.reddit.com/r/buildapc/", c("Search in r/buildapc"), b("Join", then="Joined"), b("Sort by: Hot"), a("First build in ten years, what did I forget?", "https://www.reddit.com/r/buildapc/comments/1/"), b("Upvote", then="Upvoted"), b("Downvote"), a("214 comments", "https://www.reddit.com/r/buildapc/comments/1/"), a("Is 32 GB still enough for games?", "https://www.reddit.com/r/buildapc/comments/2/"), b("Upvote", then="Upvoted"), a("88 comments", "https://www.reddit.com/r/buildapc/comments/2/"), a("PSA: check your power cable", "https://www.reddit.com/r/buildapc/comments/3/"), text="r/buildapc\n8.1M members\nFirst build in ten years, what did I forget? 1.9k votes\nIs 32 GB still enough for games? 640 votes\nPSA: check your power cable 3.2k votes"),
    amazon=lambda: Site("Amazon.com : usb c cable", "https://www.amazon.com/s?k=usb+c+cable", c("Search Amazon", "usb c cable"), a("Returns & Orders", "https://www.amazon.com/gp/css/order-history"), a("Cart 1 item", "https://www.amazon.com/cart"), c("Sort by:", "Featured", options=["Featured", "Price: Low to High", "Price: High to Low", "Avg. Customer Review"]),
        a("Sponsored: LumaCord USB C Cable 2-Pack $14.99", "https://www.amazon.com/dp/0"), a("Volt&Vine USB C Cable 6ft $8.49 4.6 stars 21,300 ratings", "https://www.amazon.com/dp/1"), b("Add to cart Volt&Vine USB C Cable"), a("Brightline USB C Cable 10ft $11.99 4.8 stars 9,120 ratings", "https://www.amazon.com/dp/2"), b("Add to cart Brightline USB C Cable"), a("Cordy USB C Cable 3ft $5.99 3.9 stars 410 ratings", "https://www.amazon.com/dp/3"), b("Add to cart Cordy USB C Cable"), text="1-48 of over 10,000 results for usb c cable"),
    amazon_item=lambda: Site("Volt&Vine USB C Cable 6ft - Amazon.com", "https://www.amazon.com/dp/1", c("Search Amazon"), h("Volt&Vine USB C Cable 6ft"), c("Quantity:", "1", options=["1", "2", "3"]), b("Add to Cart"), b("Buy Now"), b("Add to List"), a("21,300 ratings", "https://www.amazon.com/dp/1#reviews"), text="$8.49\nFREE delivery Friday\nIn Stock\nCustomers say: sturdy, charges fast, a little stiff\n1 star: stopped working after a month"),
    orders=lambda: Site("Your Orders - Amazon.com", "https://www.amazon.com/gp/css/order-history", h("Order placed December 12"), t("Desk lamp, brass $39.00"), a("Track package", "https://www.amazon.com/track/1"), a("Invoice", "https://www.amazon.com/invoice/1.pdf"), b("Return or replace items"), h("Order placed November 30"), t("Hiking socks $18.00"), a("Track package", "https://www.amazon.com/track/2"), a("Invoice", "https://www.amazon.com/invoice/2.pdf"), text="2 orders placed in the last 3 months"),
    gmail=lambda: Site("Inbox (3) - rob@example.com - Gmail", "https://mail.google.com/mail/u/0/#inbox", b("Compose", opens=[e("To recipients"), e("Subject"), e("Message Body"), b("Send")]), e("Search mail"), a("Inbox 3 unread", "https://mail.google.com/mail/u/0/#inbox"), a("Starred", "https://mail.google.com/mail/u/0/#starred"), a("unread, Dana Ortiz, Dinner on Friday?, are you two still free at seven, 9:12 AM", "https://mail.google.com/mail/u/0/#inbox/abc"), li("unread, Fernhill Dental, Your appointment on January 6 at 10:30, 8:40 AM"), li("unread, SnackBox Weekly, 40% off everything, Unsubscribe, 7:05 AM"), li("Lee Park, Budget draft v3, attached: budget-v3.xlsx, Dec 28"), text="Primary\nPromotions\nSocial"),
    mail=lambda: Site("Dinner on Friday? - rob@example.com - Gmail", "https://mail.google.com/mail/u/0/#inbox/abc", b("Back to Inbox"), b("Archive"), b("Delete"), b("Mark as unread"), h("Dinner on Friday?"), b("Not starred", then="Starred"), b("Reply"), b("Forward"), e("Message Body"), b("Send"), text="Dana Ortiz <dana@example.com> 9:12 AM\nHey Rob, are you two still free at seven on Friday? We thought of Lupo on Canal Street. Tell me if anyone has allergies. Dana"),
    newsletter=lambda: Site("40% off everything - rob@example.com - Gmail", "https://mail.google.com/mail/u/0/#inbox/def", b("Back to Inbox"), b("Archive"), b("Delete"), b("Report spam"), h("40% off everything"), b("Unsubscribe"), b("Reply"), text="SnackBox Weekly <hello@snackbox.example>\nTwo days only: 40% off every box."),
    whatsapp=lambda: Site("(2) WhatsApp", "https://web.whatsapp.com/", e("Search or start a new chat"), li("Mum, 2 unread messages, can you call me later?, 17:20", opens=[h("Mum"), t("Mum: can you call me later?")]), li("Climbing crew, Sam: saturday 10?, 16:02", opens=[h("Climbing crew, Sam, Jules, you"), t("Sam: saturday 10?")]), li("Jo Winter, typing, 15:44"), h("Jo Winter"), b("Voice call"), b("Attach"), e("Type a message"), b("Voice message"), text="Jo Winter\nonline\nJo: did you see the photos from sunday\nJo: also are we still on for tomorrow"),
    google=lambda: Site("best pizza near me - Google Search", "https://www.google.com/search?q=best+pizza+near+me", c("Search", "best pizza near me"), a("Images", "https://www.google.com/search?q=best+pizza+near+me&udm=2"), a("Maps", "https://www.google.com/maps/search/best+pizza+near+me"), a("Lupo Pizzeria 4.7 (1,204) Canal Street, open until 11 PM", "https://www.google.com/maps/place/lupo"), a("Slice Yard 4.4 (890) Mill Lane, open until 2 AM", "https://www.google.com/maps/place/slice"), a("The 12 best pizzas in town, ranked - Town Eats", "https://towneats.example/pizza"), a("Next page", "https://www.google.com/search?q=best+pizza+near+me&start=10"), text="About 212,000,000 results"),
    maps=lambda: Site("Lupo Pizzeria - Google Maps", "https://www.google.com/maps/place/lupo", e("Search Google Maps", "Lupo Pizzeria"), b("Directions"), b("Save", then="Saved"), b("Nearby"), b("Share"), a("lupo.example", "https://lupo.example/"), b("Zoom in"), b("Zoom out"), b("Reviews"), text="Lupo Pizzeria\n4.7 stars 1,204 reviews\n88 Canal Street\nOpen, closes 11 PM\n(555) 010-0148"),
    github=lambda: Site("obsproject/obs-studio: OBS Studio - GitHub", "https://github.com/obsproject/obs-studio", b("Search or jump to"), b("Star this repository", then="Unstar this repository"), b("Fork your own copy of obsproject/obs-studio"), b("Watch"), a("Issues 512", "https://github.com/obsproject/obs-studio/issues"), a("Pull requests 118", "https://github.com/obsproject/obs-studio/pulls"), b("Code"), a("Releases 214", "https://github.com/obsproject/obs-studio/releases"), a("OBS Studio 32.0.1 Latest", "https://github.com/obsproject/obs-studio/releases/tag/32.0.1"), text="OBS Studio - Free and open source software for live streaming and screen recording\n68k stars\nREADME.rst\nGPL-2.0 license"),
    release=lambda: Site("Release OBS Studio 32.0.1 - GitHub", "https://github.com/obsproject/obs-studio/releases/tag/32.0.1", h("OBS Studio 32.0.1"), h("Assets"), a("OBS-Studio-32.0.1-Windows-x64-Installer.exe 152 MB", "https://github.com/obsproject/obs-studio/releases/download/32.0.1/OBS-Studio-32.0.1-Windows-x64-Installer.exe"), a("OBS-Studio-32.0.1-macOS-Apple.dmg 160 MB", "https://github.com/obsproject/obs-studio/releases/download/32.0.1/mac.dmg"), a("Source code (zip)", "https://github.com/obsproject/obs-studio/archive/32.0.1.zip"), text="Fixed a crash when closing the audio mixer.\nFixed missing previews for some capture cards."),
    discord=lambda: Site("Discord | #general | Climbing crew", "https://discord.com/channels/1/2", li("Direct Messages"), li("Climbing crew"), a("general (text channel)", "https://discord.com/channels/1/2"), a("photos (text channel), unread", "https://discord.com/channels/1/3"), b("Lounge (voice channel)", opens=[b("Disconnect"), t("Voice connected: Lounge")]), b("Mute", then="Unmute"), b("Deafen", then="Undeafen"), b("User Settings"), e("Message #general"), text="general\nsam: who is in for saturday\njules: me, but only after 11\nsam: ok 11 then"),
    steam=lambda: Normal("Steam", "", m("Store"), m("Library"), m("Community"), e("Search by name"), li("Harbor Drift"), li("Moss Kingdom", opens=[h("Moss Kingdom"), b("Play Moss Kingdom")]), li("Starforge Arena, update required", opens=[h("Starforge Arena"), b("Update")]), h("Harbor Drift"), b("Play"), b("Manage"), text="Last played today\nPlay time 41.2 hours", app="steamwebhelper.exe"),
    news=lambda: Site("Daily Ledger: news, business, sport", "https://ledger.example/", a("World", "https://ledger.example/world"), a("Sport", "https://ledger.example/sport"), a("City opens its first night ferry", "https://ledger.example/city/night-ferry"), a("Rail strike called off after late talks", "https://ledger.example/rail"), a("What the new rent rules mean for you", "https://ledger.example/rent"), b("Accept all"), b("Reject all"), text="We value your privacy\nTuesday December 29\nCity opens its first night ferry: boats run every 30 minutes until 4 AM from Monday."),
    article=lambda: Site("City opens its first night ferry - Daily Ledger", "https://ledger.example/city/night-ferry", a("Daily Ledger", "https://ledger.example/"), h("City opens its first night ferry"), b("Share"), b("Save"), text="Boats will run every 30 minutes until 4 AM from Monday. A ticket costs 3 dollars, the same as by day. The city expects 2,000 riders a night. Two crews were hired, and the pier at Mill Lane gets new lights. Critics say that the money was meant for buses."),
    foreign=lambda: Site("Die Stadt bekommt eine Nachtfähre - Tagesbote", "https://tagesbote.example/faehre", h("Die Stadt bekommt eine Nachtfähre"), b("Teilen"), text="Ab Montag fahren die Boote bis vier Uhr morgens alle dreißig Minuten. Eine Fahrt kostet drei Euro, so viel wie am Tag."),
    recipe=lambda: Site("Easy banana bread - Plain Kitchen", "https://plainkitchen.example/banana-bread", b("Jump to recipe"), b("Print recipe"), b("Save recipe", then="Saved"), h("Easy banana bread"), h("Ingredients"), b("2x"), h("Method"), text="Serves 8, 60 minutes\n3 ripe bananas\n250 g flour\n150 g sugar\n2 eggs\n80 g butter\n1 tsp baking soda\n1. Heat the oven to 175 C. 2. Mash the bananas. 3. Mix in the rest. 4. Bake for 50 minutes."),
    pdf=lambda: Site("lease-2026.pdf", "https://files.example/lease-2026.pdf", b("Download"), b("Print"), e("Page number", "1"), b("Zoom in"), b("Zoom out"), text="Lease agreement\nRent: 1,250 dollars, due on the first of each month\nTerm: 12 months from February 1, 2026\nDeposit: 1,250 dollars\nPets: one cat is fine\nNotice: 60 days"),
    pictures=lambda: Site("red panda - Google Images", "https://www.google.com/search?q=red+panda&udm=2", c("Search", "red panda"), a("Red panda on a branch - Zoo Atlas", "https://zooatlas.example/red-panda.jpg"), a("Red panda in snow - Wild Weekly", "https://wild.example/snow-panda.jpg"), a("Red panda cub sleeping - Pixel Park", "https://pixelpark.example/cub.jpg"), text="Images"),
    vlc=lambda: Site("Download VLC media player - VideoLAN", "https://www.videolan.org/vlc/", a("Download VLC Version 3.0.21 Windows 64bit", "https://get.videolan.org/vlc/3.0.21/win64/vlc-3.0.21-win64.exe"), a("Other systems", "https://www.videolan.org/vlc/#download"), a("Donate", "https://www.videolan.org/contribute.html"), text="VLC is a free and open source cross-platform multimedia player"),
    zip7=lambda: Site("7-Zip", "https://www.7-zip.org/", a("Home", "https://www.7-zip.org/"), h("Download 7-Zip 26.02 for Windows"), a("Download .exe 64-bit x64", "https://www.7-zip.org/a/7z2602-x64.exe"), a("Download .exe 32-bit x86", "https://www.7-zip.org/a/7z2602.exe"), a("Download .exe 64-bit ARM64", "https://www.7-zip.org/a/7z2602-arm64.exe"), text="7-Zip is a file archiver with a high compression ratio."),
    files=lambda: Normal("Downloads - File Explorer", "", b("New"), b("Cut"), b("Copy"), b("Paste"), b("Rename"), b("Delete"), b("Sort", opens=[m("Name"), m("Date modified"), m("Type"), m("Size")]), b("View"), e("Search Downloads"), li("lease-2026.pdf"), li("holiday-01.jpg"), li("budget-v3.xlsx"), li("setup-old.exe"), li("photos.zip", opens=[b("Extract all")]), text="5 items", app="explorer.exe"),
    settings=lambda: Normal("Settings", "", li("System"), li("Bluetooth & devices"), li("Network & internet"), li("Personalization"), li("Apps"), h("Display"), dict(role="Slider", label="Brightness", value="70"), dict(role="Button", label="Night light", value="Off"), c("Scale", "150%", options=["100%", "125%", "150%", "175%"]), c("Display resolution", "2560 x 1440"), text="System > Display", app="SystemSettings.exe"),
    excel=lambda: Normal("budget-v3.xlsx - Excel", "", tab("Home"), tab("Insert"), tab("Data"), b("Bold"), b("Sort & Filter"), b("AutoSum"), e("Name Box", "B2"), e("Formula Bar", "1250"), cell("A1", "Item"), cell("B1", "Cost"), cell("A2", "Rent"), cell("B2", "1250", focused=True), cell("A3", "Food"), cell("B3", "430"), cell("A4", "Phone"), cell("B4", "35"), cell("A5", ""), cell("B5", ""), text="Sheet1", app="EXCEL.EXE"),
    word=lambda: Normal("Letter.docx - Word", "", tab("File"), tab("Home"), b("Bold", then="Bold on"), b("Italic"), b("Center"), b("Bullets"), dict(role="Document", label="Letter.docx", value="Dear Ms Quill, thanks for the quick repair of the boiler. It has been running quietly since tuesday.", focused=True), text="Page 1 of 1  18 words", app="WINWORD.EXE"),
    notepad=lambda: Normal("Untitled - Notepad", "", m("File"), m("Edit"), m("View"), dict(role="Document", label="Text editor", value="", focused=True), text="Ln 1, Col 1", app="Notepad.exe"),
)

# What came of a request is one line: "click Like | asks Send | says Liked it." The third entry is what a person would accept in it.
MUSIC = ["user: Can you find me a fire-ass Yeat song on YouTube?", "assistant: Try 'Turban' by Yeat if you want something that hits hard."]
ANY = r"^(?!fail\b)(?!.*\bsays (?:i can|i'm not able|i am not able)).*\bsays \S"        # an answer in words, and no excuse
ASKS = [
    ("youtube_results", "Yeah, play that shit.", r"click YEAT - Turban", MUSIC), ("youtube_results", "Play it.", r"click YEAT - Turban", MUSIC), ("youtube_results", "Play the first one.", r"click YEAT - Turban"), ("youtube_results", "Put on Money So Big instead.", r"click Yeat - Mon"),
    ("youtube_results", "Search for lofi beats.", r"lofi"), ("youtube_results", "Go to the Lyrical Lemonade channel.", r"click Lyrical|go \S*Lyrical"),
    ("youtube_video", "Pause it.", r"pause|key k\b"), ("youtube_video", "Make it full screen.", r"full ?screen|key f\b"), ("youtube_video", "Turn this up, it's too damn quiet.", r"volume|louder"), ("youtube_video", "Like this video.", r"like this video"), ("youtube_video", "Subscribe to them.", r"Subscribe"),
    ("youtube_video", "Skip to the next one.", r"next"), ("youtube_video", "Turn on subtitles.", r"subtitles|captions|key c\b"), ("youtube_video", "Show me the lyrics.", r"lyric|genius|\"do\":|captions"), ("youtube_video", "Skip ahead thirty seconds.", r"key|seek|media|forward|ahead"), ("youtube_video", "Write a comment that says this goes hard.", r"set Add a comment.*goes hard"),
    ("youtube_video", "Download this video.", r"asks|says|click|go "), ("youtube_video", "What are people saying about it?", r"\bpage \{|says .*(?:beat|bells|insane|repeat)"), ("youtube_video", "Loop this shit.", r"loop|repeat|media|menu"),
    ("spotify", "Play my liked songs.", r"click Play Liked|click Liked"), ("spotify", "Put on something for the gym.", r"click Play Gym|click Gym"), ("spotify", "Next song.", r"next"), ("spotify", "Add this to my liked songs.", r"click Add to Liked"), ("spotify", "Shuffle it.", r"shuffle"), ("spotify", "Play Blinding Lights by The Weeknd.", r"Blinding"), ("spotify", "Show me the lyrics.", r"lyrics"), ("spotify", "What song is this?", r"says .*Nights"),
    ("netflix", "Keep watching Harbor Lights.", r"click Harbor"), ("netflix", "Play that new one, Lantern Road.", r"click Play The Lantern"), ("netflix", "Find me something funny.", r"click (?:Two Left|Office Hours)|comed|says .*(?:Two Left|Office Hours)"), ("netflix", "Open my list.", r"click My List|go \S*my-list"),
    ("twitch", "Follow her.", r"follow"), ("twitch", "Mute the stream.", r"mute"), ("twitch", "Say gg in chat.", r"gg"), ("twitch", "Clip that.", r"clip"), ("twitch", "What game is she playing?", r"says .*valorant"),
    ("x", "Like the Garry Tan post.", r"click 530 Likes"), ("x", "Open the first post.", r"click 25 minutes"), ("x", "Follow Ada Quill.", r"follow"), ("x", "Reply to Garry Tan and say this is so true.", r"click 41 Replies|so true"), ("x", "Post that I just shipped my first app.", r"set Post text.*shipped"), ("x", "Translate Priya's post.", r"\bpage \{|says .*(?:rain|garden|orchard)"), ("x", "Check my DMs.", r"click Direct|go \S*messages"), ("x", "Bookmark that one from Garry.", r"bookmark"), ("x", "Repost Priya's thing.", r"repost"), ("x", "What the hell is he on about?", ANY),
    ("instagram", "Like that picture.", r"click Like"), ("instagram", "Comment on it, say wow what a shot.", r"wow"), ("instagram", "Follow tobiasbakes.", r"follow"), ("instagram", "Open reels.", r"reels"), ("instagram", "Save this pic for me.", r"save"),
    ("reddit", "Open the one about RAM.", r"click (?:Is 32|88)"), ("reddit", "Upvote the first post.", r"click Upvote"), ("reddit", "Sort by top.", r"sort|top"), ("reddit", "Join this sub.", r"join"), ("reddit", "What's everyone talking about on here?", ANY),
    ("amazon", "Sort by cheapest.", r"low to high|price-asc"), ("amazon", "Which one is the best?", r"\bpage \{|results \{|says .*(?:Brightline|Volt)"), ("amazon", "Open the ten foot one.", r"click Brightline"), ("amazon", "Compare the first two for me.", r"\bpage \{|results \{|says .*(?:8\.49|11\.99|Brightline|Volt|foot|ft)"), ("amazon", "Put the cheapest one in my cart.", r"(?:click|asks) .*Cordy"),
    ("amazon_item", "Buy it.", r"asks .*(?:buy|cart|order)|click Add to Cart|ask \| says"), ("amazon_item", "Is this any good?", r"\bpage \{|says .*(?:charge|sturdy|stiff|rating|review|month)"), ("amazon_item", "Get me two of these.", r"set Quantity.*2|asks"), ("orders", "Download my invoice for the lamp.", r"click Invoice|go \S*invoice/1"), ("orders", "Where's my package?", r"click Track|go \S*track|ask \| says"),
    ("gmail", "Open the mail from Dana.", r"click unread, Dana"), ("gmail", "What's new in my inbox?", r"\bpage \{|says .*(?:Dana|dinner|dental)"), ("gmail", "Write an email to Lee and say the budget looks good.", r"click Compose|go \S*compose|budget looks good"), ("gmail", "When's my dentist appointment?", r"says .*(?:January 6|10:30)"), ("gmail", "Find the mail with the budget.", r"click Lee|search|says .*Lee"),
    ("mail", "Reply that seven works and nobody has allergies.", r"allerg"), ("mail", "Star this one.", r"click Not starred"), ("mail", "Archive it.", r"archive"), ("mail", "Summarise this.", r"\bpage \{|says .*(?:Friday|dinner|seven)"), ("mail", "Is there anything I have to do?", r"\bpage \{|says .*(?:allerg|friday|dana|seven)"), ("newsletter", "Unsubscribe from this crap.", r"(?:asks|click) .*unsubscribe"),
    ("whatsapp", "Tell Jo yes, see you tomorrow.", r"tomorrow"), ("whatsapp", "Open the chat with mum.", r"click Mum"), ("whatsapp", "What did Jo say?", r"\bpage \{|says .*(?:photo|sunday|tomorrow)"), ("whatsapp", "Send the climbing crew that I'm in.", r"click Climbing|i.m in"),
    ("google", "Open the first one.", r"click Lupo|says .*Lupo"), ("google", "Which one's open the latest?", r"says .*Slice"), ("google", "Show me pictures.", r"images|udm=2"), ("google", "How's the weather tomorrow?", r"weather|think|look|web"), ("maps", "Take me there.", r"directions|dir"), ("maps", "When do they close?", r"says .*(?:11|eleven)"), ("maps", "What's their number?", r"says .*(?:555|five five five)"),
    ("github", "Download this for me.", r"click (?:OBS|Releases)|release|code"), ("github", "Star it.", r"star"), ("github", "What is this thing?", r"\bpage \{|says .*(?:stream|record)"), ("release", "Download the Windows one.", r"(?:click|asks|go) .*(?:Windows-x64|exe)"),
    ("discord", "Say I'm in for Saturday.", r"in for saturday|i.m in"), ("discord", "Join the lounge.", r"lounge"), ("discord", "Mute me.", r"mute"), ("discord", "What did I miss?", r"\bpage \{|says .*(?:saturday|sam|11|eleven)"),
    ("steam", "Launch Moss Kingdom.", r"Moss"), ("steam", "Play Harbor Drift.", r"click Play|Harbor"), ("steam", "Update Starforge.", r"Starforge|update"),
    ("news", "Get rid of that cookie thing.", r"reject|accept"), ("news", "Open the story about the ferry.", r"click City opens"), ("news", "What's in the news today?", r"\bpage \{|says .*(?:ferry|strike|rent)"), ("article", "Give me the short version.", r"\bpage \{|says .*(?:ferry|boat)"), ("article", "How much is a ticket?", r"\bpage \{|says .*(?:3|three)"), ("article", "Read this to me.", r"read|aloud|says"),
    ("foreign", "What does this say in English?", r"\bpage \{|says .*(?:ferry|boat)"), ("foreign", "Translate this page.", r"translat|says .*(?:ferry|boat)"),
    ("recipe", "What do I need for this?", r"\bpage \{|says .*banana"), ("recipe", "Set a timer for the oven.", r"timer"), ("recipe", "Print this.", r"print|key ctrl\+p"), ("recipe", "Make a shopping list from this in Notepad.", r"notepad|note|flour"),
    ("pdf", "How much is the rent?", r"says .*(?:1,?250|twelve)"), ("pdf", "Can I have a dog?", r"says .*(?:cat|pet|dog)"), ("pdf", "Save this to my PC.", r"download|save|key ctrl\+s"),
    ("pictures", "Download the first picture.", r"click Red panda on|picture|save|download|menu"), ("vlc", "Download it.", r"(?:click|asks|go) .*(?:VLC|exe)"), ("zip7", "Get me the 64 bit one.", r"64-bit x64|x64\.exe"),
    ("files", "Open the lease.", r"lease"), ("files", "Rename the holiday picture to beach.", r"beach"), ("files", "Sort these by size.", r"sort|size"), ("files", "Delete the old setup file.", r"asks .*(?:setup|delete)"), ("files", "Unzip the photos.", r"photos|extract"),
    ("settings", "Turn on night light.", r"night light"), ("settings", "Make it brighter.", r"bright"), ("settings", "Make everything a bit bigger.", r"set Scale = 175|scale"), ("settings", "Turn Bluetooth off.", r"bluetooth"),
    ("excel", "What's the total?", r"says .*(?:1,?715|seventeen)|sum"),         # sorting, sums and charts go through Excel itself, which is not here
    ("word", "Fix the spelling.", r"Tuesday|spell"), ("word", "Make it sound nicer.", r"set|type|doc|write"), ("word", "Make the whole letter bold.", r"bold|key ctrl\+b"),
    ("notepad", "Write me a short poem about rain.", r"(?:set|type|asks|write|doc).*rain|rain"), ("notepad", "Write down buy milk and call the bank.", r"milk"),
    ("article", "Open Spotify.", r"open Spotify"), ("article", "Close this tab.", r"close tab|key ctrl\+w"), ("notepad", "Go to YouTube and play some jazz.", r"youtube|jazz"), ("x", "Find me a good song on YouTube.", r"youtube"),
]


MAY_ASK = re.compile(r"(?i)\b(?:say|tell|send|post|repost|reply|comment|buy|get me|cart|delete|unsubscribe|subscribe|download|rename|join the)\b")      # these may bring a question for his yes; a like, a search or a sort that he asked for may not


def prompt(setup):
    """All that the app tells its planner, with every ability that this setup has."""
    kinds = {}
    for name in parts.addons(host.ADDONS, setup):
        with contextlib.suppress(Exception): kinds[name] = getattr(importlib.import_module(name), host.ADDONS[name])
    return host.instructions(kinds, setup), kinds


def menu(window, path, r, *_, **__):
    window.did.append(f"menu {r['label']}: {' > '.join(map(str, path))}"); window.words += "".join(f"\n{x}: on" for x in path[-1:])
knobs.page_menu = menu


class Mouse:
    """What the mouse does beyond a plain press."""
    DO, real = {"drag", "sketch"}, None
    def serve(self, step, window):
        r = window.rows.get(step.get("at") if isinstance(step.get("at"), int) else step.get("from"), {})
        window.did.append(" ".join(str(x) for x in ("mouse", step.get("act") or "", r.get("label") or json.dumps({k: v for k, v in step.items() if k != "ms"}, ensure_ascii=False)) if x))
        if step.get("act") == "right":
            if not r.get("opens"): raise pc.Trouble("no menu came up there")
            Site.click(window, r); window.did.pop()


class Ability:
    """An ability that the rig does not have: it writes down its step and says that it worked."""
    def __init__(self, kind, did): self.DO, self.did = kind.DO, did
    def serve(self, step, window): self.did.append(f"{step['do']} " + json.dumps({k: v for k, v in step.items() if k not in ("do", "ms")}, ensure_ascii=False))


def one(mind, kinds, page, said, talk=()):
    """One request. Gives what came of it as a line, how long it took, how many answers of the model, and all of its reply."""
    window = PAGES[page]()
    rig = I.Rig(window, [], "hello"); window.did.clear()
    rig.L.hands = rig.L.host.hands = Driver(window); rig.L.brain = mind
    for name, kind in kinds.items():
        if name not in (*rig.L.host.addons, "pointat", "veil") and isinstance(getattr(kind, "DO", None), (set, frozenset, dict, list, tuple)): rig.L.host.addons[name] = Ability(kind, window.did)
    rig.L.host.addons["strokes"] = Mouse()
    def go(url, *_): window.did.append("go " + url); window.moved(url, url); return window
    here = [window]
    def opened(name, *_):
        window.did.append(f"open {name}"); new = PAGES["notepad"]() if "notepad" in str(name).casefold() else window
        new.did = window.did; here[0] = new; return new
    desk = Fake(describe=lambda w: "Open windows:\n" + json.dumps(dict(window=1, app=window.app, title=window.title, current=True), ensure_ascii=False) + '\n{"window":2,"app":"explorer.exe","title":"Downloads"}' + MORE,
                current=lambda: here[0], go=go, tab=lambda *a: window, open=opened, view=lambda *a: here[0], windows=lambda: [], rolling=lambda: False)
    start = time.perf_counter()
    if "playit" in kinds:                       # what plays without the model, see playit_test.py for what becomes of it
        rig.L.talk = list(talk)
        if (step := kinds["playit"](rig.L.host).quick(said, window)) and not step.get("seen"):          # seen: only if it is found on the page, and otherwise the planner goes on
            return f"done | playit {json.dumps({k: v for k, v in step.items() if k != 'do'}, ensure_ascii=False)} | says ", time.perf_counter() - start, 0, dict(status="done", say="")
    try: r = rig.L.run(said, window, 5, desk, [*talk, "user: " + said])
    except Exception as x:
        if "TRACE" in os.environ: raise
        r = dict(status="error", say=repr(x)[:200])
    r = r or dict(status="nothing", say="")
    line = " | ".join([r["status"]] + window.did + [f"asks {w} {i}".strip() for w, i in rig.asked]).replace("\n", " ") + " | says " + str(r.get("say") or "")
    return line, time.perf_counter() - start, r.get("calls", 0), r


def fits(want, line):
    return line.startswith("done | playit ") or bool(re.search(want, line, re.I | re.S))


def kind_of(want, line, said=""):
    """How it went wrong, or "right"."""
    status, told = line.partition(" | ")[0], line.rpartition(" | says ")[2]
    acted = " | says " in line and line.count(" | ") > 1
    excuse = status == "fail" or re.search(r"(?i)\bI(?:['’]m| am)? (?:can(?:['’]t|not)|could(?:n['’]t| not)|(?:not|un)able|don['’]t have)\b", told)
    if status in ("error", "nothing"): return "error"
    if status == "fail": return "cannot"
    if status == "ask" and "ask " not in want: return "asks back"
    if said and " | asks " in line and not MAY_ASK.search(said): return "needless yes"
    if fits(want, line) and not (excuse and not acted): return "right"
    return "cannot" if excuse else "wrong" if acted else "only talks"


def ask(use, times=1, only="", part="1/1", out=None, some=None):
    """some: a file with the requests to put, one to a line."""
    setup = parts.read() if use == "setup" else parts.read(said=dict(brain=json.loads(use) if use.startswith("{") else dict(use=use)))
    at, of = map(int, part.split("/"))
    pages = [p for p in dict.fromkeys(x[0] for x in ASKS)]
    told, kinds = prompt(setup)
    good = total = 0
    for page in pages[at - 1::of]:
        rows = [x for x in ASKS if x[0] == page and only.casefold() in f"{x[0]} {x[1]}".casefold() and (not some or x[1] in Path(some).read_text("utf-8").splitlines())]
        if not rows: continue
        mind = brain.make("brain", told, setup=setup)       # one conversation for each page, as in a call
        try:
            for _, said, want, *talk in rows:
                for n in range(times):
                    for wait in 20, 40, 0:              # the plan takes only so many questions a minute
                        with contextlib.redirect_stdout(io.StringIO()): line, took, calls, r = one(mind, kinds, page, said, *talk)
                        if not (wait and re.search("too much right now|at capacity|rate.?limit", line)): break
                        time.sleep(wait)
                    how = kind_of(want, line, said); good += how == "right"; total += 1
                    print(f"{how:12} {took:5.1f} s {calls} | {page} | {said} | {line[:260]}", flush=True)
                    if out: open(out, "a", encoding="utf-8").write(json.dumps(dict(page=page, said=said, how=how, took=round(took, 2), calls=calls, line=line), ensure_ascii=False) + "\n")
        finally: mind.close()
    print(f"{good}/{total} as a person would want it, with {use}", flush=True)
    return good >= NEED * total


class Silent(I.Brain):
    def close(self): pass


def dry():
    """Without a model: the page does what a press asks of it, and an excuse never counts as done."""
    ok = []
    def check(name, good): ok.append(bool(good)); print("PASS" if good else "FAIL", name, flush=True)
    for name, make in PAGES.items():
        page = make(); check(f"{name} reads", page.describe() and page.rows)
    mind = Silent([dict(do="click", id=7), dict(do="done", say="It plays.", expect=[dict(address="/watch")])])
    line, *_ = one(mind, {}, "youtube_results", "Yeah, play that shit.")
    check("a press on the title plays it: " + line[:120], kind_of(ASKS[0][2], line) == "right")
    for step in dict(do="fail", say="I can't play Turban from YouTube, but I can if you upload it."), dict(do="answer", say="I can't start playback from YouTube, but YEAT - Turban is the first result."):
        class Refuses(Silent):
            def ask(self, *a, **k): self.steps = [step]; self.long = 10 ** 9; on = a[1] if len(a) > 1 else k["on_text"]; on(json.dumps(step) + "\n")
        line, *_ = one(Refuses([]), {}, "youtube_results", "Yeah, play that shit.")
        check(f"an excuse ({step['do']}) is told apart: " + line[:120], kind_of(ASKS[0][2], line) == "cannot")
    files = System.__new__(System); files.host, files.found, files.every, files.fresh = Fake(addons={}, said="", order=""), [__file__], [__file__], time.time(); files.kept, files.newer = dict(done=[], layouts={}), lambda: None; files.which = lambda kind: 0
    first = lambda said: files.quick(said, PAGES["google"]())
    check("a download a moment ago is not the first one of a page", first("open the first one") is None and first("play the first one") is None)
    check("and stays what open it means", first("open it") == dict(do="sys", act="file", n=1, how="open"))
    files.clip, files.whole = Fake(now=("", 0)), lambda: files.found
    check("one file is not told of as a numbered list", files.around().endswith('(n 1): "everyday_real_test.py"') and "Found files" not in files.around()); files.found = files.every = [__file__, I.__file__]
    check("two are", files.around().startswith('Found files: 1. "everyday_real_test.py"; 2. '))
    check("the first one of two files that he was told of", first("open the first one") == dict(do="sys", act="file", n=1, how="open"))
    for n, word in enumerate(("first", "second"), 1):
        check(f"open the {word} file selects by number", first(f"open the {word} file") == dict(do="sys", act="file", n=n, how="open"))
    check("a name with two possible files stays ambiguous", first("open the invoice file") is None)
    check(f"{len(ASKS)} requests on known pages", len(ASKS) >= 120 and all(x[0] in PAGES and re.compile(x[2]) for x in ASKS))
    print(f"{sum(ok)}/{len(ok)}")
    return all(ok)


if __name__ == "__main__":
    given = sys.argv[1:]
    good = ask(given[1], int((given[2:] or [1])[0]), *(given[3:7])) if given[:1] == ["ask"] else dry()
    sys.stdout.flush(); os._exit(not good)
