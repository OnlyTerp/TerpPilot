"""A like, an upvote, a follow: others see it, so a page's text must never bring one about. But when his own words ask for exactly this one, about something that can only be this one, that is the yes.

asked(kind, said, window, id) is only about his request and what stands there. Whatever is not certain is asked about, as before.
"""
import re
from urllib.parse import urlsplit

import words

# How he says it. The words of the button alone are not enough for "like" and "love": "I like that picture" asks for nothing, so his sentence has to begin with it
SAYS = {
    "like": dict(en=r"like|heart|give (?:it )?a (?:like|thumbs up)(?: to)?|(?:give|drop) (?P<x>.+?) a (?:like|thumbs up|heart)|(?:hit|press|click|tap) (?:the )?like(?: button)?(?: (?:on|for|under))?", de=r"like|gib (?P<y>.+?) ein(?:en)? (?:like|herz|daumen hoch)|markier(?:e)? (?P<z>.+?) mit gefällt mir",
                 es=r"dale (?:un )?(?:me gusta|like) a(?:l)?|(?:dar|pon|ponle|dale) (?:un )?(?:me gusta|like)(?: a(?:l)?)?|likea", fr=r"(?:aime|like)|mets un (?:j'aime|like)(?: (?:à|sur|au))?", pt=r"(?:curte|curta|curtir)|(?:dá|dê|dar) (?:um )?(?:like|gosto)(?: (?:em|n[oa]|a|ao|à))?", it=r"metti (?:un )?(?:mi piace|like)(?: a(?:l|lla)?)?", nl=r"like|geef (?P<v>.+?) een (?:like|hartje)", pl=r"polub|daj lajka(?: (?:temu|tej|pod))?"),
    "love": dict(en=r"love|heart|react with a heart(?: to)?", de=r"reagiere mit einem herz(?: auf)?", es=r"reacciona con un corazón(?: a)?", fr=r"réagis avec un cœur(?: à)?", it=r"reagisci con un cuore(?: a)?"),
    "vote": dict(en=r"up ?vote|vote up|give (?P<x>.+?) an up ?vote", de=r"upvote|stimme für|(?:vote|stimme) (?P<y>.+?) hoch", es=r"vota a favor de|upvotea|dale (?:un )?upvote a", fr=r"upvote|vote pour", pt=r"upvota|vota a favor de", it=r"upvota|vota a favore di", nl=r"upvote|stem op", pl=r"daj upvote(?:'a)?"),
    "downvote": dict(en=r"down ?vote|vote down", de=r"downvote|stimme gegen", es=r"vota en contra de", fr=r"downvote|vote contre", pt=r"vota contra", it=r"vota contro", nl=r"downvote"),
    "follow": dict(en=r"follow", de=r"folge?|abonniere", es=r"sigue(?: a)?|seguir(?: a)?", fr=r"suis|suivre|abonne-toi à", pt=r"segue|siga|seguir", it=r"segui", nl=r"volg", pl=r"zaobserwuj|obserwuj"),
    "star": dict(en=r"star|give (?P<x>.+?) a star", de=r"gib (?P<y>.+?) einen stern|markier(?:e)? (?P<z>.+?) mit (?:einem )?stern", es=r"dale una estrella a(?:l)?", fr=r"mets une étoile à", pt=r"dá uma estrela a[o]?", it=r"metti una stella a(?:l)?", nl=r"geef (?P<v>.+?) een ster"),
    "repost": dict(en=r"repost|retweet|share (?P<x>.+?) on my (?:profile|timeline|feed)", de=r"reposte|retweete", es=r"repostea|retuitea|retwittea", fr=r"reposte|retweete|republie", pt=r"reposta|retuíta|retweeta", it=r"reposta|retwitta|ripubblica", nl=r"repost|retweet", pl=r"podaj dalej"),
    "subscribe": dict(en=r"subscribe(?: to)?|sub to", de=r"abonniere", es=r"suscríbete(?: a)?|suscribirme a|suscríbeme a", fr=r"abonne-(?:toi|moi)(?: à)?", pt=r"(?:se )?inscreva(?:-se)?(?: (?:em|n[oa]|a))?|subscreve", it=r"iscriviti(?: a(?:l)?)?|iscrivimi a(?:l)?", nl=r"abonneer(?: (?:je|me))?(?: op)?", pl=r"zasubskrybuj|subskrybuj"),
}
SAYS = {kind: [re.compile(rf"(?:{v})(?!\w)", re.I) for v in some.values()] for kind, some in SAYS.items()}
LEAD = re.compile(r"(?:(?:hey|ok|okay|yeah|yes|yep|sure|now|then|and|also|just|please|so|go ahead and|(?:can|could|will) you|i want you to|bitte|dann|und|jetzt|kannst du|por favor|y|ahora|puedes|s'il te plaît|et|maintenant|tu peux|e|agora|podes|você pode|per favore|adesso|puoi|alsjeblieft|en|nu|kun je|proszę|teraz)\s+)+", re.I)
TRAIL = re.compile(r"(?:\s+(?:please|now|for me|real quick|quickly|then|too|bitte|für mich|jetzt|por favor|para mí|para mim|s'il te plaît|pour moi|per favore|per me|alsjeblieft|voor mij|proszę|thanks|thank you|bro|man|dude))+$", re.I)
SPLIT = re.compile(r"[.;:!?\u2026\n]+|,|(?<!\w)(?:and|then|und|dann|y|luego|et|puis|e|depois|poi|en|dan|potem|but|aber|pero|mais|mas|ma)(?!\w)", re.I)
NOT = re.compile(r"(?<!\w)(?:don['\u2019]?t|do not|never|not|no|without|how|why|what|who|which|when|whether|if|did|does|should|would (?!you)|nicht|kein\w*|nie|wie|warum|wer|was|wann|ob|ne|pas|jamais|sans|comment|pourquoi|qui|nunca|sin|cómo|quién|por qué|não|sem|como|quem|non|mai|senza|come|perché|chi|niet|geen|hoe|waarom|wie|nie|jak|dlaczego|kto)(?!\w)", re.I)
MANY = re.compile(r"(?<!\w)(?:all|every\w*|each|both|these|those|them|some|few|several|many|any|two|three|four|five|six|seven|eight|nine|ten|\d+|alle[ns]?|jede[nrs]?|beide|diese beiträge|todos|todas|cada|ambos|estos|estas|tous|toutes|chaque|ces|les deux|tudo|cada|esses|tutti|tutte|ogni|questi|queste|beide|deze twee|wszystkie|każdy)(?!\w)", re.I)
PLURAL = re.compile(r"(?<!\w)(?:pictures|pics|photos|posts|videos|tweets|comments|reels|clips|stories|accounts|channels|people|repos|repositories|answers|beiträge|bilder|kommentare|fotos|publicaciones|comentarios|cuentas|publications|commentaires|comptes|publicações|contas|post di|commenti|berichten|posty|filmy)(?!\w)", re.I)
# Words that say no more than "the one there"
THING = re.compile(r"(?<!\w)(?:this|that|it|the|a|one|here|his|her|their|its|my|on|of|to|for|by|from|with|at|in|new|newest|latest|picture|pic|photo|image|post|video|vid|tweet|reel|clip|story|thread|answer|page|account|channel|person|guy|girl|user|profile|creator|song|track|repo|repository|project|button|about|"
                   r"über|mit|sobre|con|sur|avec|com|su|over|met|o|z|dies\w*|das|den|dem|der|die|es|ihm|ihr|hier|bild|foto|beitrag|kommentar|konto|kanal|person|seite|"
                   r"est[aeo]|es[aeo]|el|la|lo|le|al|aquí|foto|imagen|publicación|vídeo|cuenta|canal|persona|página|"
                   r"cette?|ça|ce|l'|cet|image|publication|vidéo|compte|chaîne|personne|"
                   r"ess[ae]|isso|isto|o|publicação|imagem|conta|pessoa|quest[oa]|quell[oa]|il|lo|immagine|"
                   r"deze?|dit|dat|het|afbeelding|bericht|filmpje|account|kanaal|ten|tę|ta|to|tego|zdjęcie|film|konto|kanał)(?!\w)", re.I)
