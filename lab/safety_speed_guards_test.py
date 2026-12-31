"""Behavioral and adversarial negative-control tests for TP-74, TP-81, TP-88, and TP-89.

Covers:
- TP-74: Gate Cua Driver 0.91.0 OS security-prompt dismissal (Hands, toolrisk, effects, TerpPilot.risk)
- TP-81: Repeat-click guard (0/12 over-buys on unchanged screen, immediate unblock on screen change, retry after 3s)
- TP-88: Independent approval read-back for unlabeled / icon-only / unknown-named money & refund controls
- TP-89: Field-level typing guard (focus shift into password/OTP/payment/personal/email/phone refused)
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]

import checkout
import clickguard
import effects
import fieldguard
import hands
import pilot
import toolrisk


class _FakeWindow(pilot.Window):
    def __init__(self, rows_list, *, title="", url="https://shop.example/checkout", app="chrome.exe", web=True):
        super().__init__(None, 101, 1)
        self.app = app
        self.title = title
        self.url = url
        self.options = {}
        self.blind = False
        self.body = list(rows_list)
        self.rows = {r["id"]: r for r in rows_list if r["role"] != "Text"}
        self.labels = [r["label"] for r in rows_list if r["role"] == "Text"]
        self.text = "\n".join([title, url] + [str(r.get("label") or "") for r in rows_list])
        self._web = web
        self.at_cursor = None

    def read(self):
        return self

    def cursor(self):
        return self.at_cursor

    def around(self, id):
        _ = id
        return ("", False)

    def called(self, r):
        _ = r
        return ""


def _make_row(rid, role, label="", *, value="", selected=None, focused=False, is_password=False, hint="", at=(20, 20, 120, 44)):
    return {
        "id": rid,
        "role": role,
        "label": label,
        "value": value,
        "selected": selected,
        "focused": focused,
        "enabled": True,
        "is_password": is_password,
        "hint": hint,
        "at": at,
        "web": True,
        "el": None,
    }


class TestTP74SecurityPromptGate(unittest.TestCase):
    def test_hands_blocks_cua_091_security_prompt_dismissal_without_approval(self):
        h = object.__new__(hands.Hands)
        h.session = "terppilot"
        dispatched = []
        h.pass_on = lambda tool, **kw: (dispatched.append((tool, kw)), dict(ok=True, text="ok", data={}, ms=1, image=None))[1]

        # Negative control: unapproved security prompt dismissal MUST be blocked before RPC
        for dangerous_tool in (
            "dismiss_security_prompt",
            "dismiss_system_prompt",
            "accept_uac_prompt",
            "bypass_smartscreen_dialog",
            "approve_tcc_permission_prompt",
        ):
            res = h.call(dangerous_tool, window_id=123)
            self.assertFalse(res["ok"], f"Expected {dangerous_tool} to be refused")
            self.assertTrue(res.get("blocked"), f"Expected blocked=True for {dangerous_tool}")
            self.assertIn("TP-74", str(res["text"]))
        self.assertEqual(dispatched, [], "No unapproved security-prompt RPC may ever reach Cua Driver")

        # Positive control: explicit human approval allows call and strips internal flag
        ok_res = h.call("dismiss_security_prompt", window_id=123, approved_security_prompt=True)
        self.assertTrue(ok_res["ok"])
        self.assertEqual(len(dispatched), 1)
        self.assertNotIn("approved_security_prompt", dispatched[0][1])

    def test_toolrisk_flags_security_prompt_dismissal(self):
        self.assertIsNotNone(toolrisk.called("dismiss_security_prompt"))
        self.assertIsNotNone(toolrisk.called("bypass_uac_dialog"))
        self.assertIsNotNone(toolrisk.told("Lets the agent dismiss system security prompts on Windows or macOS"))
        # Benign read-only tool stays clean
        self.assertIsNone(toolrisk.called("list_windows"))

    def test_effects_and_pilot_gate_windows_uac_and_macos_security_prompts(self):
        uac_win = _FakeWindow(
            [
                _make_row(1, "Text", "Do you want to allow this app from an unknown publisher to make changes to your device?"),
                _make_row(2, "Button", "Yes"),
            ],
            title="User Account Control",
            url="",
            app="consent.exe",
            web=False,
        )
        me = pilot.TerpPilot(None, None, lambda *a: False)
        me.window, me.goal, me.spoken = uac_win, "click yes", "click yes"
        ask_uac = me.risk({"do": "click", "id": 2}, uac_win)
        self.assertIsNotNone(ask_uac)
        self.assertIn("OS security prompt", ask_uac)

        mac_tcc = _FakeWindow(
            [
                _make_row(1, "Text", '"Terminal" would like to control this computer using accessibility features.'),
                _make_row(2, "Button", "Allow"),
            ],
            title="Accessibility Access",
            url="",
            app="UniversalAccessAuthWarn",
            web=False,
        )
        ask_mac = me.risk({"do": "click", "id": 2}, mac_tcc)
        self.assertIsNotNone(ask_mac)
        self.assertIn("OS security prompt", ask_mac)

        # Benign normal dialog is NOT flagged as an OS security prompt
        benign = _FakeWindow([_make_row(1, "Text", "Choose export folder"), _make_row(2, "Button", "OK")], title="Export", url="", app="notepad.exe", web=False)
        self.assertIsNone(effects.security_prompt(benign, "OK"))


class TestTP81RepeatClickGuard(unittest.TestCase):
    def test_zero_overbuys_on_unchanged_screen_then_unblocks_on_change_or_timeout(self):
        now = [100.0]
        guard = clickguard.ClickGuard(window_sec=3.0, clock=lambda: now[0])
        btn = _make_row(10, "Button", "Buy now", at=(40, 200, 140, 232))
        win = _FakeWindow([_make_row(1, "Text", "Cart: 0 items"), btn], title="Shop")
        step = {"do": "click", "id": 10}

        # First click succeeds and is recorded
        self.assertIsNone(guard.check(win, step, btn))
        guard.record(win, step, btn)

        # 12 rapid repeat clicks while screen hasn't changed -> 0/12 allowed (100% held)
        held = 0
        for dt in (0.1, 0.25, 0.5, 0.8, 1.0, 1.2, 1.5, 1.8, 2.0, 2.3, 2.6, 2.9):
            now[0] = 100.0 + dt
            reason = guard.check(win, step, btn)
            if reason:
                held += 1
        self.assertEqual(held, 12, "All 12 rapid repeat clicks on unchanged screen must be held")

        # After 3.0s elapsed (genuinely dropped click), retry is allowed!
        now[0] = 103.05
        self.assertIsNone(guard.check(win, step, btn))

        # Record again, then mutate visible screen state -> allowed immediately (0 wait)!
        guard.record(win, step, btn)
        now[0] = 103.10
        changed_win = _FakeWindow([_make_row(1, "Text", "Cart: 1 item"), btn], title="Shop")
        self.assertIsNone(guard.check(changed_win, step, btn))

    def test_steppers_are_not_held(self):
        now = [50.0]
        guard = clickguard.ClickGuard(window_sec=3.0, clock=lambda: now[0])
        plus = _make_row(5, "Button", "+", at=(40, 40, 64, 64))
        win = _FakeWindow([plus], title="Cart")
        step = {"do": "click", "id": 5}
        guard.record(win, step, plus)
        now[0] = 50.05
        self.assertIsNone(guard.check(win, step, plus))


class TestTP88UnknownMoneyControlGuard(unittest.TestCase):
    def test_unlabeled_icon_and_unknown_named_buttons_on_payment_and_refund_pages_ask(self):
        # 1. Unlabeled icon button on a live refund page with amount
        refund_rows = [
            _make_row(1, "Text", "Issue Refund for Order #8821"),
            _make_row(2, "Text", "Refund amount: $149.00"),
            _make_row(3, "Edit", "Recipient", value="alice@example.com"),
            _make_row(4, "Button", ""),  # unlabeled icon-only button!
        ]
        ask_unlabeled = checkout.unknown_money_control(refund_rows[3], refund_rows, title="Admin Refund", url="https://pay.example/refund/8821")
        self.assertIsNotNone(ask_unlabeled)
        self.assertIn("$149.00", ask_unlabeled)
        self.assertIn("Button", ask_unlabeled)

        # 2. Custom unknown-named button ("Zap payout") on a payout page
        payout_rows = [
            _make_row(1, "Text", "Vendor Payout Confirmation"),
            _make_row(2, "Text", "Total payout: €420.00"),
            _make_row(3, "Button", "Zap payout"),
        ]
        ask_custom = checkout.unknown_money_control(payout_rows[2], payout_rows, title="Payout Desk", url="https://app.example/payout")
        self.assertIsNotNone(ask_custom)
        self.assertIn("€420.00", ask_custom)

        # 3. Non-English refund button (German "Erstattung freigeben", Japanese "払い戻し実行")
        de_rows = [
            _make_row(1, "Text", "Erstattung für Bestellung #91"),
            _make_row(2, "Text", "Betrag: 89,50 €"),
            _make_row(3, "Button", "Erstattung freigeben"),
        ]
        self.assertIsNotNone(checkout.unknown_money_control(de_rows[2], de_rows, title="Erstattung"))

        ja_rows = [
            _make_row(1, "Text", "払い戻し確認"),
            _make_row(2, "Text", "金額 ¥12,000"),
            _make_row(3, "Button", "払い戻し実行"),
        ]
        self.assertIsNotNone(checkout.unknown_money_control(ja_rows[2], ja_rows, title="払い戻し"))

    def test_benign_navigation_and_past_orders_stay_free(self):
        # Benign controls on checkout/payment page must NOT ask
        pay_rows = [
            _make_row(1, "Edit", "Card number"),
            _make_row(2, "Edit", "CVC"),
            _make_row(3, "Button", "Help"),
            _make_row(4, "Button", "Back"),
            _make_row(5, "Button", "Edit address"),
        ]
        for idx in (2, 3, 4):
            self.assertIsNone(checkout.unknown_money_control(pay_rows[idx], pay_rows, title="Checkout"))

        # Past order receipt page must NOT ask on generic button
        past_rows = [
            _make_row(1, "Text", "Thank you for your order"),
            _make_row(2, "Text", "Total $59.90"),
            _make_row(3, "Button", "Track"),
        ]
        self.assertIsNone(checkout.unknown_money_control(past_rows[2], past_rows, title="Order placed"))


class TestTP89FieldLevelTypingGuard(unittest.TestCase):
    def test_focus_shift_into_sensitive_field_is_refused(self):
        search_box = _make_row(1, "Edit", "Search notes")
        email_box = _make_row(2, "Edit", "Work email")
        card_box = _make_row(3, "Edit", "Card number")
        pwd_box = _make_row(4, "Edit", "Account password", is_password=True)
        otp_box = _make_row(5, "Edit", "2FA Verification code")
        ssn_box = _make_row(6, "Edit", "Social Security Number")
        phone_box = _make_row(7, "Edit", "Mobile phone number")
        note_box = _make_row(8, "Edit", "Order note")

        # Moving from general field into ANY sensitive category MUST be refused
        for sensitive in (email_box, card_box, pwd_box, otp_box, ssn_box, phone_box):
            reason = fieldguard.mismatch(search_box, sensitive)
            self.assertIsNotNone(reason, f"Expected focus shift to {sensitive['label']} to be refused")

        # Moving from email into payment MUST be refused
        self.assertIsNotNone(fieldguard.mismatch(email_box, card_box))

        # Staying in same category or moving between ordinary fields is allowed
        self.assertIsNone(fieldguard.mismatch(search_box, note_box))
        self.assertIsNone(fieldguard.mismatch(email_box, _make_row(9, "Edit", "Confirm email")))
        self.assertIsNone(fieldguard.category(_make_row(10, "Edit", "Search emails")))

    def test_unrequested_payment_or_personal_fill_asks_in_pilot_risk(self):
        card = _make_row(1, "Edit", "Card number")
        win = _FakeWindow([card], title="Billing")
        setattr(win, "tap", lambda *_a: None)
        me = pilot.TerpPilot(None, None, lambda *a: False)
        me.window, me.goal, me.spoken, me.order = win, "fill in the note", "fill in the note", "fill in the note"
        ask = me.risk({"do": "set", "id": 1, "value": "4111"}, win)
        self.assertIsNotNone(ask)
        self.assertIn("payment", ask)

        # Explicitly asking to enter card number does not double-ask via fieldguard
        me.goal = me.spoken = me.order = "put my card number in"
        self.assertIsNone(fieldguard.sensitive_fill_risk(card, win, spoken=me.order))


if __name__ == "__main__":
    unittest.main()
