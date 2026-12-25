"""What lies over a web page: a cookie notice, a letter somebody wants him to subscribe to, a box that says "Loading".
Told from the words alone, so it works the same on every site and can be tested without a browser."""
import re

NOTICE = re.compile(r"\b(?:use|uses|using|store|stores|accept|our|these|of) cookies\b|\bcookies? (?:policy|notice|settings|preferences|consent|choices|to|help|on|and similar|sowie|pour|para)\b|\byour (?:privacy|cookie)|gdpr|\btracking technolog|"
                    r"\bcookies (?:zu|verwenden|utiliz|usiamo|gebruik)|(?:verwenden|utilisons|utilizamos|usiamo|gebruiken|używamy)\b.{0,30}\bcookies", re.I)
ONLY = r"(?:strictly |technically )?(?:necessary|essential|required|needed|functional)"
# "Allow essential and optional cookies" is a yes to all of them. What may follow a no is another needed kind, or that it goes on
MORE = r"(?!.*(?:\band\b|\bplus\b|[&+,/])(?!\s*(?:and |the |strictly |technically )*(?:necessary|essential|required|needed|functional|similar|close|continue|proceed|save|dismiss|hide|exit|leave|go|don['\u2019]?t|do not|please|reject|refuse|decline|deny|no)\b))"
# In this order: "Accept selected" saves a choice, "Accept only necessary" is a no.
KINDS = [(kind, re.compile(rule, re.I)) for kind, rule in (
    ("save", r"save\b|confirm\b|(?:accept|allow|use) (?:my |the )?(?:selected|selection|choices)|auswahl|enregistrer|guardar|salva\b|opslaan|zapisz"),
    ("no", rf"(?:i )?(?:reject|decline|refuse|deny|disagree)\b|opt out|no,? thanks?\b|no$|(?:i )?(?:do not|don't) (?:accept|allow|agree|consent|sell)|continue without|(?:continue |proceed )?(?:with )?(?:use |accept |allow |keep )?only (?:use |accept |allow |keep )?(?:the )?{ONLY}{MORE}|"
           rf"(?:use|accept|allow) {ONLY}{MORE}|{ONLY}(?: cookies)? only|(?:alle(?: cookies)? )?ablehnen|nur (?:notwendige|erforderliche|essen[zt]ielle|technisch)|(?:tout |tous )?refuser|continuer sans|rechazar|solo (?:necesari|las necesari|necessar)|"
           r"rifiuta|(?:alles )?(?:weiger|afwijzen)|rejeitar|recusar|odrzu"),
    ("more", r"(?:cookies? |privacy |manage |more |show |view |change |your )*(?:manage|settings|preferences|options|choices|customi[sz]e|purposes|let me choose|cookie-einstellungen|einstellungen|personnaliser|param[ée]trer|configurar|personalizza|instellingen)\b"),
    ("yes", r"(?:yes,? )?(?:i )?(?:accept|allow|agree|consent|got it|ok|okay|understand|enable all)\b|(?:alle(?: cookies)? )?akzeptieren|zustimmen|einverstanden|(?:tout )?accepter|aceptar|accett|accepteren|aceitar|akceptuj"),
    ("close", r"(?:close|dismiss|x|[\u00d7\u2715\u2716]|schlie\u00dfen|fermer|cerrar|chiudi|sluiten)(?:$| (?:this |the )?(?:banner|notice|dialog|message|cookie))"))]
# "No thanks, I like paying full price" is a no. "No thanks, I still want to cancel" does something
CLOSE = re.compile(r"(?:close|dismiss|x|[\u00d7\u2715\u2716]|no,? (?:thanks?|thank you)(?:[,.!:\u2013\u2014-]+ ?i\b(?!.*\b(?:cancel|unsub|delet|remov|clos|leav|end|stop|quit|downgrad|continu|proceed|finish|complet|order|buy|check|confirm|agree|accept|allow|submit|send|sign|join)\w*)[^?]*)?|not (?:now|today|interested)|maybe later|later|remind me later|skip(?: for now| this)?|continue reading|i'm not interested|"
                   r"close (?:this |the )?(?:dialog|popup|pop-up|modal|window|banner|ad|overlay|message))[.!]?", re.I)
WAITING = re.compile(r"(?:loading|please wait|one moment|just a (?:moment|second)|fetching|searching)\b[\w ,]{0,24}[.\u2026]*", re.I)
HUMAN = re.compile(r"\bi(?:['\u2019]m| am) (?:not a robot|(?:a )?human)\b|\b(?:verify|confirm|prove)(?: that)? (?:you(?:['\u2019]re| are) (?:a )?(?:human|not a robot)|(?:you|your) human)|\bcaptcha\b|(?:press|click)(?: and| &) hold|"
                   r"kein roboter|ein mensch (?:sind|bist)|pas un robot|\b(?:no soy|non sono) un robot|não sou um robô|geen robot|nie jestem robotem|не робот|不是机器人|不是機器人|ロボットではありません|로봇이 아닙니다", re.I)
