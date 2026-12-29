"""Installed, but signed out. What Hermes 1.1.2 and OMP answer without an account, replayed offline: no app, process, network or account."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import agent_direct_test
import addressed
import omp_cold_test
from here import SCRATCH
from agent_connect.adapters import hermes
from agent_connect.core import ConnectError

SETUP = dict(id="hermes-setup", name="Configure Hermes provider", type="terminal", args=["--setup"])
KEY = dict(id="custom", name="custom runtime credentials")
UNSET = ("\u26a0\ufe0f Hermes is not connected to any AI provider yet. Run `hermes model` to pick one, type `/login` in chat, or add a key "
         "with `hermes auth add <provider>`.\n\nYour request was not processed. Send it again if you still want me to carry it out.")
STUCK = "\u26a0\ufe0f provider 'auto' has no endpoint configured, so the request is not sent anywhere"
SIGN_IN = "OMP is open, but it has no model yet. Sign in to a provider in its window, then ask again."
FAILED = "Hermes could not complete the request. Check the session in Hermes."


class Hermes(unittest.TestCase):
    methods, model, notice, error = [SETUP], "auto:anthropic/claude-opus-4.6", "", ""

    def setUp(self):
        agent_direct_test.Direct.setUp(self)
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.prompts, test = [], self

        class Wire:
            def __init__(self, argv, cwd, *, env=None):
                self.info = dict(authMethods=test.methods)

            def rpc(self, method, params, timeout=20, *, update=None, cancelled=None):
                if method != "session/prompt":
                    models = dict(models=dict(currentModelId=test.model)) if test.model else {}
                    return dict(models, sessionId=params.get("sessionId") or "local-" + uuid4().hex)
                test.prompts.append(params["prompt"][0]["text"])
                for text in (test.notice[:20], test.notice[20:]):
                    update(dict(sessionId=params["sessionId"], update=dict(sessionUpdate="agent_message_chunk", content=dict(type="text", text=text))))
                if test.error:
                    raise ConnectError(test.error)
                return dict(stopReason="end_turn")

            def close(self):
                pass

            notify = Mock()
        self.ad = self.apps["hermes"] = hermes.HermesAdapter(home=root, argv=["hermes-acp.exe"], factory=Wire)
        self.addCleanup(self.ad.close)

    def ask(self, raw="Hey Hermes, draft a test plan"):
        out = self.a.direct_run(self.a.direct_request(raw), cancelled=lambda: False, prepare=addressed.prepare)
        for turn in threading.enumerate():
            if turn.name == "Hermes reply":
                turn.join(5)
        return out

    def test_no_model_is_said_before_anything_is_sent(self):
        out = self.ask()
        self.assertEqual((out["status"], out["say"]), ("fail", "Nothing was sent. Hermes has no AI model yet. Run hermes model in a terminal once, then ask again."))
        self.assertEqual(self.prompts, [])
        self.assertEqual(self.ad.list(), [], "a chat opened without a model never gets one")
        self.methods, self.model = [KEY, SETUP], "custom:fake-brain-8b"
        self.assertEqual(self.ask()["status"], "done", "and once there is a model, the same words work")
        self.assertEqual(len(self.prompts), 1)

    def test_working_setups_are_not_refused(self):
        # A key from the environment leaves "auto"; a login of its own shows no key; an older Hermes says neither.
        for methods, model in (([KEY, SETUP], "auto:anthropic/claude-opus-4.6"), ([SETUP], "openai-codex:gpt-6.3"), ([SETUP], ""), (None, "auto:x"), ([], "auto:x")):
            with self.subTest(methods=methods, model=model):
                self.methods, self.model = methods, model
                self.prompts.clear()
                self.ad.new("draft", cwd=str(self.h.data.resolve()))
                self.assertEqual(len(self.prompts), 1)

    def refused(self, notice, error=FAILED):
        self.methods, self.notice, self.error = [KEY, SETUP], notice, error
        try:
            row = self.ad.new("draft", cwd=str(self.h.data.resolve()))
            self.ad.landed(row, row["receipt"])
        except ConnectError as e:
            return str(e)

    def test_the_reason_in_the_chat_replaces_the_general_one(self):
        self.assertEqual(self.refused(UNSET), "It didn't run your request. Hermes has no AI model yet. Run hermes model in a terminal once, then ask again.")
        self.assertIn("start a new Hermes chat to", self.refused(STUCK))
        self.assertEqual(self.refused("I looked it up. " + UNSET), FAILED, "words of the agent itself are not a refusal")
        self.assertIsNone(self.refused(UNSET, error=""), "nor is an answer that went through")
        step = self.a.direct_request("Start a new Hermes chat to draft a test plan")
        self.assertEqual((step["app"], step["act"], step["text"]), ("hermes", "new", "draft a test plan"), "what it tells him to say works")


class SignedOut(omp_cold_test.Cold):
    signed_in_after = None

    def card(self, key, folder):
        super().card(key, folder)
        path = next((self.h.data / "terppilot").glob(f"{key}.*.json"))
        self.path, row = path, json.loads(path.read_text("utf-8"))
        path.write_text(json.dumps(dict(row, noModel=True, changed=row["changed"] - 5000 * (self.signed_in_after is None))), "utf-8")
        if self.signed_in_after is not None:
            threading.Timer(self.signed_in_after, lambda: path.write_text(json.dumps(dict(row, noModel=False)), "utf-8")).start()

    def test_sign_in_screen_is_never_accepted(self):
        for _ in range(2):
            out = self.ask()
            self.assertEqual((out["status"], out["say"]), ("fail", "Nothing was sent. " + SIGN_IN))
            self.assertEqual(self.sink, [])
        self.assertEqual(len(self.starts), 1, "the second request finds the window that is open")
        out = self.ask("What's going on in OMP?")
        self.assertEqual((out["status"], out["say"]), ("answer", SIGN_IN))
        row = json.loads(self.path.read_text("utf-8"))
        self.path.write_text(json.dumps(dict(row, noModel=False)), "utf-8")
        self.assertEqual(self.ask()["status"], "done")
        self.assertEqual(self.sink, [(self.starts[0], "check the build")])

    def test_model_found_a_moment_later(self):
        self.signed_in_after = .4
        self.assertEqual(self.ask()["status"], "done")
        self.assertEqual(self.sink, [(self.starts[0], "check the build")])


if __name__ == "__main__":
    unittest.main(defaultTest=["Hermes", "SignedOut.test_sign_in_screen_is_never_accepted", "SignedOut.test_model_found_a_moment_later"])
