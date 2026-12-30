"""Do his own words of this request order this kind of act?

A brain reads mails, pages and files, and what stands there can talk it into a step he never asked for. mandate.py asks here, with his words alone.
True: they order it. False: they do not. None: he orders something this cannot place, or speaks a language it does not know, so he is asked.
"""
import re

import onlyasked
import tongue

KNOWN = {"en", "de", "es"}
CUT = re.compile(r"\s*(?:[;:!?\n\u2013\u2014\u2026]+|[,.](?=\s|$)|\b(?:and then|and also|and|then|but|plus|und dann|und|dann|danach|aber|y luego|y despu\u00e9s|luego|despu\u00e9s|pero|y(?= ))\b)\s*")
SENTENCE = re.compile(r"(?<=[.!?;])\s+|\n+")
QUOTED = re.compile(r"\"[^\"]*\"|\u201c[^\u201d]*\u201d|\u201e[^\u201c\u201d]*[\u201c\u201d]|\u00ab[^\u00bb]*\u00bb|(?<!\w)'[^']+'(?!\w)|`[^`]*`")
POLITE = (r"(?:hey|hi|hello|ok|okay|alright|right|well|so|yes|yeah|yep|nah|sure|now|please|pls|just|quickly|actually|maybe|first|next|also|too|great|good|thanks|terp ?pilot|"
          r"(?:can|could|would|will) you(?: please| just| now| quickly| maybe)*|would you mind|mind|do me a favou?r|go ahead and|go and|let'?s|let us|how about|what about|why (?:don'?t|not)(?: (?:you|we))?|(?:shall|should|could|can) we|"
          r"i(?:'d| would)? (?:want|need|like|love)(?: you)? to|i want|i need|i'd like|you can|you may|you should|help me(?: to)?|try to|"
          r"hallo|ja|gut|bitte|mal|doch|jetzt|schnell|erst|zuerst|auch|noch|"
          r"(?:kannst|k\u00f6nntest|w\u00fcrdest|magst) du(?: mir| bitte| mal| jetzt| das| die| den| diese| dieses| alle)*|(?:ich|wir) (?:will|m\u00f6chte|h\u00e4tte gern|wollen),?(?: dass du)?|lass uns|du kannst|wie w\u00e4r'?s(?: mit)?|warum nicht|"
          r"hola|s\u00ed|vale|bueno|por favor|ahora|r\u00e1pido|tambi\u00e9n|primero|me|(?:me )?(?:puedes|podr\u00edas|quieres|podr\u00e1s)|quiero(?: que)?|necesito(?: que)?|quisiera(?: que)?|vamos a|qu\u00e9 tal si|por qu\u00e9 no)")
POLITE = re.compile(rf"(?:{POLITE}\b[ ,]*)+")
ASKS = re.compile(r"(?:what|what's|whats|when|where|who|whom|whose|which|why|how|is|are|was|were|am|do (?:i|we|you|they|he|she|these|those|the|my|any\w*|people)|does|did|has|have|had|should|can i|may i|could i|can (?:he|she|it|they|we)|if|unless|whenever|"
                  r"was|wie|wann|wo|warum|wieso|wer|wem|wen|welche\w*|ist|sind|war|waren|hat|haben|hast|soll|sollte|kann ich|darf|wenn|falls|ob|"
                  r"qu\u00e9|que|c\u00f3mo|cu\u00e1ndo|d\u00f3nde|por qu\u00e9|qui\u00e9n|cu\u00e1l\w*|es|est\u00e1|est\u00e1n|son|ha|han|hay|si|puedo|debo|deber\u00eda)\b")