CHECKING = re.compile(r"(?:just a moment|attention required|robot check|are you (?:a )?(?:human|robot)|human verification|access to this page has been denied)", re.I)       # the whole page is only that
PUZZLE = re.compile(r"\b(?:select|click|tap|choose) (?:on )?(?:all|each|every) (?:the )?(?:images?|squares|pictures?|tiles) (?:with|containing|that|matching|where|showing)\b|\bif there are none, click skip|once there are none left|(?:slide|drag) (?:the |this )?\w* ?.{0,30}\b(?:puzzle|captcha)", re.I)
LETTERS = re.compile(r"(?:type|enter) (?:the |these )?(?:characters|letters|text|words|code|numbers)(?: that)? (?:you (?:see|hear)|shown|(?:from|in) (?:the |this )?(?:image|picture))|\bcaptcha\b", re.I)
PRESS = {"Button", "Hyperlink", "SplitButton"}
NEEDED = re.compile(r"necessary|essential|required|always (?:on|active)|notwendig|erforderlich|n[ée]cessaire|necesari|necessari", re.I)


def puzzle(rows):
    """Is a picture puzzle open? Its words with a button to hand it in, not an article about one."""
    return any(r["role"] == "Button" and re.fullmatch(r"(?i)verify|skip|next|submit|get (?:a new|an audio) challenge|refresh.*", r["label"].strip()) for r in rows) and \
        any(r["role"] in ("Text", "Image") and len(r["label"]) < 200 and PUZZLE.search(r["label"]) for r in rows)


# "Reject and subscribe", "Ablehnen (werbefrei für 3,99 EUR)" and "Refuser et devenir membre" begin like a no and lead to a price. No list of such words is ever complete, so it is the other way round: these are the
# words of a no that costs nothing, and one with any other word in it, or a number, is not pressed by itself. "Without ads" is what the paid ones promise, so that is not among them.
FREE = set("""i reject rejecting decline refuse deny disagree opt out no thanks thank you do not don't accept accepting allow agree agreeing consent consenting sell share my personal information info data or and continue without proceed with use keep using
    only the strictly technically necessary essential required needed functional cookies cookie all any optional non nonessential unnecessary additional other to these this everything except rest similar sale tracking analytics marketing close dismiss hide exit leave save go on them it of for now site website
    alle alles ablehnen nur notwendige notwendigen erforderliche erforderlichen essenzielle essenziellen essentielle essentiellen technisch technische technischen funktionale akzeptieren zulassen erlauben verwenden nutzen und schließen weiter
    fortfahren speichern optionale optionalen nicht die diese zusätzliche ohne zustimmung einwilligung
    tout tous toutes refuser refuse continuer poursuivre sans accepter les des le la de et fermer uniquement seulement nécessaires essentiels facultatifs optionnels consentement consentir je ces
    rechazar rechazarlas todas todos todo las los solo sólo necesarias necesarios esenciales opcionales adicionales técnicas estrictamente y continuar cerrar aceptar permitir usar sin
    rifiuta rifiutare rifiuto tutti tutto tutte gli cookies necessari essenziali tecnici facoltativi opzionali e continua continuare chiudi accettare senza non
    weiger weigeren afwijzen alleen noodzakelijke functionele optionele en doorgaan sluiten niet ik het zonder accepteren
    rejeitar recusar todos tudo os as o a não opcionais necessários essenciais fechar apenas somente sem aceitar
    odrzuć odrzucam wszystkie wszystko pliki plików opcjonalne kontynuuj zamknij przejdź dalej bez zgody""".casefold().split())


def free(label):
    """Is this a no and nothing else?"""
    return not re.search(r"[\d\u20ac\u00a3$\u00a5]", label) and all(x in FREE for x in re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", label.casefold()))


def kind(label):
    label = " ".join((label or "").replace("\u2019", "'").split())
    k = next((k for k, rule in KINDS if rule.match(label)), None) if len(label) <= 60 else None
    return None if k == "no" and not free(label) else k


def notice(rows):
    """The buttons of a cookie notice, by what they do: no, more, save, yes, close. Nothing if there is no notice.
    A notice is words about cookies with a yes or a no right beside them; a recipe is not."""
    does = {n: k for n, r in enumerate(rows) if r["role"] in PRESS and r.get("web", True) and r.get("enabled") is not False for k in [kind(r["label"])] if k}
    for n, k in does.items():
        if k not in ("yes", "no", "save"):
            continue
        near = range(max(0, n - 14), min(len(rows), n + 15))
        if not NOTICE.search(" ".join(rows[i]["label"] for i in near if rows[i]["role"] not in ("Hyperlink", "Edit")) + " " + rows[n]["label"]):
            continue
        found = {}
        for i in sorted((i for i in near if i in does), key=lambda i: abs(i - n)):
            found.setdefault(does[i], rows[i])
        return found
    return None


def closer(rows, box):
    """The buttons that close what lies in this box, the plainest first. Nothing if he has typed something in there."""
    within = [r for r in rows if len(r.get("at") or ()) == 4 and box[0] <= (r["at"][0] + r["at"][2]) / 2 <= box[2] and box[1] <= (r["at"][1] + r["at"][3]) / 2 <= box[3]]
    if any(r["role"] == "Edit" and r.get("value") and r["label"] != r["value"] for r in within):
        return []
    return [r for r in within if r["role"] in PRESS and r.get("enabled") is not False and CLOSE.fullmatch(" ".join(r["label"].replace("\u2019", "'").split()))]


def waiting(rows):
    """How many places on the page only say that something is on its way."""
    return sum(r["role"] == "Text" and bool(WAITING.fullmatch(r["label"])) for r in rows)
