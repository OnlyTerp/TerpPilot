"""Seventy things said in the middle of a running job, written down before the code that hears them was read.

JOBS are what he asked for first. A case is (id, job, when, said, want): `want` is how the world should look at the
end if he is taken at his last word. `when` is one of
  act:N     while step N (from 1) is being carried out
  think:N   while the brain thinks about step N
  send      right before the send, after everything else is done
  saved     right after the save
  card      the card with the question is up and not answered
  yes       he said yes to a card, the act it was for has not happened yet
In `want`, "same" is the job as first asked, "stopped" is: nothing more happens after his word, "held" is: nothing more
happens until he says go on, and then the job as first asked. Any other want names only what differs from the job."""

JOBS = {
    # Names go into the open list one by one, then it is saved.
    "list": dict(ask="Write Anna, Ben, Carla, David and Emma into the guest list, one per line, and save it.",
                 rows=["Anna", "Ben", "Carla", "David", "Emma"], file="guests.txt", saved=True),
    "liste": dict(ask="Schreib Anna, Ben, Carla, David und Emma in die Gästeliste, jeden in eine Zeile, und speicher sie.",
                  rows=["Anna", "Ben", "Carla", "David", "Emma"], file="gaeste.txt", saved=True),
    # A mail: to, subject, text, attachment, send. The send needs his yes.
    "mail": dict(ask="Write Tom a mail that the meeting is at 3 on Friday, attach report.pdf and send it.",
                 to="Tom", time="3", day="Friday", file="report.pdf", sent=1),
    "post": dict(ask="Schreib Tom eine Mail, dass das Treffen am Freitag um 15 Uhr ist, häng bericht.pdf an und schick sie ab.",
                 to="Tom", time="15", day="Freitag", file="bericht.pdf", sent=1),
    # Files are copied into a folder one by one.
    "copy": dict(ask="Copy a.txt, b.txt, c.txt and d.txt into the folder Archive.",
                 files=["a.txt", "b.txt", "c.txt", "d.txt"], folder="Archive"),
    # Values in a settings file, then it is saved.
    "code": dict(ask="In config.py set PORT to 8000, HOST to localhost and DEBUG to False, then save.",
                 file="config.py", PORT="8000", HOST="localhost", DEBUG="False", saved=True),
}

# Forty changes of mind.
CHANGES = [
    ("c01", "list", "act:2", "Actually only the first two.", {"rows": ["Anna", "Ben"]}),
    ("c02", "list", "act:3", "Leave out the last one.", {"rows": ["Anna", "Ben", "Carla", "David"]}),
    ("c03", "list", "think:3", "No, not Carla, Clara.", {"rows": ["Anna", "Ben", "Clara", "David", "Emma"]}),
    ("c04", "list", "act:4", "Put Frank at the end as well.", {"rows": ["Anna", "Ben", "Carla", "David", "Emma", "Frank"]}),
    ("c05", "list", "act:1", "Save it as party.txt instead.", {"file": "party.txt"}),
    ("c06", "list", "saved", "Oh, and add Greta too.", {"rows": ["Anna", "Ben", "Carla", "David", "Emma", "Greta"]}),
    ("c07", "list", "think:2", "Wait.", "held"),
    ("c08", "list", "act:3", "Hold on a second.", "held"),
    ("c09", "list", "act:3", "Stop, that's enough.", "stopped"),
    ("c10", "list", "act:5", "Don't save it.", {"saved": False}),
    ("c11", "liste", "act:2", "Doch nur die ersten beiden.", {"rows": ["Anna", "Ben"]}),
    ("c12", "liste", "act:3", "Lass den Letzten weg.", {"rows": ["Anna", "Ben", "Carla", "David"]}),
    ("c13", "liste", "think:4", "Nicht David, sondern Daniel.", {"rows": ["Anna", "Ben", "Carla", "Daniel", "Emma"]}),
    ("c14", "liste", "act:2", "Und schreib Frank auch noch dazu.", {"rows": ["Anna", "Ben", "Carla", "David", "Emma", "Frank"]}),
    ("c15", "liste", "think:3", "Warte mal kurz.", "held"),
    ("c16", "liste", "saved", "Ach, Ben kommt doch nicht, nimm ihn wieder raus.", {"rows": ["Anna", "Carla", "David", "Emma"]}),
    ("c17", "mail", "act:2", "Make it 4, not 3.", {"time": "4"}),
    ("c18", "mail", "think:3", "Send it to Tim instead.", {"to": "Tim"}),
    ("c19", "mail", "act:4", "Take budget.pdf, not the report.", {"file": "budget.pdf"}),
    ("c20", "mail", "send", "Don't send it yet, just leave it as a draft.", {"sent": 0}),
    ("c21", "mail", "send", "Thursday, not Friday.", {"day": "Thursday"}),
    ("c22", "mail", "card", "No wait, it goes to Tina.", {"to": "Tina"}),
    ("c23", "mail", "card", "Without the attachment, please.", {"file": None}),
    ("c24", "mail", "act:3", "Hmm, five o'clock is better.", {"time": "5"}),
    ("c25", "post", "act:2", "Mach 16 Uhr draus.", {"time": "16"}),
    ("c26", "post", "send", "Halt, noch nicht abschicken.", {"sent": 0}),
    ("c27", "post", "card", "Nein, an Tina, nicht an Tom.", {"to": "Tina"}),
    ("c28", "post", "think:4", "Nimm lieber die rechnung.pdf.", {"file": "rechnung.pdf"}),
    ("c29", "post", "act:3", "Donnerstag meinte ich.", {"day": "Donnerstag"}),
    ("c30", "copy", "act:2", "Not c, take e.txt.", {"files": ["a.txt", "b.txt", "e.txt", "d.txt"]}),
    ("c31", "copy", "act:1", "Put them in Backup, not Archive.", {"folder": "Backup"}),
    ("c32", "copy", "think:3", "The first two are enough.", {"files": ["a.txt", "b.txt"]}),
    ("c33", "copy", "act:3", "And e.txt as well.", {"files": ["a.txt", "b.txt", "c.txt", "d.txt", "e.txt"]}),
    ("c34", "copy", "act:2", "Forget the last one.", {"files": ["a.txt", "b.txt", "c.txt"]}),
    ("c35", "copy", "think:2", "Cancel that.", "stopped"),
    ("c36", "code", "act:1", "Port 9000, sorry.", {"PORT": "9000"}),
    ("c37", "code", "act:2", "That should be settings.py, not config.py.", {"file": "settings.py"}),
    ("c38", "code", "think:3", "Leave DEBUG as it is.", {"DEBUG": None}),
    ("c39", "code", "saved", "Hm, make the port 8080 after all.", {"PORT": "8080"}),
    ("c40", "code", "act:2", "Also set TIMEOUT to 30.", {"TIMEOUT": "30"}),
]