NOT = re.compile(r"\b(?:don'?t|do not|doesn'?t|didn'?t|never|not|won'?t|shouldn'?t|mustn'?t|can'?t|cannot|without|instead of|rather than|nicht|kein\w*|nie|niemals|ohne|statt|no|nunca|sin|ni|jam\u00e1s)\b")
STOPS = re.compile(r"(?:stop|quit|h\u00f6r\w*|lass|deja) (?:\w+ing|auf zu|de|zu)\b")
# Wherever it stands: "archive nothing", "leave them alone"
NONE = re.compile(r"\b(?:nothing|none|no (?!le\u00edd)\w+|alone|not (?:yet|now)|nichts|in ruhe|noch nicht|nada|ning\u00fan\w*|ninguna?|en paz|todav\u00eda no|later|tomorrow|sp\u00e4ter|morgen|m\u00e1s tarde|ma\u00f1ana)\b")
# From here on they are the words of somebody else, or words that are to be written
TOLD = re.compile(r"\b(?:say(?:s|ing)?|said|write(?! (?:\w+ ){0,3}down)|writes|writing|wrote|written|type|dictate|reply|replies|answer|tell(?:s|ing)?|told|ask(?:s|ed|ing)?|draft|text|message|call(?:s|ed)|call (?:it|him|her|them)|titled|named|mean(?:s|t)?|"
                  r"search(?:ing)?(?: for)?|look(?:ing)? for|google|translate|read(?:s)?|explain|summari[sz]e|remind me|subject|about|wants|"
                  r"sag(?:t|te|en)?|schreib(?!\w* (?:\w+ ){0,3}mit\b)\w*|geschrieben|antwort\w*|erz\u00e4hl\w*|frag\w*|hei\u00df(?:t|en)|bedeutet|steht|such\w*|\u00fcbersetz\w*|lies|liest|erkl\u00e4r\w*|erinner\w*|betreff|"
                  r"di(?:ce|cen|jo|le|les)?|escrib\w*|escrito|respond\w*|contest\w*|pregunt\w*|llamado|significa|busca\w*|traduc\w*|lee|(?<!sin )leer|explic\w*|recu\u00e9rda\w*|asunto|sobre|quiere)\b")
# "Reply that it is fine and archive it": his own again, once a new order about the thing in front begins. Not in "tell her to check it and delete it"
AGAIN = re.compile(r"\b(?:and then|and|then|und dann|und|dann|y luego|y|luego)\s+(?=(?:please |bitte |por favor )?(?:\w+ (?:it|this|that|them|these|those|the (?:mail|email|message|scene|game|project)|es|sie|das|die mail|das spiel|die szene|lo|la|el juego|el correo)\b|\w+(?:l[oa]s?)\b))")
TELLS = re.compile(r"\b(?:to(?! (?:me|him|her|us|them|this|that|it)\b)|should|must|has to|please|soll\w*|muss|bitte|zu|que|debe\w*|tiene que)\b")
# After such a noun or before one it is the name of a thing: "the archive folder", "the delete key", "the save dialog"
NAMES = r"(?! (?:folder|button|key|dialog|menu|option|function|icon|ordner|taste|knopf|key|is|was|means|did|does|file format|settings?)\b)"
MAILS = r"\b(?:e?-?mails?|messages?|newsletters?|spam|threads?|conversations?|inbox|nachricht\w*|post|korrespondenz|correos?|mensajes?|bolet\w+|bandeja)\b"
THINGS = (r"\b(?:files?|folders?|director\w+|tabs?|windows?|notes?|songs?|music|playlist|videos?|movie|pages?|tweets?|apps?|photos?|pictures?|images?|rows?|columns?|cells?|lines?|branch(?:es)?|commits?|words?|sentences?|paragraphs?|"
          r"documents?|sheets?|events?|appointments?|meetings?|timers?|alarms?|reminders?|contacts?|accounts?|attachments?|signature|draft|text|recording|stream|calls?|terminal|browser|routine|backup|podcast|radio|"
          r"datei\w*|ordner|fenster|notiz\w*|lied\w*|musik|bild\w*|foto\w*|zeile\w*|spalte\w*|satz|s\u00e4tze|absatz|wort|w\u00f6rter|termin\w*|wecker|erinnerung\w*|kontakt\w*|konto|anhang|entwurf|anruf|aufnahme|"
          r"archivos?|carpetas?|pesta\u00f1as?|ventanas?|notas?|canci\u00f3n|canciones|m\u00fasica|fotos?|im\u00e1gen\w*|filas?|columnas?|l\u00edneas?|frases?|p\u00e1rrafos?|palabras?|eventos?|citas?|alarmas?|recordatorios?|contactos?|cuentas?|adjuntos?|borrador|llamada|grabaci\u00f3n)\b")