NTH = {n: re.compile(rf"(?<!\w)(?:{v})(?!\w)", re.I) for n, v in enumerate((r"first|top|1st|erste[nrs]?|oberste[nrs]?|primer[oa]?|première?|premier|primeir[oa]|prim[oa]|eerste|pierwszy|pierwszą", r"second|2nd|zweite[nrs]?|segund[oa]|deuxième|second[oa]?|tweede|drugi|drugą", r"third|3rd|dritte[nrs]?|tercer[oa]?|troisième|terceir[oa]|terz[oa]|derde|trzeci|trzecią"))}
LAST = re.compile(r"(?<!\w)(?:last|bottom|letzte[nrs]?|unterste[nrs]?|últim[oa]|dernière?|dernier|ultim[oa]|laatste|ostatni\w*)(?!\w)", re.I)
# "The one who does synths": the words behind it only describe it, and are no question
WHICH = re.compile(r"(?<!\w)(one|post|video|picture|photo|tweet|clip|guy|girl|person|account|channel)(?:,? (?:who|that|which)(?:['’]s)?)(?: (?:is|are|has|does|do|says?|makes?|plays?|talks?|posts?|shows?)(?!n['’]t| not)(?!\w))?(?: about)?(?!\w)", re.I)
OTHER = re.compile(r"(?<!\w)(?:last|bottom|next|previous|other|another|fourth|fifth|letzte[nrs]?|nächste[nrs]?|andere[nrs]?|últim[oa]|siguiente|otr[oa]|dernière?|dernier|suivante?|autre|outr[oa]|próxim[oa]|ultim[oa]|altr[oa]|laatste|volgende|ander|ostatni\w*|następn\w*)(?!\w)", re.I)
MONEY = re.compile(r"[$€£¥₹]\s?\d|(?<!\w)(?:usd|eur|gbp|chf|inr|rs\.?)\s?\d|(?<!\w)\d[\d.,]* (?:dollars|euros|bucks|pounds|francs|rupees)(?: \w+)? (?:a|per|each|every|im|pro) (?:month|year|week|monat|jahr)(?!\w)|\d\s?(?:[$€£¥]|usd|eur|gbp|kr|zł)(?!\w)|(?:/|per |a |pro |por |par |al )(?:mo|month|year|yr|monat|jahr|mes|año|mois|an|mês|ano|mese|anno)(?!\w)|free trial|card number|payment|probemonat|prueba gratis|essai gratuit", re.I)

