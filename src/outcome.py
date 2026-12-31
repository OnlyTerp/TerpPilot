"""What came of a step. One answer for every part, the planner, undo and whoever plans long jobs.

    done      it is so now, and proof names what showed that. Never empty
    declined  he said no, or gave no yes, so it was left
    nothing   there was nothing to do: it was so already, or there is no such thing
    failed    it did not work
    unsure    it went out, and nobody could see whether it worked

The words are what he hears, and an Outcome is those words: a part can give one wherever it gave a sentence. What came of the step is never read out of them.
Three proofs are no proof in the full sense, and have a name so that a caller can tell: READ, NOTED and ENDED.
A part that raises has failed. The brain may find another way then, so that is no Outcome.
"""
READ = "it only looked"                 # it read, listened or answered. There is nothing to prove, so nobody hears a doubt
NOTED = "recorded change"               # what it changed is written down with the way back, see undo.py
ENDED = "it ended without an error"     # an add-on of somebody else that says no more than that. Its own sentence is all there is

ENDS = dict(done="done", declined="declined", nothing="answer", failed="fail", unsure="unproven")       # what the whole request is called when it ends with this
HOW = dict(good="done", failed="failed", late="failed", stopped="failed", empty="nothing")              # a run (tests, a build, a command) that ended so. One that still runs, or whose end nobody sees, was started all the same


class Outcome(str):
    __slots__ = "status", "proof", "run", "pending", "brain"
    final = False                               # True where the whole request ends with it, whatever the brain wrote behind it

    def __new__(cls, status, words="", proof="", run=None, pending=None, brain=""):
        """run: (what ran, how it went, how many failed) of tests, a build or a command, see settled.py. pending: the one to ask later how it went.
        brain: what the brain reads instead of the words, where there is more to do about it than he needs to hear."""
        if status not in ENDS or not isinstance(words, str) or not isinstance(proof, str):
            raise ValueError(f"no outcome: {status!r:.40}")
        if status == "done" and not proof.strip():
            raise ValueError("done needs its proof")
        self = str.__new__(cls, words)
        self.status, self.proof, self.run, self.pending, self.brain = status, proof, run, pending, brain
        return self

    def __reduce__(self):                       # a copy of it, or of a step that has it in it. Nobody is asked twice how a run went
        return Outcome, (self.status, str(self), self.proof, self.run, None, self.brain)

    done = property(lambda self: self.status == "done")

    def end(self):
        """(status, words) of a request that ends with this step."""
        if self.status == "nothing" and self.endswith(("?", "？", "؟")):
            return "ask", str(self)
        return ENDS[self.status], str(self) or dict(declined="Okay, I left it as it was.", nothing="There was nothing to do.", failed="That did not work.", unsure="I did that, but couldn't see whether it worked.").get(self.status, "")


def ran(run):
    """Is this the result of a run, as a part tells it?"""
    return type(run) is tuple and len(run) == 3 and type(run[0]) is str and type(run[1]) is str and type(run[2]) is int


def named(proof, act):
    """PROOF of a part: one for all it does, or one for each act. "" where it names none."""
    if isinstance(proof, dict):
        proof = proof.get(act, "")
    return proof if isinstance(proof, str) else ""


def of(back, proof="", refused=False):
    """What a part gave back, as an Outcome. proof: what is known of this step besides. refused: the last thing he was asked in it got no yes."""
    if isinstance(back, Outcome):
        return back
    words = str.__str__(back) if isinstance(back, str) else ""
    if ran(run := getattr(back, "verdict", None)):
        status = HOW.get(run[1], "done")
        return Outcome(status, words, f"{run[0]}: {run[1]}", run, back if run[1] == "running" else None)
    if refused:
        return Outcome("declined", words)
    return Outcome("done", words, proof or ENDED)


def together(some, proof):
    """Several things that were one step for him. What did not simply work decides, the worst first."""
    status = {x.status if isinstance(x, Outcome) else "done" for x in some}
    return Outcome(next((x for x in ("failed", "unsure", "declined", "done") if x in status), "nothing"), " ".join(filter(None, some)), proof)