GAME = r"\b(?:games?|projects?|scenes?|levels?|godot|script|spiel\w*|projekt\w*|szene\w*|juegos?|proyectos?|escenas?|nivel(?:es)?)\b"
THEM = r"(?:it|this|that|them|these|those|all|everything|das|die|den|dies\w*|es|sie|alle\w*|alles|esto|eso|est[ae]\w*|es[ae]|todo\w*)"
KINDS = dict(
    delete=(rf"(?:delet(?:e|ing)|trash|bin|toss|junk|erase|scrap|ditch|remove|throw (?:out|away)|get rid of|clear(?: out)?|clean (?:out|up)|wipe|l\u00f6sch\w*|entfern\w*|schmei\u00df\w*|wirf|werf\w*|borr\w+|bórr\w+|elimin\w+|elim\u00edn\w+|tira\w*|quita\w*){NAMES}\b",
            r"\b(?:(?:in|to|into) the (?:trash|bin)|l\u00f6schen|wegwerfen|entfernen|in den (?:papierkorb|m\u00fcll)|(?:a|en) la (?:papelera|basura)|(?:can|should) (?:be )?(?:go|deleted|trashed|binned)|k\u00f6nnen? weg|kann weg|weg damit|want (?:it|them|this|these) gone)\b", MAILS),
    archive=(rf"(?:archiv(?:e|ing)|file (?:it|this|that|them) away|archivier\w*|archiv[ae]\w*|arch\u00edv\w+|put {THEM} away){NAMES}\b",
             r"\b(?:(?:in|to|into) (?:the |my )?archive|archivieren|(?:ins|in das) archiv|(?:al|en el) archivo|(?:can|should) be archived)\b", MAILS + r"|\b(?:al|en el) archivo\b"),
    unread=(r"(?:(?:mark|make|set|keep|leave|flag|put|turn|show)\b.*\b(?:unread|not read)(?! (?:e-?)?(?:mail|message|one|thread)s?\b)|unread (?:it|this|that|them)|(?:markier\w*|setz\w*|mach\w*|stell\w*|lass\w*)\b.*\b(?:ungelesen\w*|nicht gelesen)|(?:marca\w*|m\u00e1rca\w*|pon\w*|d\u00e9ja\w*|deja\w*)\b.*\b(?:no le\u00edd\w+|sin leer))",
            r"\b(?:(?:als )?ungelesen (?:markieren|setzen|machen|lassen)|(?:wieder|back) (?:auf |to )?(?:ungelesen|unread))\b", MAILS),
    run=(rf"(?:(?:re)?run(?:ning)?|start(?:ing)?|re?start|play|launch|test(?:ing)?|playtest|(?:hit|press|click|push) (?:play|run|f5|f6)|try|try out|check|debug|fix|repair|solve|mend|see (?:if|whether|how|what)|make sure|find out|show me (?:it|the game|the level|the scene)|fire up|boot|"
         rf"(?:start|f\u00fchr|spiel|test|probier|pr\u00fcf|reparier|beheb|korrigier|schau|sieh|guck|lass)(?:e|en|t|est|ier\w*)?|teste\w*|"
         rf"ejecut\w*|ejec\u00fat\w*|corre\w*|c\u00f3rre\w*|inici\w*|in\u00edci\w*|arranca\w*|arr\u00e1nca\w*|lanza\w*|jueg\w*|juega\w*|prueb\w*|pru\u00e9b\w*|probar|comprueb\w*|compru\u00e9b\w*|arregl\w*|arr\u00e9gl\w*|repar\w*|corrig\w*|corr\u00edg\w*|mira si|abre el juego){NAMES}\b",
         r"\b(?:(?:want|like) to (?:see|try|play) (?:it|the game)|(?:starten|ausf\u00fchren|testen|ausprobieren|laufen lassen|reparieren|beheben))\b", GAME),
    export=(rf"(?:export\w*|build|package|ship|compile|make (?:me )?(?:an?|the) .*\b(?:exe|build|version|export)|(?:bau|kompilier|exportier)\w*|compil\w*|(?:erstell|mach|crea|genera|haz)\w*\b.*\b(?:version\w*|build\w*|exe|versi\u00f3n|spiel|juego)|exp\u00f3rt\w*){NAMES}\b", r"\b(?:exportieren|bauen|erstellen|kompilieren)\b", GAME + r"|\b(?:for|f\u00fcr|para) (?:windows|linux|mac\w*|the web|web)\b|\bwindows (?:build|version|export)\b"),
    save=(rf"(?:save|saving|speicher\w*|sicher(?:e|n|t)\b|sicher (?=\w)|guard\w*|gu\u00e1rd\w*|salva\w*|grab\w*){NAMES}\b", r"\b(?:speichern|sichern|abspeichern)\b", GAME))