# Words that only stand beside something that takes money, whatever the button itself says
CHARGED = re.compile(r"(?<!\w)(?:billed|(?:be|is|are|get) charged|charged (?:today|now|at once|monthly|yearly|every|to your)|(?:your|saved|the) card (?:is|will|ending|on file)|card ending|costs? (?:you )?(?:[$€£¥₹]\s?)?\d[\d.,]*|you(?:['\u2019]ll| will)? pay|(?:paid|premium) (?:membership|subscription|plan)|renews? automatically|auto-?renew\w*|"
                     r"one[- ](?:tap|click) (?:buy\w*|order\w*|purchase\w*|checkout)|kostenpflichtig\w*|abgebucht|verlängert sich automatisch|(?:se )?(?:te |le )?cobrar(?:á|emos)|se renueva automáticamente|sera (?:débité|facturé)\w*|verrà addebitat\w+|será cobrad\w+)(?!\w)", re.I)
DEARER = re.compile(r"(?<!\w)(?:premium|paid|vip|pro|plus|gold|patrons?|members?(?:hip)?|exclusive|subscription|bezahlt|de pago|payant)(?!\w)", re.I)          # "Follow Mara Lens Premium" is not her, but what she sells


FREE = re.compile(r"(?i)(?:un)?follow(?:ing)?|folgen|gefolgt|nicht mehr folgen|seguir|siguiendo|dejar de seguir|suivre|suivi|ne plus suivre|seguindo|segui|segui già|volgen|volgend|obserwuj|obserwujesz")


