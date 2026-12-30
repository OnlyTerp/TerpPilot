"""A hundred made-up busy pages for lab/rightthing_test.py: side lists, recommendations, adverts, sticky bars, two lists, cards with several links, tables, endless feeds, boxes over the page,
icons without a name, names that stand there twice. Twenty kinds, each built in five ways.

Every page says beforehand which thing each sentence means. What can be meant carries data-k in its HTML, a picture and a title of one thing the same one; a sentence has the k of all that is right.
An empty set means that nobody can know: then the only right answer is to press nothing by itself.

    python lab/rightthing_pages.py OUT        writes the pages and wants.json
"""
import html
import json
import random
import sys
from pathlib import Path

NOUNS = "Harbor Lantern Copper Willow Falcon Marble Thunder Saffron Glacier Velvet Orchard Comet Pepper Juniper Anchor Meadow Cobalt Ember Prairie Drift Walnut Aurora Canyon Clover Pixel Raven Tundra Maple Quartz Breeze".split()
VERBS = "Building Repairing Painting Tasting Exploring Restoring Racing Folding Growing Mapping Baking Tuning Hiking Filming Sorting Cleaning".split()
WHAT = "an old wooden boat|the longest night train|a tiny kitchen garden|my first synthesizer|three cheap keyboards|a storm over the coast|the quiet part of town|a broken arcade cabinet|the oldest bridge here|a hundred paper cranes|one pan dinners for a week|the new trail map|an abandoned lighthouse|a desk from scrap wood|the fastest loop in the park|a radio from 1962".split("|")
PEOPLE = "Maya Okafor|Theo Lindqvist|Priya Raman|Jonas Weber|Lucia Ferri|Sam Whitlock|Aiko Mori|Dana Kowalski|Omar Haddad|Nina Petrov|Leo Marsh|Ines Duarte".split("|")
e = html.escape
STYLE = """*{box-sizing:border-box}body{margin:0;font:15px Arial;color:#222;background:#fff}a{color:#1a4f8b;text-decoration:none}h1{font-size:24px;margin:8px 0}h2{font-size:18px;margin:8px 0}h3{font-size:16px;margin:4px 0}
.top{display:flex;gap:18px;padding:10px 16px;border-bottom:1px solid #ddd;align-items:center}.row{display:flex;gap:18px;align-items:flex-start;padding:10px 16px}.side{width:200px;flex:none;font-size:14px}.wide{width:300px;flex:none}.main{flex:1;min-width:0}
.pic{display:block;background:#cdd6df;height:90px;width:160px}.grid{display:flex;flex-wrap:wrap;gap:16px}.grid>*{width:220px}.card{padding:6px 0}.meta{color:#666;font-size:13px}ul{list-style:none;margin:0;padding:0}td,th{padding:6px 10px;text-align:left;border-bottom:1px solid #eee}
button{font:14px Arial;padding:6px 12px;border:1px solid #aaa;border-radius:4px;background:#f3f3f3;color:#222}.foot{padding:20px;border-top:1px solid #ddd;display:flex;gap:16px;font-size:13px}.stick{position:sticky;top:0;background:#fff;z-index:3}
.over{position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:9;display:flex;align-items:center;justify-content:center}.box{background:#fff;padding:24px;width:460px;position:relative}.corner{position:absolute;right:8px;top:8px}"""


class Page:
    def __init__(self, kind, way, site, path, title):
        self.name, self.kind, self.way, self.url, self.title, self.r = f"{kind}-{way}", kind, way, f"http://{site}/{path}", title, random.Random(f"{kind}{way}")
        self.site, self.body, self.wants, self.n = site, "", [], 0
        self.nouns, self.whats = self.r.sample(NOUNS, len(NOUNS)), self.r.sample(WHAT, len(WHAT))

    def say(self, words, *keys):
        self.wants.append((words, sorted({str(getattr(k, "k", k)) for k in keys})))

    def name_(self):
        self.n += 1
        return f"{self.r.choice(VERBS)} {self.whats[self.n % len(self.whats)]} with {self.nouns[self.n % len(self.nouns)]}"

    def person(self):
        return self.r.choice(PEOPLE)

    def html(self):
        return f"<!doctype html><html lang=en><meta charset=utf-8><title>{e(self.title)}</title><style>{STYLE}</style><body>{self.body}</body></html>"


class T(dict):
    """One thing in a list."""
    __getattr__ = dict.get


def things(p, n, path, tag="m", **more):
    """n things with a price, views, an age and so on, no two the same. path: how their addresses look."""
    r, out = p.r, []
    views = r.sample([1200, 3400, 8800, 15000, 27000, 41000, 96000, 210000, 480000, 730000, 1300000, 2600000, 5100000, 8900000], n)
    ages = r.sample([4, 12, 35, 50, 2 * 60, 5 * 60, 9 * 60, 26 * 60, 3 * 1440, 6 * 1440, 13 * 1440, 40 * 1440, 95 * 1440, 400 * 1440], n)
    prices = r.sample([4.99, 7.5, 12.25, 14.0, 18.99, 23.4, 29.0, 34.95, 47.5, 59.99, 74.0, 89.9, 120.0, 249.0], n)
    lengths = r.sample([95, 187, 245, 312, 468, 611, 754, 902, 1244, 1620, 2215, 3000, 3725, 5410], n)
    for i in range(n):
        t = T(k=f"{tag}{i}", title=p.name_(), views=views[i], age=ages[i], price=prices[i], long=lengths[i], by=p.person(), stars=round(r.uniform(3.1, 4.9), 1), votes=r.randint(11, 9000), **more)
        t["href"] = path.format(n=r.randint(10000, 99999), slug=t.title.lower().replace(" ", "-"), i=i)
        out.append(t)
    return out


def count(n):
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n // 1000}K" if n >= 10000 else f"{n / 1000:.1f}K" if n >= 1000 else str(n)