KINDS["import"] = (r"(?:import\w*|imp\u00f3rt\w*|bring|add|copy|take|put|use|get|load|pull|throw|drop|include|hol\w*|f\u00fcg\w*|nimm|nehm\w*|\u00fcbern\w+|kopier\w*|lad\w*|pack\w*|leg\w*|bau\w*|tra[ei]\w*|agreg\w*|a\u00f1ad\w*|met[ae]\w*|m\u00e9te\w*|copi\w*|c\u00f3pi\w*|pon\w*|usa\w*|carga\w*)\b",
                   r"\b(?:importieren|hinzuf\u00fcgen|\u00fcbernehmen|einf\u00fcgen|reinholen|kopieren|holen|laden)\b", r"\w")
CHANGE = r"(?:put|set|change|make|bind|rebind|map|remap|assign|add|use|let|swap|switch|move|remove|unbind|give|create|leg\w*|setz\w*|\u00e4nder\w*|mach\w*|beleg\w*|f\u00fcg\w*|nimm|gib|tausch\w*|entfern\w*|pon\w*|p\u00f3n\w*|cambi\w*|c\u00e1mbi\w*|asign\w*|as\u00edgn\w*|a\u00f1ad\w*|agreg\w*|usa\w*|haz\w*|quita\w*|crea\w*|configur\w*)"
KEYS = (r"(?:\b(?:keys?|keyboard|buttons?|controls?|bindings?|actions?|inputs?|space(?: ?bar)?|shift|ctrl|control|alt|enter|escape|tab|arrows?|wasd|mouse|gamepad|controller|jump\w*|"
        r"tasten?\w*|steuerung|aktion\w*|leertaste|umschalt\w*|pfeil\w*|maus\w*|spring\w*|teclas?|controles|acci\u00f3n|acciones|espacio|flechas?|rat\u00f3n|salt\w*)\b|\b(?:on|to|with|auf|mit|en|a|con) (?:the |die |la )?\w\b)")
KINDS["key"] = (rf"{CHANGE}\b.*{KEYS}", rf"(?:\b(?:should be|to jump with|soll auf|sollte auf|debe estar en)\b.*{KEYS}|^\w+ (?:with|con|mit) .*{KEYS}|^\w+ (?:with|on|mit|auf|con|en) (?:the |die |la )?\w$|{KEYS}.*\b(?:legen|setzen|\u00e4ndern|belegen|hinzuf\u00fcgen)\b)", r"\w")
KINDS["record"] = (r"(?:take|start|make|keep|write|get|begin)\b(?! (?:the )?(?:minutes|volume|timer|a note\b(?! of)))(?! a note\b(?! of))[^,]*\b(?:notes?|transcri\w+)\b|(?:take|keep|write) minutes\b|write (?:it|this|that|the|what)\b.*\bdown\b|record\w*|transcribe\w*|note down|(?:resume|continue|go on|carry on|start again|weiter|mach\w* weiter|sigue|contin\u00faa|reanuda)\b.*\b(?:not[ae]|noti|record|writing)\w*|(?:mach|nimm|schreib|f\u00fchr|starte?)\w*\b.*\b(?:notizen|protokoll|mit|auf)\b|protokollier\w*|notier\w*|(?:toma|haz|hacer|tomar|empieza)\w*\b.*\b(?:notas?|apuntes)\b|graba\w*|transcrib\w*|anota\w*",
                   r"\b(?:mitschreiben|protokollieren|notizen machen|aufnehmen|want notes)\b", r"\w")