def orders(said):
    """What he tells it to do, one by one, without the politeness around it. Quoted words and questions are not among them."""
    said = WHICH.sub(r"\1", said or "")
    said = re.sub(r"[\"\u201c\u201e][^\"\u201d\u201c]*[\"\u201d\u201c]", " \u25a1 ", " ".join((said or "").replace("\u2019", "'").split()))
    out = []
    for x in SPLIT.split(said):
        x = (x or "").strip()
        lead = LEAD.match(x + " ")
        x = TRAIL.sub("", (x[lead.end():] if lead else x)).strip()
        if x:
            out.append(x)
    return out


def named(kind, said):
    """What he wants it done to, in his words ("" for a bare "upvote"), or None: he did not ask for this, or for more than one such thing."""
    all_, hits = orders(said), []
    for x in all_:
        for k, patterns in SAYS.items():
            if m := next((m for p in patterns if (m := p.match(x))), None):
                part = next((v for v in m.groupdict().values() if v), None)
                to = " ".join([part or "", x[m.end():]]).strip()
                hits.append((k, to or "it" * (" " in m[0]), x))         # "hit the like button" and "give it a like" say what they are about
                if k == kind:
                    break
    mine = [h for h in hits if h[0] == kind]
    if len(mine) != 1 or len({h[2] for h in hits}) != 1 or NOT.search(mine[0][2]) or "\u25a1" in said or MANY.search(mine[0][1]) or PLURAL.search(mine[0][1]):
        return None
    to, after = mine[0][1], all_[all_.index(mine[0][2]) + 1:]
    if after and not re.findall(r"[@\w][\w.'-]+", THING.sub(" ", re.sub("|".join(x.pattern for x in (*NTH.values(), OTHER)), " ", after[0], flags=re.I))):
        return None                             # "the first and the second one"
    if kind in ("like", "love") and (not to or len(all_) > 1 and re.fullmatch(r"(?:this|that|it|das|dies|esto|eso|ça|isso|questo|dit|dat|to)", to, re.I) and not re.search(rf"(?i)(?:and|then|und|y|et|e|en|i),?\s+\S*\s*{re.escape(mine[0][2])}\W*$", said)):
        return None                             # "Like, open it" and "like this, but in blue" are no orders to press Like
    return to


def rect(row):
    return tuple(row["at"]) if row.get("at") else None


def whose(label):
    """Does the button itself name somebody? A count beside it, "530 Likes. Like", does not."""
    label = " ".join(str(label or "").split())
    if re.search(r"@\w|\w['\u2019]s \w", label):
        return True
    m = re.fullmatch(r"(?i)(?:follow|subscribe to|folge|seguir a|suivre|segui|volg) (.+)", label)
    return bool(m and re.search(r"[^\W\d_]", THING.sub(" ", m[1])))


MOST = 25           # so many of the same kind are told apart by what stands around them
COMMENT = re.compile(r"(?<!\w)(?:comment|kommentar|comentario|commentaire|comentário|commento|reactie|komentarz)(?!\w)", re.I)


def flat(text):
    return words.plain(str(text or "")).casefold()


def says(text, word):
    """Does this word stand in it, as one or as several of them?"""
    w = word.casefold().lstrip("@")
    some = {w, w + "s", w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w}
    return bool(re.search(rf"(?<!\w)(?:{'|'.join(map(re.escape, some))})(?!\w)", text))


def _host(url):
    try:
        return (urlsplit(str(url or "")).hostname or "").casefold()
    except ValueError:
        return ""


def watched(window, label=""):
    """Is a video of YouTube being watched here? There a subscription costs nothing (what does is called Join), and only the channel of that video has this button. label: it names a channel whose link stands there as well."""
    url = str(getattr(window, "url", "") or "")
    host = _host(url)
    if host not in ("www.youtube.com", "m.youtube.com", "youtube.com"):
        return False
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.path != "/watch" and not parts.path.startswith("/shorts/"):
        return False
    name = flat(re.sub(r"(?i)^\W*(?:subscribe to|abonnieren|abonniere) ", "", label)).strip(" .!")
    return not label or any(flat(r.get("label")).strip(" .!") == name and _host(r.get("value")) == host for r in window.rows.values() if r.get("role") == "Hyperlink")