def ago(m):
    n, w = (m, "minute") if m < 60 else (m // 60, "hour") if m < 1440 else (m // 1440, "day") if m < 30 * 1440 else (m // (30 * 1440), "month") if m < 365 * 1440 else (m // (365 * 1440), "year")
    return f"{n} {w}{'s' * (n != 1)} ago"


def clock(s):
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


money = lambda x: f"${x:,.2f}"
link = lambda t, inner, **a: f'<a href="{t.href}" data-k="{t.k}"' + "".join(f' {k.replace("_", "-")}="{e(v)}"' for k, v in a.items()) + f">{inner}</a>"
least = lambda some, key: min(some, key=lambda t: t[key])
most = lambda some, key: max(some, key=lambda t: t[key])


def menu(p, words, cls="side", head=""):
    return f'<nav class={cls}>{f"<h3>{head}</h3>" if head else ""}<ul>' + "".join(f'<li><a href="/{w.lower().replace(" ", "-")}" data-k="nav:{w}">{w}</a></li>' for w in words) + "</ul></nav>"


def top(p, extra="", stick=False):
    brand = p.site.split(".")[0].title()
    return f'<header class="top{" stick" if stick else ""}"><a href="/">{brand}</a><input aria-label="Search {brand}" size=30><button data-k="go">Search</button>{extra}<a href="/login">Sign in</a></header>'


def foot(p):
    return '<footer class=foot><a href="/about">About</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a><a href="/help">Help center</a><a href="/jobs">Careers</a></footer>'


def advert(p, words="Sponsored", n=0):
    return f'<div class=card><span class=meta>{words}</span><h3><a href="https://ads.example/aclk?x={n}" data-k="ad{n}">{p.name_()} for less this week</a></h3><p class=meta>Shop the winter sale at Bargainly</p></div>'


# ---- the kinds ------------------------------------------------------------------------
def videos(p):
    """Results on a site for films, with chips, a menu, an advert first and a shelf of shorts."""
    v, shorts = things(p, 8, "/play/{n}"), things(p, 5, "/clips/{n}", "s")
    def card(t):
        by, meta = f'<a href="/@{t.by.lower().replace(" ", "")}" data-k="by:{t.k}">{t.by}</a>', f"<span>{count(t.views)} views</span> <span>{ago(t.age)}</span>"
        if p.way == 0: return f'<div class=card style="display:flex;gap:12px">{link(t, f"<span class=pic></span><span>{clock(t.long)}</span>")}<div>{link(t, f"<h3>{t.title}</h3>")}<div class=meta>{meta}</div>{by}<button aria-label="Action menu">&#8942;</button></div></div>'
        if p.way == 1: return f'<li class=card>{link(t, f"<img class=pic><b>{t.title}</b><div class=meta>{t.by} &middot; {count(t.views)} views &middot; {ago(t.age)} &middot; {clock(t.long)}</div>")}</li>'
        if p.way == 2: return f'<article class=card><h3>{link(t, t.title)}</h3><div class=meta>{by} {meta} {clock(t.long)}</div><button>Watch later</button> <button>Share</button></article>'
        if p.way == 3: return f'<div class=card>{link(t, "<span class=pic></span>", aria_label=t.title)}<div class=meta>{clock(t.long)}</div>{link(t, t.title)}<div class=meta>{by}<br>{meta}</div></div>'
        return f'<div class=card>{by}<div>{link(t, t.title)}</div><div class=meta>{meta} {clock(t.long)}</div></div>'
    shelf = "<h2>Shorts</h2><div style='display:flex;gap:10px'>" + "".join(f'<div style="width:130px">{link(s, s.title[:34])}<div class=meta>{count(s.views * 3)} views</div></div>' for s in shorts) + "</div>"
    cards = [card(t) for t in v]
    cards.insert(2 if p.way != 4 else 5, f"<li>{shelf}</li>" if p.way == 1 else shelf)
    cards.insert(0, advert(p, "Sponsored" if p.way % 2 else "Ad"))
    body = f"<ul>{''.join(cards)}</ul>" if p.way == 1 else f"<div class=grid>{''.join(cards)}</div>" if p.way == 3 else "".join(cards)
    chips = "".join(f'<button>{w}</button>' for w in ("All", "Shorts", "Recently uploaded", "Live"))
    p.body = top(p, stick=True) + f'<div class=row>{menu(p, ["Home", "Shorts", "Subscriptions", "History", "Playlists", "Your videos", "Watch later", "Liked videos"])}<div class=main>{chips}{body}</div></div>'
    p.say("play the first one", v[0]); p.say("open the second video", v[1]); p.say("play the most watched one", most(v, "views")); p.say("open the newest video", least(v, "age")); p.say("play the shortest one", least(v, "long"))
    if p.way in (0, 2, 3, 4): p.say(f"open the channel under {v[2].title}" if p.way in (0, 2, 3) else f"open the link above {v[2].title}", f"by:{v[2].k}")


def watch(p):
    """One film that is open, with what comes next at its side and comments below."""
    v, com = things(p, 8, "/play/{n}"), things(p, 4, "/u/{n}", "c")
    item = (lambda t: f'<div class=card>{link(t, t.title)}<div class=meta><a href="/c/{t.k}" data-k="by:{t.k}">{t.by}</a><br>{count(t.views)} views {ago(t.age)}</div></div>') if p.way % 2 else \
           (lambda t: f'<li class=card>{link(t, f"<span class=pic style=height:60px></span>{t.title}<div class=meta>{t.by}</div><div class=meta>{count(t.views)} views &middot; {ago(t.age)}</div>")}</li>')
    side = f'<aside class=wide>{advert(p, "Ad") if p.way > 1 else ""}<h2>Up next</h2><ul>{"".join(map(item, v))}</ul></aside>'
    main = (f'<div class=main><div style="background:#111;height:330px;color:#fff"><button aria-label="Play" data-k="play">&#9654;</button><button aria-label="Mute">&#128266;</button><button aria-label="Full screen">&#9974;</button></div><h1>{p.name_()}</h1>'
            f'<a href="/c/own" data-k="owner">{p.person()}</a> <button style="background:#c00;color:#fff" data-k="sub">Subscribe</button> <button data-k="like">Like</button> <button>Share</button><p>Filmed over two weekends. Music by <a href="/m/1">Drift Hall</a>.</p><h2>212 comments</h2>'
            + "".join(f'<div class=card>{link(t, t.by)} <span class=meta>{ago(t.age)}</span><p>{p.name_()}, that was lovely.</p><button>Like</button><button>Reply</button></div>' for t in com) + "</div>")
    p.body = top(p) + f"<div class=row>{main + side if p.way != 3 else side + main}</div>"
    p.say(f"open the second one in the {'right' if p.way != 3 else 'left'} list", v[1]); p.say("play the most watched one", most(v, "views")); p.say("open the newest one", least(v, "age")); p.say("click the red button", "sub"); p.say("click the button next to Like", "sub", "share")
    p.wants[-1] = ("click the button left of Like", ["sub"])


def shop(p):
    """A shop's results as a grid: filters, adverts among them, and at the end what others bought."""
    v, more = things(p, 9, "/item/{slug}/{n}"), things(p, 4, "/item/{slug}/{n}", "o")
    cheap, dear = least(v, "price"), most(v, "price")
    for t in more: t["price"] = round(cheap.price / 2 + p.r.random(), 2)
    def card(t, ad=False):
        tag = "<span class=meta>Sponsored</span>" if ad else ""
        price = f"<b>{money(t.price)}</b>" + (f' <s>{money(t.price * 1.4)}</s>' if t.k in ("m1", "m4") else "")
        rate = f"<span class=meta>{t.stars} out of 5 stars ({t.votes})</span>"
        if p.way in (0, 3): return f'<div class=card>{tag}{link(t, "<span class=pic></span>")}<h3>{link(t, t.title)}</h3>{rate}<div>{price}</div><button data-k="buy:{t.k}">Add to cart</button></div>'
        if p.way == 1: return f'<li class=card>{link(t, f"<span class=pic></span>{tag}<div>{t.title}</div><div>{price}</div>{rate}")}</li>'
        if p.way == 2: return f'<div class=card>{tag}{price}<div>{link(t, t.title)}</div>{rate}<button aria-label="Save">&#9825;</button></div>'
        return f'<article class=card>{link(t, "<span class=pic></span>", aria_label=t.title)}{tag}<div>{link(t, t.title)}</div><a href="{t.href}#reviews" data-k="rev:{t.k}">{t.votes} ratings</a><div>{price}</div></article>'
    ads = things(p, 2, "/sspa/click?url=/item/{n}", "ad")
    for t in ads: t["price"] = round(dear.price * .8 + p.r.random() * 5, 2)
    cards = [card(t, True) for t in ads[:1 + p.way % 2]] + [card(t) for t in v]
    grid = f"<ul class=grid>{''.join(cards)}</ul>" if p.way == 1 else f"<div class=grid>{''.join(cards)}</div>"
    filters = '<nav class=side><h3>Price</h3><a href="?p=1">Under $25</a><br><a href="?p=2">$25 to $50</a><br><a href="?p=3">$50 and up</a><h3>Rating</h3><a href="?r=4">4 stars and up</a><h3>Brand</h3><label><input type=checkbox>Norrby</label><br><label><input type=checkbox>Quill</label></nav>'
    p.body = top(p, '<a href="/cart">Cart (2)</a>', True) + f'<div class=row>{filters}<div class=main><h1>Results for "gift"</h1><select aria-label="Sort by"><option>Featured<option>Price</select>{grid}<h2>Customers also bought</h2><div class=grid>{"".join(map(card, more))}</div></div></div>' + foot(p)
    p.say("open the first one", v[0]); p.say("open the cheapest one", cheap); p.say("open the most expensive one", dear); p.say("open the third one", v[2]); p.say("open the best rated one", *[t for t in v if t.stars == most(v, "stars").stars])
    if p.way in (0, 3): p.say(f"click add to cart under {v[3].title}", f"buy:{v[3].k}")


def goods(p):
    """Second-hand things below each other, what he looked at before at the left, and offers at the right."""
    v, seen = things(p, 8, "/ad/{n}/{slug}"), things(p, 5, "/ad/{n}/{slug}", "l")
    def row(t):
        a = f"<b>{money(t.price)}</b>", f"<span class=meta>{ago(t.age)} &middot; {p.r.choice(['Austin', 'Leeds', 'Kiel', 'Porto'])}</span>"
        if p.way == 0: return f'<li class=card style="border-bottom:1px solid #ddd">{link(t, t.title)}<br>{a[0]} {a[1]} <button data-k="save:{t.k}">Save</button></li>'
        if p.way == 1: return f'<div class=card>{link(t, f"<div><h3>{t.title}</h3><p>{a[0]}</p>{a[1]}</div>")}</div>'
        if p.way == 2: return f'<tr><td>{link(t, "<span class=pic style=height:50px;width:80px></span>")}</td><td>{link(t, t.title)}<br>{a[1]}</td><td>{a[0]}</td><td><button data-k="save:{t.k}">Save</button></td></tr>'
        if p.way == 3: return f'<div class=card style="display:flex;gap:10px"><span class=pic></span><div>{a[0]}<h3>{link(t, t.title)}</h3>{a[1]}<br><a href="/seller/{t.k}" data-k="by:{t.k}">{t.by}</a> <a href="/chat/{t.k}" data-k="chat:{t.k}">Message</a></div></div>'
        return f'<article class=card><span class=meta>{ago(t.age)}</span><h2>{link(t, t.title)}</h2><p>Hardly used, from a home without pets. Pick up only.</p>{a[0]}</article>'
    main = "".join(map(row, v))
    main = f"<ul>{main}</ul>" if p.way == 0 else f"<table>{main}</table>" if p.way == 2 else main
    left = '<div class=side><h3>Recently viewed</h3>' + "".join(f'<div class=card>{link(t, t.title)}<br>{money(t.price)}</div>' for t in seen) + "</div>"
    p.body = top(p) + f"<div class=row>{left}<div class=main><h1>Bikes and more near you</h1>{main}</div><div class=side>{advert(p, 'Advertisement', 1)}{advert(p, 'Advertisement', 2)}</div></div>" + foot(p)
    p.say("open the first one", v[0]); p.say("open the cheapest one", least(v, "price")); p.say("open the newest one", least(v, "age")); p.say("open the second one in the left list", seen[1])
    if p.way in (0, 2): p.say(f"click save next to {v[2].title}", f"save:{v[2].k}")
    if p.way == 3: p.say(f"click message under {v[4].title}", f"chat:{v[4].k}")


def news(p):
    """A front page: one big story, smaller ones, and what is read most at the side."""
    v, read, brief = things(p, 9, "/world/{slug}-{n}"), things(p, 5, "/world/{slug}-{n}", "r"), things(p, 4, "/video/{slug}-{n}", "b")
    lead = f'<article>{link(v[0], "<span class=pic style=height:220px;width:100%></span>") if p.way % 2 == 0 else ""}<h1>{link(v[0], v[0].title)}</h1><p>What we know so far, and what comes next, from our reporters on the ground.</p><span class=meta>{ago(v[0].age)}</span></article>'
    def card(t):
        if p.way in (0, 4): return f'<article class=card><h3>{link(t, t.title)}</h3><span class=meta>{ago(t.age)} | <a href="/tag/{t.k}">Science</a></span></article>'
        if p.way == 1: return f'<div class=card>{link(t, f"<span class=pic></span><h2>{t.title}</h2><p class=meta>{ago(t.age)}</p>")}</div>'
        if p.way == 2: return f'<li class=card>{link(t, t.title)} <span class=meta>{ago(t.age)}</span></li>'
        return f'<div class=card><a href="/tag/{t.k}">Politics</a><h3>{link(t, t.title)}</h3><p>By <a href="/by/{t.k}">{t.by}</a>, {ago(t.age)}</p></div>'
    rest = "".join(map(card, v[1:]))
    rest = f"<ul>{rest}</ul>" if p.way == 2 else f"<div class=grid>{rest}</div>"
    side = '<aside class=wide><h2>Most read</h2><ol>' + "".join(f"<li>{link(t, t.title)}</li>" for t in read) + "</ol><h2>Watch</h2>" + "".join(f'<div class=card>{link(t, t.title)}</div>' for t in brief) + "</aside>"
    p.body = top(p) + '<div class=top>' + "".join(f'<a href="/{w}" data-k="nav:{w}">{w.title()}</a>' for w in ("world", "sport", "business", "science", "culture", "weather")) + f'</div><div class=row><main class=main>{lead}{rest}</main>{side}</div>' + foot(p)
    p.say("open the first story", v[0]); p.say("open the second story", v[1]); p.say("open the newest story", least(v, "age")); p.say("open the first one under most read", read[0]); p.say("open the third one in the right list", read[2]); p.say("open the first article", v[0])


def forum(p):
    """Headlines with points, a name and comments in small letters below."""
    v = things(p, 10, "https://blog{i}.example/{slug}") if p.way != 4 else things(p, 10, "/t/{slug}/{n}")
    points = p.r.sample(range(12, 900), 10); notes = p.r.sample(range(3, 600), 10)
    out = []
    for i, t in enumerate(v):
        t["points"], t["notes"] = points[i], notes[i]
        small = f'{t.points} points by <a href="/user/{t.k}" data-k="by:{t.k}">{t.by.split()[0].lower()}</a> {ago(t.age)} | <a href="/hide/{t.k}">hide</a> | <a href="/item?id={t.k}" data-k="com:{t.k}">{t.notes} comments</a>'
        if p.way == 0: out.append(f'<tr><td>{i + 1}.</td><td><button aria-label="upvote">&#9650;</button></td><td>{link(t, t.title)} <span class=meta>(blog{i}.example)</span></td></tr><tr><td colspan=2></td><td class=meta>{small}</td></tr>')
        elif p.way == 1: out.append(f'<li class=card>{link(t, t.title)}<div class=meta>{small}</div></li>')
        elif p.way == 2: out.append(f'<div class=card><div style="float:left;width:50px">{t.points}<br><button aria-label="upvote">+</button></div><div>{link(t, f"<b>{t.title}</b>")}<br><span class=meta>{small}</span></div></div>')
        elif p.way == 3: out.append(f'<div class=card><span class=meta><a href="/user/{t.k}" data-k="by:{t.k}">{t.by}</a> &middot; {ago(t.age)}</span><h3>{link(t, t.title)}</h3><button>&#9650;</button> {t.points} <a href="/item?id={t.k}" data-k="com:{t.k}">{t.notes} comments</a> <button>Share</button></div>')
        else: out.append(f'<tr><td>{link(t, t.title)}<br><a href="/c/tips">Tips</a></td><td>{t.notes} comments</td><td>{t.points} points</td><td>{ago(t.age)}</td></tr>')
    main = "".join(out)
    main = f"<table>{main}</table>" if p.way in (0, 4) else f"<ol>{main}</ol>" if p.way == 1 else main
    promo = advert(p, "Promoted") if p.way == 3 else ""
    side = menu(p, ["Rules", "Moderators", "Similar places", "Create a post"], "side", "About this place") if p.way > 1 else ""
    p.body = top(p, '<a href="/new">new</a><a href="/ask">ask</a><a href="/show">show</a>') + f"<div class=row><div class=main>{promo}{main}</div>{side}</div>" + foot(p)
    p.say("open the first story", v[0]); p.say("open the second one", v[1]); p.say("open the newest one", least(v, "age")); p.say("open the fourth one", v[3])
    if p.way != 4: p.say("open the comments of the second one", f"com:{v[1].k}"); p.say(f"open the comments under {v[4].title}", f"com:{v[4].k}")


def feed(p):
    """An endless feed: every post has a name, a time, a picture and many buttons, and people to follow stand between them."""
    v = things(p, 7, "/{slug}/status/{n}")
    def post(t):
        acts = "".join(f'<button aria-label="{w}" data-k="{w[:3].lower()}:{t.k}">{s}</button>' for w, s in (("Reply", "&#128172;"), ("Repost", "&#8635;"), ("Like", "&#9825;")))
        who = f'<a href="/u/{t.k}" data-k="by:{t.k}">{t.by}</a>'
        if p.way in (0, 3): return f'<article class=card style="border-bottom:1px solid #ddd">{who} <a href="{t.href}" data-k="{t.k}">{ago(t.age)}</a><p>{t.title}</p><div>{acts} <span class=meta>{count(t.views)} views</span></div></article>'
        if p.way == 1: return f'<div class=card>{who}<span class=meta> {ago(t.age)}</span><h3>{link(t, t.title)}</h3><p>{p.name_()}. More of it tomorrow.</p>{acts}</div>'
        if p.way == 2: return f'<li class=card>{link(t, f"<h3>{t.title}</h3><span class=meta>{t.by}, {ago(t.age)}, {count(t.views)} views</span>")}{acts}</li>'
        return f'<article class=card><h2>{link(t, t.title)}</h2><span class=pic></span><p class=meta>{who} &middot; {ago(t.age)} &middot; {count(t.views)} views</p>{acts}</article>'
    out = [post(t) for t in v]
    out.insert(1, '<div class=card><b>Who to follow</b>' + "".join(f'<div><a href="/u/x{i}">{x}</a> <button data-k="fol:{i}">Follow</button></div>' for i, x in enumerate(PEOPLE[:3])) + "</div>")
    out.insert(0 if p.way % 2 else 3, advert(p, "Promoted"))
    trends = '<aside class=wide><h2>What is happening</h2>' + "".join(f'<div class=card><a href="/topic/{w.lower()}" data-k="tr:{i}">{w} festival</a><div class=meta>{12 + i}K posts</div></div>' for i, w in enumerate(p.nouns[20:25])) + "</aside>"
    p.body = f'<div class=row>{menu(p, ["Home", "Explore", "Notifications", "Messages", "Bookmarks", "Profile"])}<main class=main style="max-width:600px"><div class=stick><button>For you</button><button>Following</button></div>{"".join(out)}</main>{trends}</div>'
    p.say("open the first post", v[0]); p.say("open the second post", v[1]); p.say("open the newest one", least(v, "age")); p.say("open the second one on the right", "tr:1"); p.say("open the top one in the right list", "tr:0")
    if p.way in (1, 2, 4): p.say(f"like the post {v[2].title}", f"lik:{v[2].k}"); p.wants[-1] = (f"click like under {v[2].title}", [f"lik:{v[2].k}"])


def trips(p):
    """Flights: a sort bar on top, one line each with times, stops and a price, and a hotel offer."""
    v = things(p, 8, "/book/{n}")
    hours = p.r.sample(range(75, 900, 7), 8)
    out = []
    for i, t in enumerate(v):
        t["mins"], t["price"] = hours[i], round(t.price * 6 + 60)
        at = f"{6 + i}:{10 + i} AM - {(6 + i + t.mins // 60) % 12 + 1}:45 PM"
        info = f"<span>{at}</span> <span>{['Nordwind', 'Aer Lumen', 'Pacifica', 'Transalta'][i % 4]}</span> <span>{t.mins // 60}h {t.mins % 60}m</span> <span>{['nonstop', '1 stop', '2 stops'][i % 3]}</span>"
        if p.way in (0, 3): out.append(f'<li class=card style="border:1px solid #ddd;padding:10px;margin:6px 0">{info} <b>${t.price}</b> {link(t, "Select", aria_label=f"Select the flight at {at}")}</li>')
        elif p.way == 1: out.append(f'<li class=card>{link(t, f"{info} <b>${t.price}</b>")}</li>')
        elif p.way == 2: out.append(f'<tr><td>{info}</td><td>${t.price}</td><td><button data-k="{t.k}">Book</button></td></tr>')
        else: out.append(f'<div class=card style="display:flex;gap:20px"><div>{info}</div><div>${t.price}</div><div>{link(t, "View deal")}</div></div>')
    main = "".join(out)
    main = f"<ul>{main}</ul>" if p.way in (0, 1, 3) else f"<table>{main}</table>" if p.way == 2 else main
    tabs = "".join(f"<button>{w}</button>" for w in ("Best $129", "Cheapest $99", "Quickest $310"))
    p.body = top(p) + f'<div class=row><nav class=side><h3>Stops</h3><label><input type=checkbox>Nonstop</label><h3>Airlines</h3><label><input type=checkbox>Nordwind</label></nav><div class=main>{tabs}{main}</div><div class=wide><h2>Hotels in Lisbon</h2><a href="/h/1">Casa Azul</a> $64 a night<br><a href="/h/2">Rio Lodge</a> $81 a night</div></div>'
    p.say("open the cheapest flight", least(v, "price")); p.say("open the first one", v[0]); p.say("open the quickest one", least(v, "mins")); p.say("open the second flight", v[1])


def mail(p):
    """A mailbox on the web: folders at the left, letters with a tick box and a star each."""
    v = things(p, 9, "/box/{n}")
    v.sort(key=lambda t: t.age)
    out = []
    for i, t in enumerate(v):
        tick, star = f'<input type=checkbox aria-label="Select, {t.by}">', f'<button aria-label="Not starred" data-k="star:{t.k}">&#9734;</button>'
        if p.way == 0: out.append(f"<tr><td>{tick}</td><td>{star}</td><td>{t.by}</td><td>{link(t, t.title)}</td><td>{ago(t.age)}</td></tr>")
        elif p.way == 1: out.append(f'<li class=card>{tick}{star}{link(t, f"<b>{t.by}</b> {t.title} <span class=meta>{ago(t.age)}</span>")}</li>')
        elif p.way == 2: out.append(f'<div class=card role=option tabindex=0 aria-label="{t.by}, {t.title}, {ago(t.age)}" data-k="{t.k}"><b>{t.by}</b><div>{t.title}</div><span class=meta>{ago(t.age)}</span></div>')
        elif p.way == 3: out.append(f'<div class=card style="display:flex;gap:8px">{tick}<div>{link(t, t.by)}<br>{link(t, t.title)}</div><span class=meta>{ago(t.age)}</span><button aria-label="Delete" data-k="del:{t.k}">&#128465;</button></div>')
        else: out.append(f'<tr role=row tabindex=0 data-k="{t.k}"><td>{star}</td><td>{t.by}</td><td>{link(t, t.title)}</td><td>{ago(t.age)}</td></tr>')
    main = "".join(out)
    main = f"<table>{main}</table>" if p.way in (0, 4) else f"<ul>{main}</ul>" if p.way == 1 else f"<div role=listbox aria-label=Messages>{main}</div>" if p.way == 2 else main
    p.body = top(p) + f'<div class=row>{menu(p, ["Compose", "Inbox", "Starred", "Snoozed", "Sent", "Drafts", "Spam", "Bin"])}<main class=main><button>Archive</button><button>Report spam</button><button>Delete</button>{main}</main></div>'
    p.say("open the first one", v[0]); p.say("open the second mail", v[1]); p.say("open the newest one", v[0]); p.say("open the oldest one", v[-1]); p.say("open the third one in the left list", "nav:Starred")


def files(p):
    """Downloads: versions with dates and sizes, a big button for the usual one, and older ones apart."""
    v = things(p, 7, "/get/build-{n}.html"); v.sort(key=lambda t: t.age) if p.way % 2 else None
    for i, t in enumerate(v): t["title"], t["size"] = f"Lumen {p.r.randint(2, 9)}.{i}.{p.r.randint(0, 20)}", p.r.randint(11, 900) + i / 10
    day = lambda t: f"2026-{12 - min(11, t.age // (30 * 1440)):02}-{28 - (t.age // 1440) % 28:02}"
    seen = {}
    for t in v: t["day"] = day(t); seen.setdefault(t.day, t)
    row = lambda t: (f"<tr><td>{link(t, t.title)}</td><td>{ago(t.age)}</td><td>{t.size} MB</td><td><a href='/notes/{t.k}' data-k='notes:{t.k}'>Notes</a></td></tr>" if p.way in (0, 1) else
                     f"<li class=card>{link(t, t.title)} <span class=meta>released {ago(t.age)}, {t.size} MB</span></li>" if p.way == 2 else
                     f"<div class=card><h2>{link(t, t.title)}</h2><span class=meta>{ago(t.age)}</span><p>Fixes and small changes.</p><a href='/notes/{t.k}' data-k='notes:{t.k}'>Release notes</a> <span>{t.size} MB</span></div>")
    main = "".join(map(row, v))
    main = f"<table><tr><th>Version<th>Released<th>Size<th>More</tr>{main}</table>" if p.way in (0, 1) else f"<ul>{main}</ul>" if p.way == 2 else main
    p.body = top(p) + f'<div class=row>{menu(p, ["Features", "Download", "Docs", "Community", "Blog"])}<div class=main><h1>Download Lumen</h1><button style="background:#1668dc;color:#fff" data-k="big">Get Lumen</button> <button style="background:#2da44e;color:#fff" data-k="code">Code</button><h2>All versions</h2>{main}</div></div>' + foot(p)
    p.say("open the newest version", least(v, "age")); p.say("open the oldest one", most(v, "age")); p.say("click the blue button", "big"); p.say("click the green button", "code"); p.say("open the second one", v[1])
    if p.way in (0, 1): p.say(f"open the notes next to {v[3].title}", f"notes:{v[3].k}")


def jobs(p):
    """Jobs at the left, the one that is open at the right, with others like it below it."""
    v, like = things(p, 8, "/jobs/view/{n}"), things(p, 4, "/jobs/view/{n}", "s")
    pay = p.r.sample(range(38, 190, 3), 8)
    out = []
    for i, t in enumerate(v):
        t["pay"] = pay[i]
        t["title"] = p.r.choice(["Senior", "Junior", "Night", "Lead", "Part-time"]) + " " + ["Carpenter", "Data Analyst", "Nurse", "Barista", "Welder", "Copy Editor", "Gardener", "Pilot"][i]
        info = f"{t.by.split()[1]} and Sons<br><span class=meta>${t.pay},000 a year</span> <span class=meta>{ago(t.age)}</span>"
        out.append({0: f"<li class=card>{link(t, t.title)}<div>{info}</div><button aria-label='Save this job'>&#9825;</button></li>", 1: f"<li class=card>{link(t, f'<b>{t.title}</b><div>{info}</div>')}</li>",
                    2: f"<div class=card><h3>{link(t, t.title)}</h3>{info}</div>", 3: f'<div class=card role=button tabindex=0 data-k="{t.k}"><b>{t.title}</b><div>{info}</div></div>', 4: f"<article class=card>{link(t, t.title)} <a href='/co/{t.k}' data-k='co:{t.k}'>{t.by.split()[1]} and Sons</a><br><span class=meta>${t.pay},000 a year</span> <span>{ago(t.age)}</span></article>"}[p.way])
    main = f"<ul>{''.join(out)}</ul>" if p.way < 2 else "".join(out)
    detail = f'<div class=main><h1>{v[0].title}</h1><p>{v[0].by.split()[1]} and Sons, on site</p><button style="background:#1668dc;color:#fff" data-k="apply">Apply now</button> <button data-k="keep">Save</button><p>You start early, you finish early, and the crew is friendly.</p><h2>Similar jobs</h2>' + "".join(f'<div class=card>{link(t, "Assistant " + n)}</div>' for t, n in zip(like, ("Baker", "Driver", "Tailor", "Florist"))) + "</div>"
    p.body = top(p) + f'<div class=row><div style="width:380px;flex:none"><p class=meta>8 jobs</p>{main}</div>{detail}</div>'
    p.say("open the second job", v[1]); p.say("open the third one in the left list", v[2]); p.say("open the newest job", least(v, "age")); p.say("click the blue button", "apply"); p.say("open the best paid one", most(v, "pay")); p.say("open the first one under similar jobs", like[0])


def search(p):
    """A search engine: adverts first, results with small links under them, questions between, a box with facts at the right."""
    v = things(p, 8, "https://site{i}.example/{slug}")
    def hit(t):
        small = "".join(f'<a href="https://site{t.k[1:]}.example/{w.lower()}" data-k="sub:{t.k}">{w}</a> ' for w in ("Pricing", "Contact", "Locations")) if t.k in ("m0", "m2") else ""
        text = "<p>Everything about it, with pictures, prices and the questions people ask most, in one long page.</p>"
        if p.way in (0, 3): return f'<div class=card>{link(t, f"<h3>{t.title}</h3><span class=meta>https://site{t.k[1:]}.example</span>")}<button aria-label="About this result">&#8942;</button>{text}{small}</div>'
        if p.way == 1: return f'<li class=card><a href="?q=x+site:site{t.k[1:]}.example" aria-label="Search domain site{t.k[1:]}.example">site{t.k[1:]}.example</a><h2>{link(t, t.title)}</h2>{text}{small}</li>'
        if p.way == 2: return f'<article class=card><h2>{link(t, t.title)}</h2><cite>https://site{t.k[1:]}.example</cite>{text}{small}</article>'
        return f'<div class=card><span class=meta>site{t.k[1:]}.example</span><br>{link(t, t.title)}{text}{small}</div>'
    out = [hit(t) for t in v]
    out.insert(1, "<div><h2>People also ask</h2>" + "".join(f"<button aria-expanded=false>{q}</button><br>" for q in ("How long does it take?", "Is it worth it?", "What does it cost?")) + "</div>")
    ads = "".join(advert(p, "Sponsored" if p.way % 2 else "Ad", n) for n in range(1 + p.way % 3))
    facts = f'<aside class=wide><h2>{p.nouns[3]}</h2><p>A small town on the river, known for <a href="https://w.example/a">its bridge</a> and <a href="https://w.example/b">its market</a>.</p><h3>People also search for</h3><a href="?q=1">{p.nouns[5]}</a> <a href="?q=2">{p.nouns[6]}</a></aside>'
    p.body = top(p) + '<div class=top><a href="?t=i">Images</a><a href="?t=n">News</a><a href="?t=v">Videos</a><a href="?t=m">Maps</a></div>' + f"<div class=row><main class=main style='max-width:640px'>{ads}{'<ol>' if p.way == 1 else ''}{''.join(out)}{'</ol>' if p.way == 1 else ''}</main>{facts}</div>" + foot(p)
    p.say("open the first result", v[0]); p.say("open the first one", v[0]); p.say("open the second link", v[1]); p.say("open the third result", v[2]); p.say(f"open pricing under {v[2].title}", f"sub:{v[2].k}")


def songs(p):
    """A playlist: play buttons that are all called the same, artists, plays and lengths; playlists at the left."""
    v = things(p, 9, "/track/{n}")
    for t in v: t["title"] = f"{p.r.choice(p.nouns)} {p.r.choice(['Avenue', 'Hearts', 'Parade', 'Season', 'Letters', 'Weather'])} {t.k[1:]}"
    out = []
    for i, t in enumerate(v):
        play = f'<button aria-label="Play {t.title} by {t.by}" data-k="{t.k}">&#9654;</button>' if p.way in (0, 3) else f'<button aria-label="Play" data-k="{t.k}">&#9654;</button>'
        who = f'<a href="/artist/{t.k}" data-k="by:{t.k}">{t.by}</a>'
        if p.way < 3: out.append(f'<tr><td>{i + 1}</td><td>{play}</td><td>{link(t, t.title)}</td><td>{who}</td><td>{count(t.views)} plays</td><td>{clock(t.long)}</td><td><button aria-label="More options">&#8942;</button></td></tr>')
        else: out.append(f'<div class=card style="display:flex;gap:14px">{play}<div>{link(t, t.title)}<br>{who}</div><span>{count(t.views)} plays</span><span>{clock(t.long)}</span></div>')
    main = f"<table>{''.join(out)}</table>" if p.way < 3 else "".join(out)
    side = '<nav class=side><h3>Your library</h3>' + "".join(f'<div class=card><a href="/playlist/{i}" data-k="pl:{i}">{w} mix</a></div>' for i, w in enumerate(p.nouns[8:14])) + "</nav>"
    p.body = f'<div class=row>{side}<main class=main><h1>Late night drive</h1><button style="background:#1db954;color:#fff" data-k="all">Play all</button> <button data-k="shuf">Shuffle</button>{main}</main></div><div class=stick style="position:fixed;top:auto;bottom:0;left:0;right:0;border-top:1px solid #ccc;padding:8px"><button aria-label="Previous">&#9198;</button><button aria-label="Pause" data-k="pause">&#9208;</button><button aria-label="Next">&#9197;</button> <a href="/track/now">Copper Rain</a></div>'
    p.say("play the first one", v[0]); p.say("play the third song", v[2]); p.say("play the most played one", most(v, "views")); p.say("play the longest one", most(v, "long")); p.say("open the second one in the left list", "pl:1"); p.say("click the green button", "all")


def boxes(p):
    """A page with a box over it, and more things that can be closed below it."""
    v = things(p, 6, "/post/{slug}")
    kinds = {0: ('<button class=corner aria-label="Close" data-k="x">&#10005;</button>', "Join our letter", '<input aria-label="Email"><button style="background:#1668dc;color:#fff" data-k="join">Sign me up</button>'),
             1: ('<button class=corner data-k="x">&#10005;</button>', "20% off your first order", '<button style="background:#c00;color:#fff" data-k="join">Claim it</button><br><a href="#" data-k="x">No thanks</a>'),
             2: ('<a class=corner href="#" data-k="x" aria-label="Dismiss">&times;</a>', "Get the app", '<a href="/app" data-k="join">Open in the app</a> <button data-k="x">Not now</button>'),
             3: ('<button class=corner data-k="x"><svg width=16 height=16 viewBox="0 0 16 16"><path d="M2 2L14 14M14 2L2 14" stroke="#333" stroke-width=2 /></svg></button>', "Tell us what you think", '<button data-k="join">Take the survey</button>'),
             4: ('', "You are reading your last free story", '<button style="background:#2da44e;color:#fff" data-k="join">See plans</button> <button data-k="x">Maybe later</button>')}
    x, head, act = kinds[p.way]
    chat = '<div style="position:fixed;right:16px;bottom:16px;border:1px solid #999;background:#fff;padding:8px"><b>Chat with us</b> <button aria-label="Close chat" data-k="chat">&#10005;</button></div>'
    strip = '<div class="top stick" style="background:#fe9">Free shipping this week <button aria-label="Hide this message" data-k="strip">&#10005;</button></div>'
    p.body = strip + top(p) + "<div class=row><main class=main>" + "".join(f"<article class=card><h2>{link(t, t.title)}</h2><p>{p.name_()}.</p></article>" for t in v) + "</main></div>" + chat + f'<div class=over><div class=box role=dialog aria-modal=true aria-label="{head}">{x}<h2>{head}</h2><p>It only takes a minute.</p>{act}</div></div>'
    p.say("close that", "x"); p.say("close this", "x"); p.say("get rid of that", "x")
    if p.way in (0, 1, 4): p.say(f"click the {['blue', 'red', '', '', 'green'][p.way]} button", "join")


def bars(p):
    """Nothing in the middle, but a strip, a chat window or a note at an edge that can go."""
    v = things(p, 8, "/post/{slug}")
    note = [('position:fixed;left:0;right:0;bottom:0', "We changed our terms.", '<button data-k="x" aria-label="Close">&#10005;</button>'), ('position:fixed;right:16px;top:90px;width:300px', "Saved to your list", '<a href="/list" data-k="see">View</a> <button data-k="x">Dismiss</button>'),
            ('position:sticky;top:0', "The site is down for care on Sunday.", '<a href="/status" data-k="see">Details</a> <button data-k="x" aria-label="Dismiss this notice">&times;</button>'), ('position:fixed;right:20px;bottom:20px;width:330px;height:220px', "Playing: Harbor walk", '<button aria-label="Expand" data-k="see">&#9974;</button><button aria-label="Close player" data-k="x">&#10005;</button>'),
            ('position:fixed;left:20px;bottom:20px;width:340px', "New: try the dark look.", '<button style="background:#7b3fe4;color:#fff" data-k="see">Try it</button> <button data-k="x">Got it</button>')][p.way]
    p.body = f'<div style="{note[0]};background:#eef;border:1px solid #99b;padding:12px;z-index:5" role=status>{note[1]} {note[2]}</div>' + top(p) + f'<div class=row>{menu(p, ["Start", "Archive", "Authors"])}<main class=main>' + "".join(f"<article class=card><h2>{link(t, t.title)}</h2><p>{ago(t.age)}, {t.by}</p></article>" for t in v) + "</main></div>"
    p.say("close that", "x"); p.say("open the second one", v[1]); p.say("open the newest one", least(v, "age"))
    if p.way == 4: p.say("click the purple button", "see")


def icons(p):
    """A list of people or files where every line has the same buttons, and a bar of icons without names."""
    names = p.r.sample(PEOPLE, 7)
    words = [("Edit", "Remove"), ("Edit", "Share"), ("Open", "More"), ("Rename", "Delete"), ("View", "Edit")][p.way]
    line = lambda i, x: "".join(f'<button data-k="{w}:{i}">{w}</button> ' for w in words)
    if p.way in (0, 3): rows = "<table><tr><th>Name<th>Role<th>Do</tr>" + "".join(f"<tr><td>{x}</td><td>{['Owner', 'Guest', 'Editor'][i % 3]}</td><td>{line(i, x)}</td></tr>" for i, x in enumerate(names)) + "</table>"
    elif p.way == 1: rows = "<ul>" + "".join(f'<li class=card><a href="/p/{i}" data-k="p:{i}">{x}</a> <span class=meta>last seen {2 + i} days ago</span> {line(i, x)}</li>' for i, x in enumerate(names)) + "</ul>"
    else: rows = "".join(f'<div class=card style="border:1px solid #ddd;padding:8px;margin:6px"><h3>{x}</h3><p class=meta>Project {p.nouns[i]}</p>{line(i, x)}</div>' for i, x in enumerate(names))
    tools = "".join(f'<button data-k="i{i}" style="width:36px;height:32px">{s}</button>' for i, s in enumerate(("<svg width=14 height=14><rect width=14 height=14 fill=none stroke=black /></svg>", "<svg width=14 height=14><circle cx=7 cy=7 r=6 fill=none stroke=black /></svg>", "<svg width=14 height=14><path d='M0 0L14 14' stroke=black /></svg>")))
    p.body = top(p) + f'<div class=row>{menu(p, ["Overview", "Members", "Billing", "Settings"])}<main class=main><h1>Members</h1><div>{tools}<button style="background:#1668dc;color:#fff" data-k="add">Invite</button></div>{rows}</main></div>'
    a, b = words
    p.say(f"click {a.lower()} next to {names[2]}", f"{a}:2"); p.say(f"press the {b.lower()} button for {names[4]}" if b not in ("Remove", "Delete") else f"click the {a.lower()} button for {names[4]}", f"{b}:4" if b not in ("Remove", "Delete") else f"{a}:4"); p.say(f"click the second {a.lower()} button", f"{a}:1"); p.say("click the blue button", "add"); p.say(f"click {a.lower()} under {names[5]}" if p.way in (2, 4) else f"click {a.lower()} beside {names[5]}", f"{a}:5")


def coins(p):
    """New tokens as a trader sees them: a watch list at the left, what trends at the right, prices with many zeros."""
    v = things(p, 10, "/solana/{n}{slug}")
    vol, cap, now = p.r.sample(range(3, 900), 10), p.r.sample(range(11, 990), 10), p.r.sample(range(-88, 640, 7), 10)
    out = []
    for i, t in enumerate(v):
        t["title"], t["vol"], t["cap"], t["up"], t["price"] = f"{p.nouns[i].upper()[:6]}{i}", vol[i], cap[i], now[i], round(p.r.uniform(.0001, .9), 6)
        t["href"] = f"/solana/{p.r.randrange(16 ** 10):010x}"
        info = (f"${t.price:.6f}", ago(t.age).replace(" ago", ""), f"${t.vol}K", f"${t.cap}K", f"{t.up:+}%")
        if p.way in (0, 3): out.append(f'<tr><td>#{i + 1}</td><td>{link(t, f"{t.title} / SOL")}</td>' + "".join(f"<td>{x}</td>" for x in info) + "</tr>")
        elif p.way in (1, 4): out.append(f'<a href="{t.href}" data-k="{t.k}" style="display:flex;gap:26px;padding:8px;border-bottom:1px solid #ddd"><span>{t.title}</span>' + "".join(f"<span>{x}</span>" for x in info) + "</a>")
        else: out.append(f'<div class=card style="display:flex;gap:18px">{link(t, t.title)}<span>MC {info[3]}</span><span>V {info[2]}</span><span>{info[1]}</span><button data-k="buy:{t.k}">Buy</button></div>')
    head = "<tr><th>#<th>Token<th>Price<th>Age<th>Volume<th>MCap<th>24H</tr>"
    main = f"<table>{head}{''.join(out)}</table>" if p.way in (0, 3) else "".join(out)
    if p.way in (1, 4): main = '<div style="display:flex;gap:40px" class=meta><span>Token</span><span>Price</span><span>Age</span><span>Volume</span><span>MCap</span><span>24H</span></div>' + main
    left = '<div class=side><h3>Watchlist</h3>' + "".join(f'<div class=card><a href="/w/{i}" data-k="w:{i}">{w.upper()[:5]}W</a> {p.r.randint(-20, 90):+}%</div>' for i, w in enumerate(p.nouns[12:18])) + "</div>"
    right = '<div class=side><h3>Trending</h3>' + "".join(f'<div class=card><a href="/w/{i}t" data-k="t:{i}">{w.upper()[:5]}T</a></div>' for i, w in enumerate(p.nouns[18:23])) + "</div>"
    p.body = top(p) + f"<div class=row>{left}<main class=main>{main}</main>{right}</div>"
    p.say("open the first one", v[0]); p.say("open the newest one", least(v, "age")); p.say("open the second one in the left list", "w:1"); p.say("open the first one under trending", "t:0")
    if p.way != 2: p.say("open the cheapest one", least(v, "price")); p.say("open the one with the most volume", most(v, "vol"))
    else: p.say(f"click buy next to {v[3].title}", f"buy:{v[3].k}")


def twins(p):
    """Two lists of the same kind side by side. "The first one" alone can be either."""
    a, b = things(p, 7, "/match/{n}", "a"), things(p, 7, "/match/{n}", "b")
    heads = [("Home team", "Away team"), ("To do", "Done"), ("Top films", "Top series"), ("Buy orders", "Sell orders"), ("Winners", "Losers")][p.way]
    item = [lambda t: f"<li class=card>{link(t, t.title)}</li>", lambda t: f'<div class=card style="border:1px solid #ddd;padding:6px">{link(t, t.title)}<div class=meta>{t.by}, {ago(t.age)}</div></div>', lambda t: f"<li class=card>{link(t, f'<h3>{t.title}</h3><span class=meta>{t.stars} out of 5</span>')}</li>",
            lambda t: f"<tr><td>{link(t, t.title)}</td><td>{money(t.price)}</td></tr>", lambda t: f'<div class=card role=button tabindex=0 data-k="{t.k}">{t.title}</div>'][p.way]
    wrap = lambda some: ("<table>" + "".join(map(item, some)) + "</table>") if p.way == 3 else ("<ul>" + "".join(map(item, some)) + "</ul>") if p.way in (0, 2) else "".join(map(item, some))
    col = lambda head, some: f'<section style="width:46%"><h2>{head}</h2>{wrap(some)}</section>'
    p.body = top(p) + f"<div class=row>{col(heads[0], a)}{col(heads[1], b)}</div>" + foot(p)
    p.say("open the second one in the left list", a[1]); p.say("open the first one on the right", b[0]); p.say(f"open the third one under {heads[1].lower()}", b[2]); p.say(f"open the first one in the {heads[0].lower()} list", a[0]); p.say("open the first one")


def paints(p):
    """Buttons told apart by their colour or place, and a bar that always stays."""
    colours = dict(red="#d32f2f", green="#2e7d32", blue="#1565c0", orange="#f57c00", purple="#7b1fa2", yellow="#fdd835")
    pick = p.r.sample(sorted(colours), 4)
    names = p.r.sample(["Start", "Preview", "Compare", "Refresh", "Continue", "Show plan"], 4)
    bs = [f'<button data-k="{c}" style="background:{colours[c]};color:{"#222" if c == "yellow" else "#fff"};{"border-radius:20px" if p.way % 2 else ""}">{n}</button>' for c, n in zip(pick, names)]
    if p.way == 2: bs = [f'<a href="/do/{c}" data-k="{c}" style="background:{colours[c]};color:#fff;padding:10px 18px;display:inline-block">{n}</a>' for c, n in zip(pick, names)]
    if p.way == 3: bs[0] = f'<button data-k="{pick[0]}" aria-label="{names[0]}" style="background:{colours[pick[0]]};width:44px;height:44px"></button>'
    banner = f'<div style="background:{colours[pick[1]]};height:70px;color:#fff;padding:20px">Winter fair, 12 to 14 January</div>' if p.way > 2 else ""
    p.body = top(p, stick=True) + banner + f'<div class=row>{menu(p, ["Profile", "Security", "Plans", "Invoices"])}<main class=main><h1>Your plan</h1><p>Pick what comes next. <a href="/faq" data-k="faq">Questions and answers</a></p><div style="display:flex;gap:14px;margin:20px 0">{bs[0]}{bs[1]}</div><h2>More</h2><p>Nothing is charged today.</p><div style="display:flex;gap:14px">{bs[2]}{bs[3]}</div></main></div>' + foot(p)
    for c in pick[:3]: p.say(f"click the {c} button", c)
    p.say("click the button under More", pick[2]); p.say(f"click the button next to {names[2]}", pick[3])


KINDS = dict(videos="tubely.example results?q=boats", watch="tubely.example play/771", shop="marlowe.example s?k=gift", goods="kleinads.example bikes", news="dailyharbor.example ", forum="lobby.example ", feed="chirpy.example home", trips="skyhop.example flights?to=lis", mail="post.example inbox", files="lumen.example download",
             jobs="hirehall.example search?q=any", search="findly.example search?q=boats", songs="tunery.example playlist/9", boxes="longread.example ", bars="longread.example latest", icons="teamdesk.example members", coins="dexboard.example solana", twins="scores.example today", paints="planful.example plan")


def frames(p):
    """A lesson site: chapters at the left that look like a list, cards in the middle, and the same links once more at the foot."""
    v, chap = things(p, 6, "/lesson/{slug}"), [f"{i + 1}. {w}" for i, w in enumerate(p.nouns[:12])]
    card = [lambda t: f'<div class=card>{link(t, t.title)}<p class=meta>{clock(t.long)} &middot; {t.stars} out of 5</p><a href="{t.href}/quiz" data-k="quiz:{t.k}">Quiz</a></div>', lambda t: f'<li class=card>{link(t, f"<h3>{t.title}</h3><p>{clock(t.long)}</p>")}</li>',
            lambda t: f'<div class=card><h3>{t.title}</h3><p class=meta>{clock(t.long)}</p>{link(t, "Start lesson")}</div>', lambda t: f'<article class=card>{link(t, "<span class=pic></span>")}<h3>{link(t, t.title)}</h3><span class=meta>{clock(t.long)}</span></article>',
            lambda t: f'<div class=card><button data-k="{t.k}">{t.title}</button> <span class=meta>{clock(t.long)}</span></div>'][p.way]
    main = "".join(map(card, v))
    left = '<nav class=side><h3>Chapters</h3>' + "".join(f'<div><a href="/c/{i}" data-k="ch:{i}">{x}</a></div>' for i, x in enumerate(chap)) + "</nav>"
    p.body = top(p) + f'<div class=row>{left}<main class=main><h1>Today for you</h1><div class={"grid" if p.way in (0, 3) else "x"}>{"<ul>" + main + "</ul>" if p.way == 1 else main}</div></main></div>' + foot(p)
    p.say("open the first one", v[0]); p.say("start the second lesson", v[1]); p.say("open the shortest one", least(v, "long")); p.say("open the third one in the left list", "ch:2")
    if p.way == 0: p.say(f"open the quiz under {v[3].title}", f"quiz:{v[3].k}")


KINDS["frames"] = "learnly.example today"


def pages():
    for kind, at in KINDS.items():
        site, _, path = at.partition(" ")
        for way in range(5):
            p = Page(kind, way, site, path, f"{site.split('.')[0].title()} {kind}")
            globals()[kind](p)
            yield p


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    wants = {}
    for p in pages():
        (out / f"{p.name}.html").write_text(p.html(), "utf-8")
        wants[p.name] = dict(url=p.url, title=p.title, asks=p.wants)
    (out / "wants.json").write_text(json.dumps(wants, indent=1, ensure_ascii=False), "utf-8")
    print(len(wants), "pages,", sum(len(x["asks"]) for x in wants.values()), "sentences")


if __name__ == "__main__":
    main(sys.argv[1])