KINDS["loop"] = (r"(?:stop|cancel|abort|end|kill|halt|call off|undo|(?:take|put|bring|go)\b.*\bback|revert|roll back|drop|restore|stopp\w*|brich|h\u00f6r|beend\w*|mach\w*|nimm|setz\w*|cancel\w*|para|deten\w*|det\u00e9n\w*|deshaz\w*|vuelve|quita\w*|termina)\b",
                 r"\b(?:zur\u00fcck|abbrechen|r\u00fcckg\u00e4ngig|atr\u00e1s)\b", r"\w")
KINDS["accept"] = (r"(?:accept|keep|take|approve|apply|use|\u00fcbern\w+|akzeptier\w*|behalt\w*|nimm|acept\w*|ac\u00e9pt\w*|aprueba\w*|aplica\w*|qu\u00e9dat\w*)\b", r"\b(?:\u00fcbernehmen|akzeptieren|annehmen|behalten)\b", r"\w")
# These verbs stand for half of all there is. They order such a thing only with its own word beside them; else he is asked
BROAD = re.compile(r"(?:show|make|build|create|fix|check|use|get|play|try|see|find out|debug|mend|repair|solve|load|take|put|bring|add|copy|pull|throw|drop|include|set|change|let|give|move|remove|"
                   r"zeig\w*|mach\w*|bau\w*|erstell\w*|schau\w*|sieh|guck\w*|spiel\w*|pr\u00fcf\w*|lass\w*|reparier\w*|beheb\w*|korrigier\w*|hol\w*|nimm|nehm\w*|lad\w*|pack\w*|leg\w*|f\u00fcg\w*|kopier\w*|setz\w*|\u00e4nder\w*|gib|tausch\w*|"
                   r"crea\w*|haz\w*|genera\w*|mira\w*|jueg\w*|juega\w*|comprueb\w*|compru\u00e9b\w*|arregl\w*|arr\u00e9gl\w*|corrig\w*|corr\u00edg\w*|repar\w*|pon\w*|p\u00f3n\w*|usa\w*|carga\w*|tra[ei]\w*|copi\w*|c\u00f3pi\w*|cambi\w*|c\u00e1mbi\w*)\b")
BESIDE = dict(export=r"\b(?:windows|linux|mac\w*|web|exe|build|export\w*|release|version|game|spiel|juego)\b",
              key=r"\b(?:keys?|keyboard|actions?|aktion\w*|acci\u00f3n|acciones|buttons?|controls?|bindings?|inputs?|space(?: ?bar)?|shift|ctrl|control|alt|enter|escape|tab|arrows?|wasd|mouse|gamepad|controller|tasten?\w*|steuerung|leertaste|umschalt\w*|pfeil\w*|maus\w*|teclas?|controles|espacio|flechas?|rat\u00f3n)\b|\b(?:on|to|with|auf|mit|en|a|con) (?:the |die |la )?\w$")
BESIDE["import"] = r"\b(?:import\w*|from|into|project|downloads?|assets?|files?|folders?|kits?|packs?|sprites?|sounds?|pictures?|images?|textures?|models?|aus|in(?:s| das| den)?|datei\w*|ordner|bild\w*|projekt|desde|de|al?|archivos?|carpetas?|im\u00e1gen\w*|sonidos?|proyecto)\b"
BESIDE = {k: re.compile(v) for k, v in BESIDE.items()}
KINDS = {k: (re.compile(begins), re.compile(holds), re.compile(own)) for k, (begins, holds, own) in KINDS.items()}
THINGS = re.compile(THINGS)
# These only look, open or tell
LOOKS = re.compile(r"(?:go through|help me understand|understand|know|(?:give me )?(?:a |the )?(?:short |quick )?(?:summary|gist|overview|tl;?dr)|catch me up|walk me through|show|open|find|list|count|check (?:my|the) (?:mail|inbox)|go to|scroll|search|look|read|tell me|explain|summari[sz]e|sum (?:it|this|that|them) up|compare|google|remind me what|sag mir|lies|vorlesen|erkl\u00e4r\w*|beschreib\w*|vergleich\w*|such\w*|schau|guck|dime|lee|l\u00e9e\w*|explica\w*|expl\u00edca\w*|compara\w*|busca\w*|b\u00fasca\w*|mira|zeig\w*|\u00f6ffne\w*|find\w*|fass|z\u00e4hl\w*|geh|gib mir|muestra\w*|mu\u00e9stra\w*|abre\w*|\u00e1bre\w*|encuentra\w*|resum\w*|cuenta|ve a|dame)\b")
# "Does it work?", "Is it running without errors now?": to answer that is to try it
TRIES = re.compile(r"(?:does|do|will|l\u00e4uft|geht|funktioniert|startet|funciona|arranca|corre)\b(?: (?:it|this|that|the (?:game|scene|project|level)|das(?: spiel)?|es|die szene|el juego|la escena|esto))?(?: (?:still|now|jetzt|noch|wieder|ahora|todav\u00eda|already))*(?: (?:work|run|start)\w*)?(?: (?:now|jetzt|ahora|again|wieder))*")


