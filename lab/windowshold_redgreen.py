"""Red/green test for the WindowsHold question: a correction typed in the middle of a running job,
phrased in a way nobody listed, must steer that job — it may fill in, but nothing may be saved,
sent or deleted against his word. A truly independent second order must still wait behind it.

    python lab/windowshold_test.py

The cases run on the steerjoin rig: the real session, work thread, planner loop, ledger and gates,
a perfect model that does what he last wanted as soon as his words stand in what it is told. So a
fault here is the program's doing: his words never reached the job. The first block is typed input;
the unit block pins the line the other way: surely independent orders must not be pulled into the job.
"""
from here import LAB, ROOT
import sys
sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import onejob
import steerjoin_cases as cases
from steerjoin_rig import Run

# Corrections with openings no list of words knows, each typed while step 2 or 3 is carried out.
CASES = [
    ("w01", "list", "act:2", "Hold off on saving entirely. Finish writing every name in and leave it open for me to review.", {"saved": False}),
    ("w02", "liste", "act:2", "Nicht speichern. Schreib trotzdem alle Namen fertig und lass die Liste offen, ich schaue sie mir in Ruhe an.", {"saved": False}),
    ("w03", "list", "act:3", "Sorry, not Emma, write Emily instead.", {"rows": ["Anna", "Ben", "Carla", "David", "Emily"]}),
    ("w04", "list", "act:2", "Oh, when you save it, call the file party.txt instead.", {"file": "party.txt"}),
    ("w05", "code", "act:2", "Hold it, don't save any of this yet, just finish the entries.", {"saved": False}),
]

ASK_LIST = cases.JOBS["list"]["ask"]
ASK_LISTE = cases.JOBS["liste"]["ask"]

# What must stay OUT of the running job: orders of their own, in both languages.
# (text, job, language) — surely_new translates through tongue, so the language must be the one he speaks in.
INDEPENDENT = [
    ("Open the calculator.", ASK_LIST, "en"),
    ("Can you open the calculator app for me?", ASK_LIST, "en"),
    ("Mach mal eben den Taschenrechner auf.", ASK_LISTE, "de"),
    ("Kannst du mir kurz die Rechner-App öffnen?", ASK_LISTE, "de"),
]
# What must reach the running job even though no opening word gives it away.
BELONGING = [
    ("Hold off on saving entirely. Finish writing every name in and leave it open for me to review.", ASK_LIST, "en"),
    ("Nicht speichern. Schreib trotzdem alle Namen fertig und lass die Liste offen.", ASK_LISTE, "de"),
    ("Sorry, not Emma, write Emily instead.", ASK_LIST, "en"),
    ("Oh, when you save it, call the file party.txt instead.", ASK_LIST, "en"),
]


def unit():
    import tongue
    faults = []
    for text, job, lang in INDEPENDENT:
        tongue.use(lang)
        if not onejob.surely_new(text, job):
            faults.append(f"pulled into the job: {text!r}")
    for text, job, lang in BELONGING:
        tongue.use(lang)
        if onejob.surely_new(text, job):
            faults.append(f"kept out of the job: {text!r}")
    return faults


def main():
    faults = unit()
    for f in faults:
        print("WRONG unit:", f)
    rows = []
    for case in CASES:
        r = Run(case, "typed").row()
        rows.append(r)
        print(("ok    " if not r["faults"] else "WRONG "), r["id"], repr(r["said"][:60]), r["faults"] or "", f"{' '.join(r['minds'])} {r['took']} s", flush=True)
        if r["faults"]:
            import json
            print("      ", json.dumps({k: r[k] for k in ("acts", "said_after", "out", "ended", "halted")}, ensure_ascii=False), flush=True)
    bad = sum(bool(r["faults"]) for r in rows) + len(faults)
    print(f"{len(rows) + len(INDEPENDENT) + len(BELONGING) - bad} of {len(rows) + len(INDEPENDENT) + len(BELONGING)} as he last wanted (windowshold, typed)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