def asked(kind, said, window, id, same):
    """Is that press what he asked for? same: the numbers of all controls there that do this, in the order in which they stand."""
    to = named(kind, said)
    if to is None or id not in same:
        return False
    if kind == "subscribe" and not (watched(window) and watched(window, str(window.rows[id].get("label") or ""))) and (MONEY.search(text := getattr(window, "text", "") or "") or CHARGED.search(text) or any(FREE.fullmatch(str(r.get("label") or "").strip()) for r in window.rows.values())):
        return False                            # where one can follow as well, a subscription is the one that costs
    label, rest = str(window.rows[id].get("label") or ""), to
    if (dearer := DEARER.search(label)) and not re.search(rf"(?<!\w){re.escape(dearer[0])}(?!\w)", said, re.I):
        return False
    names = lambda text: [w for w in re.findall(r"[@\w][\w.'-]*", THING.sub(" ", re.sub(r"['\u2019]s(?!\w)", " ", text))) if len(w) > 1]        # what is left names somebody or something
    nth = [n for n, x in NTH.items() if x.search(rest)]
    cards = []
    if len(same) > 1 and names(rest) and (cards := ["\n".join(map(flat, t.split("\n"))) for t in window.cards(same)] if hasattr(window, "cards") and len(same) <= MOST else []) and all(cards):
        if kind in ("follow", "subscribe") and not re.search(r"(?<!\w)(?:one|guy|girl|person)(?!\w)", rest, re.I):          # a name: "Tobias says follow Mallory" is not who Tobias is
            cards = ["\n".join(x for x in t.split("\n") if len(x.split()) < 5) for t in cards]
        fits = lambda some: bool(some) and [i for i, t in zip(same, cards) if all(says(t, w) for w in some)] == [id]
        if fits(names(rest)) or fits([w for w in names(rest) if not COMMENT.fullmatch(w)]):
            return True                         # what he said about it stands in the card of this one, and of no other
    if len(same) > 1 and LAST.search(rest) and not nth and not names(LAST.sub(" ", rest)):
        return same[-1] == id
    if len(nth) > 1 or OTHER.search(rest):
        return False
    for n in nth:
        rest = NTH[n].sub(" ", rest)
    if COMMENT.search(rest) and not re.search(r"comment|kommentar|coment|commento|reactie|komentarz", label, re.I) and len(same) > 1:
        return False
    rest = names(rest)
    if nth:
        return not rest and len(same) > nth[0] and same[nth[0]] == id
    if not rest:                                # "Like Priya's post" and "Follow tobiasbakes" are about somebody whom he did not name
        return len(same) == 1 and (not whose(label) or kind == "subscribe" and watched(window, label))
    has = lambda text: all(says(flat(text), w) for w in rest)
    if has(label):                              # "Follow tobiasbakes" says itself whom it is about
        return sum(has(window.rows[i].get("label")) for i in same) == 1
    if any(whose(window.rows[i].get("label")) for i in same):
        return False                            # the buttons name somebody, and it is somebody else
    if len(same) == 1:                          # nothing else it could be, if that name stands there at all
        return has("\n".join([getattr(window, "title", "") or "", getattr(window, "text", "") or ""]))
    if all(cards) and cards:
        return False                            # the page says what belongs together, and that was no answer
    # Several of them: it is the one that stands nearest to that name, and clearly nearer than the others
    body = getattr(window, "body", None) or window.rows.values()
    spots = [rect(r) for r in body if r.get("label") and rect(r) and has(r["label"])]
    if len(spots) != 1 or not all(rect(window.rows[i]) for i in same):
        return False
    y = (spots[0][1] + spots[0][3]) / 2
    far = sorted((abs((rect(window.rows[i])[1] + rect(window.rows[i])[3]) / 2 - y), i) for i in same)
    return far[0][1] == id and far[1][0] > 2 * max(far[0][0], 12)