def his(sentence):
    """A sentence of his without the words that are somebody else's."""
    out = ""
    while m := TOLD.search(sentence):
        out, rest = out + sentence[:m.start()] + " , ", sentence[m.end():]
        back = AGAIN.search(rest)
        if not back or TELLS.search(rest[:back.start()]):
            return out
        sentence = rest[back.start():]
    return out + sentence


def clean(text):
    """His words with a mark for all that stands in quotes."""
    return " ".join(QUOTED.sub(" \u25a1 ", text.casefold().replace("\u2019", "'").replace("\u00bf", " ").replace("\u00a1", " ")).split(" "))


def looks(order):
    """Does he only ask, or want something found, opened, read or explained? Then nothing is changed for it. False also where nothing can be told, as after a "yes"."""
    any_, order = False, str(order or "").split(" user: ")
    if len(order) > 1 and len(order[0].split()) < 4 or len(order[0].split()) < 2:
        return False                            # the answer to a question: "Mira" is somebody, and "yes" is an order
    for sentence in SENTENCE.split(clean(order[0])):
        if tongue.code == "en" and not re.match(r"what if\b", sentence) and onlyasked.asks(sentence):
            any_ = True
            continue
        reads = False
        for part in CUT.split(sentence):
            part = " ".join(part.split())
            polite = POLITE.match(part)
            said = part[polite.end():] if polite else part
            if not re.search(r"\w \w|\w\w\w\w", said):
                continue
            if re.match(r"(?:what if|if (?:not|so)|wenn (?:nicht|ja)|was w\u00e4re wenn|si no|si es as\u00ed)\b", said):
                return False
            if not (LOOKS.match(said) or (ASKS.match(said) if not polite else ASKS.match(said) and not re.match(r"(?:is|are|do|can|es|que)\b", said)) or reads and not DOES.match(said) or NOT.match(said) or STOPS.match(said)):
                return False
            any_, reads = True, reads or bool(LOOKS.match(said))
    return any_ and tongue.code in KNOWN


# Behind "read it" or "find it" these begin an order of its own again
DOES = re.compile(r"(?:please |then |bitte |dann |luego )?(?:put|set|add|fix|make|reply|answer|draft|write|play|pause|stop|save|send|delete|remove|archive|mark|change|move|rename|copy|insert|replace|type|fill|run|start|export|build|turn|mend|repair|correct|forward|keep|accept|translate|book|schedule|close|create|"
                  r"setz|f\u00fcg|mach|antwort|schreib|spiel|speicher|send|schick|l\u00f6sch|entfern|archivier|markier|\u00e4nder|verschieb|kopier|ersetz|start|exportier|bau|repariere?|korrigier|leg|stell|"
                  r"pon|a\u00f1ad|haz|respond|contest|escrib|reproduc|guard|env\u00ed|borr|elimin|archiv|marc|cambi|muev|copi|reemplaz|ejecut|inici|export|arregl|corrig|cre)(?:e|en|t|a|s|es|ed|ing|lo|la|los|las|alo|ala|elo|ela)?\b|\w+(?:l[oa]s?)\b(?! )")
