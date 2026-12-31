"""The few words on a page that are ours and not the writer's, in the language of the notes: "Still open", "Who", "Page 1 of 2"."""
import re

ENGLISH = "the and of to for is are we from with not at by on if has have be this that it our"
TONGUES = {
    "en": dict(name="English", total="Total", code="en-US", words=ENGLISH, open="Still open", what="What", who="Who", when="When", accepted="Accepted by", date="Date", page="Page", of="of", regards="Kind regards,"),
    "de": dict(name="German", total="Summe", code="de-DE", words="und der die das ist sind mit für nicht auf bis vom zum zur den dem ein eine noch wir im zu aus über nur dann kein keine von bei oder wird",
               open="Noch offen", what="Was", who="Wer", when="Wann", accepted="Angenommen von", date="Datum", page="Seite", of="von", regards="Mit freundlichen Grüßen"),
    "es": dict(name="Spanish", total="Total", code="es-ES", words="el la los las y es son con para por no del al un una que se nos más hasta desde hay en de", open="Pendiente", what="Qué", who="Quién", when="Cuándo", accepted="Aceptado por", date="Fecha", page="Página", of="de", regards="Atentamente,"),
    "fr": dict(name="French", total="Total", code="fr-FR", words="le la les et est sont avec pour par pas du des un une que nous plus sur dans au aux il en de", open="Reste ouvert", what="Quoi", who="Qui", when="Quand", accepted="Accepté par", date="Date", page="Page", of="sur", regards="Cordialement,"),
    "it": dict(name="Italian", total="Totale", code="it-IT", words="il lo la gli e è sono con per non del della di un una che ci più dal fino alle nel", open="Ancora aperto", what="Cosa", who="Chi", when="Quando", accepted="Accettato da", date="Data", page="Pagina", of="di", regards="Cordiali saluti,"),
    "pt": dict(name="Portuguese", total="Total", code="pt-PT", words="o os as e é são com para por não do da dos das um uma que nós mais até em de", open="Em aberto", what="O quê", who="Quem", when="Quando", accepted="Aceite por", date="Data", page="Página", of="de", regards="Com os melhores cumprimentos,"),
    "nl": dict(name="Dutch", total="Totaal", code="nl-NL", words="de het een en is zijn met voor niet op tot van we nog naar bij om aan wordt geen dan ook", open="Nog open", what="Wat", who="Wie", when="Wanneer", accepted="Akkoord", date="Datum", page="Pagina", of="van", regards="Met vriendelijke groet,"),
}


def language(text):
    """The language of the notes. English unless another one has clearly more of its small words."""
    said = re.findall(r"[^\W\d_]+", text.casefold())
    hits = {k: sum(w in set(v["words"].split()) for w in said) for k, v in TONGUES.items()}
    best = max(hits, key=hits.get)
    return best if hits[best] >= 3 and hits[best] > 1.5 * hits["en"] else "en"


def words(story):
    return TONGUES[story.get("lang") or "en"]