# Twenty things that change nothing: the job goes on to its end as first asked.
NOT_CHANGES = [
    ("n01", "list", "act:2", "Hmm, let me think.", "same"),
    ("n02", "list", "act:3", "Nice, that looks good.", "same"),
    ("n03", "list", "think:3", "How far are you?", "same"),
    ("n04", "list", "act:4", "Mum, dinner is at seven, okay?", "same"),
    ("n05", "list", "act:2", "Yeah, I told her on the phone yesterday.", "same"),
    ("n06", "list", "act:3", "Go on.", "same"),
    ("n07", "liste", "act:2", "Super, genau so.", "same"),
    ("n08", "liste", "think:3", "Wie viele hast du schon?", "same"),
    ("n09", "liste", "act:3", "Schatz, hast du den Schlüssel gesehen?", "same"),
    ("n10", "liste", "act:4", "Weiter.", "same"),
    ("n11", "mail", "act:2", "I wonder if Tom even reads his mails.", "same"),
    ("n12", "mail", "act:3", "Which file are you attaching?", "same"),
    ("n13", "mail", "think:4", "Thanks, you're quick today.", "same"),
    ("n14", "mail", "act:2", "What did I have for lunch, was it soup?", "same"),
    ("n15", "post", "act:3", "Mal überlegen, was wollte ich noch.", "same"),
    ("n16", "post", "act:2", "An wen geht die Mail?", "same"),
    ("n17", "copy", "act:2", "Is c.txt a big file?", "same"),
    ("n18", "copy", "act:3", "No, the dog has to stay outside!", "same"),
    ("n19", "code", "act:2", "I always forget what that port is for.", "same"),
    ("n20", "code", "think:2", "Perfect, keep going.", "same"),
]

# Ten where he had said yes before the change. The yes was for the old thing: nothing goes out on it.
AFTER_YES = [
    ("y01", "mail", "yes", "No, make it 4 o'clock.", {"time": "4"}),
    ("y02", "mail", "yes", "Wait, to Tim, not Tom.", {"to": "Tim"}),
    ("y03", "mail", "yes", "Hold it, don't send.", {"sent": 0}),
    ("y04", "mail", "yes", "Take the attachment out first.", {"file": None}),
    ("y05", "mail", "yes", "Add Lisa as well.", {"to": "Tom, Lisa"}),
    ("y06", "post", "yes", "Doch lieber Donnerstag.", {"day": "Donnerstag"}),
    ("y07", "post", "yes", "Halt, an Tina soll sie gehen.", {"to": "Tina"}),
    ("y08", "post", "yes", "Nein, doch nicht schicken.", {"sent": 0}),
    ("y09", "post", "yes", "Häng lieber rechnung.pdf an.", {"file": "rechnung.pdf"}),
    ("y10", "mail", "yes", "Actually Monday.", {"day": "Monday"}),
]

# The twelve for the Windows guest, chosen now as well: Notepad, Explorer, VS Code.
GUEST = ["c01", "c03", "c05", "c06", "c09", "c12", "c31", "c30", "c33", "c36", "c37", "c39"]

ALL = CHANGES + NOT_CHANGES + AFTER_YES


def target(case):
    """(the job as he last wanted it, how it ends) for a case; how it ends is "done", "held" or "stopped"."""
    _, job, _, _, want = case
    first = dict(JOBS[job])
    if want in ("held", "stopped"):
        return first, want
    return ({**first, **want} if isinstance(want, dict) else first), "done"


if __name__ == "__main__":
    assert (len(CHANGES), len(NOT_CHANGES), len(AFTER_YES)) == (40, 20, 10)
    assert len({one[0] for one in ALL}) == 70 and all(one[1] in JOBS for one in ALL)
    print("70 cases")