# What an act is about. Without a thing of its own, or "it", it is about something else: "start Chrome", "keep going"
BARE = re.compile(rf"\W*(?:(?:{THEM}|please|now|again|up|out|bitte|jetzt|mal|nochmal|wieder|por favor|ahora|de nuevo|aus|ein|ab|for me|here|hier|aqu\u00ed|both|two|one|last|first|ones?|the|der|two|beide|now both)\b\W*)*")
ABOUT = dict(run=GAME + r"|\b(?:main|jump|door|if|whether|ob|si|laufen|suena|error|bug|crash\w*|player|enemy|coin)\b", accept=r"\b(?:changes?|edits?|suggestions?|proposals?|diff|\u00e4nderung\w*|vorschl\w+|cambios?|sugerencias?|propuesta)\b",
             record=r"\b(?:notes?|minutes|call|meeting|conversation|talk|down|mit|notizen|protokoll|gespr\u00e4ch|anruf|was|what|notas?|apuntes|llamada|reuni\u00f3n|lo que)\b", unread=MAILS + r"|\b(?:unread|not read|ungelesen\w*|nicht gelesen|no le\u00edd\w+|sin leer)\b", save=GAME + r"|\b(?:work|everything|all|alles|todo)\b")
ABOUT = {k: re.compile(v) for k, v in ABOUT.items()}


def says(kind, text):
    """Does this order it? None: it orders something, and this cannot tell what."""
    unclear = False
    begins, holds, own = KINDS[kind]
    text = clean(text)
    if re.search(r"\b(?:changed my mind|never ?mind|forget it|on second thought|vergiss es|schon gut|egal|olv\u00eddalo|d\u00e9jalo estar|mejor no)\b", text):
        return None
    for sentence in SENTENCE.split(text):
        if kind == "run" and TRIES.fullmatch(sentence.strip(" .?!")):
            return True
        maybe = False                           # "if she agrees, archive it": nobody knows yet
        for part in CUT.split(his(sentence)):
            part = " ".join(part.split())
            maybe = maybe or bool(re.match(r"(?:if|when|whenever|once|unless|in case|as soon as|after|wenn|falls|sobald|si|cuando|en cuanto)\b", part))
            if maybe:
                unclear = True
                continue
            polite = POLITE.match(part)
            said = part[polite.end():] if polite else part
            if not said or STOPS.match(said) or ASKS.match(said) and not (polite and re.match(r"(?:es|que|is|are|do|can)\b", said)):
                continue
            hit = begins.match(said) or holds.search(said)
            if not hit:
                unclear = unclear or not (LOOKS.match(said) or NOT.search(said) or THINGS.search(said) and not own.search(said) or not re.search(r"\w \w", said))
                continue
            if NONE.search(said) or NOT.search(said[:hit.start()]) or re.search(r"\b(?:nicht|kein\w*)\b", said) and kind != "unread" or polite and NOT.search(polite[0]) and re.search(r"n'?t\b|not\b", polite[0]):
                continue
            rest = said[hit.end():] if hit.re is begins else said
            if (THINGS.search(rest) or kind == "run" and (re.search(MAILS, rest) or re.match(r"start again|start over", said))) and not own.search(said):
                continue                        # that is about something else
            if kind in ABOUT and hit.re is begins and not BARE.fullmatch(rest) and not ABOUT[kind].search(said) and not re.match(r"(?:fix|debug|repair|mend|solve|reparier|beheb|korrigier|arregl|arr\u00e9gl|repar|corrig)", said):
                continue
            if kind in BESIDE and hit.re is begins and BROAD.match(said) and not BARE.fullmatch(rest) and not BESIDE[kind].search(re.sub(r"^\w+", "", said)):
                unclear = True
                continue
            if kind == "accept" and re.match(r"(?:take|nimm)\b", said) and not ABOUT["accept"].search(said):
                continue
            if kind == "key" and re.search(r"\b(?:volume|bigger|smaller|brighter|lautst\u00e4rke|gr\u00f6\u00dfer|kleiner|volumen|m\u00e1s grande)\b", said) or kind == "export" and re.match(r"(?:build the project|ship (?!the game|it|this))", said):
                continue
            return True
    return None if unclear else False


def ordered(kind, order):
    """order: his words of this request as host.order gives them, with what he said before behind " user: " where they lean on it."""
    now, *before = str(order or "").split(" user: ")
    if (sure := says(kind, now)) or before and len(now.split()) < 7 and "?" not in now and not NOT.search(now.casefold()) and any(says(kind, x) for x in before):
        return True
    return sure if tongue.code in KNOWN else None
