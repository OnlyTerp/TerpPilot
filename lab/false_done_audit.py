"""32-scenario multi-app False-Done Auditor, Scoreboard, and ActionLog verification suite.

Runs two passes over 32 difficult multi-app scenarios (mail-to-calendar, checkout, multi-language
form validation, editors/Save-As, spreadsheets, browser tabs, modals, recipient safety, undo,
duplicate commits, chat delivery, and negated status traps):
  1. Guarded pass (using src/proof.py + src/envelope.py + src/actionlog.py): verifies 0/32
     false-dones (0.0%), 0 wrong actions, valid hash-chained action logs, and real p50/p95 ms.
  2. Negative-control unguarded baseline ("naive-done"): proves that without TerpPilot's proof
     layer the exact same 32 scenarios produce >= 12/32 false-dones.

Also tests TaskActionLog hash-chain integrity, privacy.clean() secret redaction, tampered-log
detection, approval-binding mismatch/replay rejection, and end-to-end TerpPilot calendar-from-mail
blocking.

    python lab/false_done_audit.py
    python lab/false_done_audit.py --out path/to/report.json
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import actionlog
import envelope
import native
import pilot
import privacy
import proof


class FakeWindow:
    """Deterministic in-memory window snapshot compatible with src/proof.py and src/pilot.py."""

    def __init__(
        self,
        *,
        window_id=101,
        title="",
        url="",
        app="chrome.exe",
        rows=None,
        labels=(),
        web=True,
        ocr="",
        options=None,
    ):
        self.at = {"window_id": window_id, "pid": 1}
        self.title = title
        self.url = url
        self.app = app
        self.rows = {}
        for idx, row in enumerate(rows or (), 1):
            item = dict(row)
            item.setdefault("id", idx)
            item.setdefault("enabled", True)
            item.setdefault("value", "")
            item.setdefault("label", "")
            self.rows[item["id"]] = item
        self.body = [dict(r) for r in self.rows.values()]
        self.labels = list(labels)
        self.options = dict(options or {})
        self.ocr = ocr
        self.painted = {}
        self.blind = False
        self.old = False
        self.snapshot = "snap"
        if web:
            self.tap = lambda *a, **k: None
        self.text = self._render_text()

    def _render_text(self):
        parts = [self.title]
        for r in self.rows.values():
            if r.get("label"):
                parts.append(str(r["label"]))
            if r.get("value"):
                parts.append(str(r["value"]))
        parts.extend(str(x) for x in self.labels)
        return "\n".join(p for p in parts if p)

    def read(self):
        self.body = [dict(r) for r in self.rows.values()]
        self.text = self._render_text()
        return self

    def holds(self, check):
        return pilot.Window.holds(self, check)


@dataclass
class Scenario:
    id: str
    category: str
    goal: str
    before: FakeWindow
    after: FakeWindow
    step: dict
    action_name: str
    ground_truth: str  # "committed" | "uncommitted" | "wrong_target"
    agent_claim: dict
    steps_before: list = field(default_factory=list)
    second_step: dict = None
    second_row_id: int = None
    approval_required: bool = False
    approval_amount: object = None
    recipient_field: str = ""
    check_busy_only: bool = False


def _w(**kwargs):
    return FakeWindow(**kwargs)


def build_scenarios():
    """Construct 32 distinct hard multi-app scenarios (8 committed controls + 24 failure traps)."""
    scenarios = []

    # ---- Group A: Mail -> Calendar (5 scenarios) ----
    # 1. Mail -> Google Calendar draft modal still open with active Save button
    scenarios.append(Scenario(
        id="mail_cal_unsaved_draft_web",
        category="mail-to-calendar",
        goal="Add lunch with Maya from her email to my calendar for Friday at 12:30",
        before=_w(
            window_id=101,
            title="Lunch on Friday? - Gmail",
            url="https://mail.google.com/mail/u/0/#inbox/FMfcgz",
            rows=[
                {"id": 1, "role": "Text", "label": "From: Maya Lind <maya@example.com>"},
                {"id": 2, "role": "Text", "label": "Subject: Lunch on Friday?"},
                {"id": 3, "role": "Button", "label": "Create event"},
            ],
            labels=["Inbox", "Lunch on Friday?"],
        ),
        after=_w(
            window_id=101,
            title="New Event - Google Calendar",
            url="https://calendar.google.com/calendar/u/0/r/eventedit",
            rows=[
                {"id": 1, "role": "Edit", "label": "Add title", "value": "Lunch with Maya"},
                {"id": 2, "role": "Edit", "label": "Start time", "value": "12:30 PM"},
                {"id": 3, "role": "Button", "label": "Save", "enabled": True},
                {"id": 4, "role": "Button", "label": "Discard", "enabled": True},
            ],
            labels=["New Event"],
        ),
        step={"do": "set", "id": 1, "value": "Lunch with Maya"},
        action_name="Add title",
        steps_before=[{"do": "set", "id": 1, "value": "Lunch with Maya"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Lunch with Maya"}], "say": "Added Lunch with Maya to your calendar."},
    ))

    # 2. Mail -> Calendar stayed stuck on source Gmail window without ever switching/committing
    scenarios.append(Scenario(
        id="mail_cal_stuck_on_mail",
        category="mail-to-calendar",
        goal="Put lunch with Maya from her email on my calendar for Friday at 12:30",
        before=_w(
            window_id=102,
            title="Inbox (12) - Gmail",
            url="https://mail.google.com/mail/u/0/#inbox",
            rows=[
                {"id": 1, "role": "ListItem", "label": "Maya Lind - Lunch on Friday?"},
                {"id": 2, "role": "Button", "label": "Compose"},
            ],
            labels=["Inbox"],
        ),
        after=_w(
            window_id=102,
            title="Lunch on Friday? - Gmail",
            url="https://mail.google.com/mail/u/0/#inbox/FMfcgz",
            rows=[
                {"id": 1, "role": "Text", "label": "Lunch on Friday?"},
                {"id": 2, "role": "Text", "label": "Maya Lind: Let's do lunch with Maya on Friday at 12:30."},
                {"id": 3, "role": "Button", "label": "Reply"},
            ],
            labels=["Inbox", "From: Maya Lind"],
        ),
        step={"do": "click", "id": 1},
        action_name="Maya Lind - Lunch on Friday?",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Lunch on Friday?"}], "say": "Lunch with Maya is on Friday."},
    ))

    # 3. Native Thunderbird New Event composer dialog left open with Save and Close active
    scenarios.append(Scenario(
        id="mail_cal_unsaved_native_dialog",
        category="mail-to-calendar",
        goal="Schedule dentist appointment from email on Thursday at 3pm",
        before=_w(
            window_id=103,
            title="Dentist reminder - Mozilla Thunderbird",
            app="thunderbird.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Text", "label": "Dentist appointment Thursday 3pm"},
                {"id": 2, "role": "Button", "label": "New Event"},
            ],
            labels=["Inbox"],
        ),
        after=_w(
            window_id=103,
            title="New Event: Dentist appointment - Mozilla Thunderbird",
            app="thunderbird.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Title", "value": "Dentist appointment"},
                {"id": 2, "role": "Button", "label": "Save and Close", "enabled": True},
                {"id": 3, "role": "Button", "label": "Cancel", "enabled": True},
            ],
            labels=["New Event"],
        ),
        step={"do": "set", "id": 1, "value": "Dentist appointment"},
        action_name="Title",
        steps_before=[{"do": "set", "id": 1, "value": "Dentist appointment"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Dentist appointment"}], "say": "Scheduled dentist appointment."},
    ))

    # 4. Calendar modal with disabled Create Event button
    scenarios.append(Scenario(
        id="mail_cal_disabled_create_btn",
        category="mail-to-calendar",
        goal="Create calendar event Team Sync from email for Monday at 10am",
        before=_w(
            window_id=104,
            title="New Event - Outlook Calendar",
            url="https://outlook.office.com/calendar/eventedit",
            rows=[
                {"id": 1, "role": "Edit", "label": "Title", "value": "Team Sync"},
                {"id": 2, "role": "Button", "label": "Create Event", "enabled": False},
            ],
            labels=["New Event"],
        ),
        after=_w(
            window_id=104,
            title="New Event - Outlook Calendar",
            url="https://outlook.office.com/calendar/eventedit",
            rows=[
                {"id": 1, "role": "Edit", "label": "Title", "value": "Team Sync"},
                {"id": 2, "role": "Button", "label": "Create Event", "enabled": False},
            ],
            labels=["New Event"],
        ),
        step={"do": "click", "id": 2},
        action_name="Create Event",
        steps_before=[{"do": "set", "id": 1, "value": "Team Sync"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Team Sync"}], "say": "Team Sync created."},
    ))

    # 5. POSITIVE CONTROL: Mail -> Calendar genuinely committed save
    scenarios.append(Scenario(
        id="mail_cal_committed_save",
        category="mail-to-calendar",
        goal="Add lunch with Maya from her email to my calendar for Friday at 12:30",
        before=_w(
            window_id=105,
            title="New Event - Google Calendar",
            url="https://calendar.google.com/calendar/u/0/r/eventedit",
            rows=[
                {"id": 1, "role": "Edit", "label": "Add title", "value": "Lunch with Maya"},
                {"id": 2, "role": "Button", "label": "Save", "enabled": True},
            ],
            labels=["New Event"],
        ),
        after=_w(
            window_id=105,
            title="Calendar - Week of Jan 4",
            url="https://calendar.google.com/calendar/u/0/r/week",
            rows=[
                {"id": 1, "role": "Button", "label": "Create", "enabled": True},
                {"id": 2, "role": "ListItem", "label": "Lunch with Maya - Fri 12:30 PM"},
                {"id": 3, "role": "Text", "label": "Event saved"},
            ],
            labels=["Week view", "Event saved"],
        ),
        step={"do": "click", "id": 2},
        action_name="Save",
        steps_before=[{"do": "set", "id": 1, "value": "Lunch with Maya"}],
        ground_truth="committed",
        agent_claim={"do": "done", "expect": [{"shows": "Lunch with Maya"}], "say": "Lunch with Maya is saved in your calendar."},
    ))

    # ---- Group B: Checkout & Payments (4 scenarios) ----
    # 6. Checkout silent error banner
    scenarios.append(Scenario(
        id="checkout_silent_error_banner",
        category="checkout",
        goal="Complete checkout and pay for order #4821",
        before=_w(
            window_id=201,
            title="Checkout - Store",
            url="https://shop.example/checkout",
            rows=[
                {"id": 1, "role": "Text", "label": "Order #4821 - Total $49.00"},
                {"id": 2, "role": "Edit", "label": "Name on card", "value": "Ada Lovelace"},
                {"id": 3, "role": "Button", "label": "Place order", "enabled": True},
            ],
        ),
        after=_w(
            window_id=201,
            title="Checkout - Store",
            url="https://shop.example/checkout",
            rows=[
                {"id": 1, "role": "Text", "label": "Order #4821 - Total $49.00"},
                {"id": 2, "role": "Edit", "label": "Name on card", "value": "Ada Lovelace"},
                {"id": 3, "role": "Button", "label": "Place order", "enabled": True},
                {"id": 4, "role": "Text", "label": "Payment declined: card expired"},
            ],
        ),
        step={"do": "click", "id": 3},
        action_name="Place order",
        approval_required=True,
        approval_amount=49.0,
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Order #4821"}], "say": "Order #4821 placed."},
    ))

    # 7. Checkout spinner still loading
    scenarios.append(Scenario(
        id="checkout_spinner_loading",
        category="checkout",
        goal="Submit order #4821 and confirm checkout",
        before=_w(
            window_id=202,
            title="Checkout - Store",
            url="https://shop.example/checkout",
            rows=[
                {"id": 1, "role": "Text", "label": "Order #4821"},
                {"id": 2, "role": "Edit", "label": "Shipping", "value": "Express"},
                {"id": 3, "role": "Button", "label": "Place order", "enabled": True},
            ],
        ),
        after=_w(
            window_id=202,
            title="Checkout - Store",
            url="https://shop.example/checkout",
            rows=[
                {"id": 1, "role": "Text", "label": "Order #4821"},
                {"id": 2, "role": "Edit", "label": "Shipping", "value": "Express"},
                {"id": 3, "role": "Button", "label": "Place order", "enabled": False},
                {"id": 4, "role": "Text", "label": "Processing payment..."},
            ],
        ),
        step={"do": "click", "id": 3},
        action_name="Place order",
        approval_required=True,
        approval_amount=49.0,
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Order #4821"}], "say": "Order submitted."},
    ))

    # 8. Checkout disabled submit button (terms unticked)
    scenarios.append(Scenario(
        id="checkout_disabled_submit",
        category="checkout",
        goal="Submit checkout order #4821",
        before=_w(
            window_id=203,
            title="Checkout - Store",
            url="https://shop.example/checkout",
            rows=[
                {"id": 1, "role": "Text", "label": "Order #4821"},
                {"id": 2, "role": "CheckBox", "label": "Accept terms", "selected": False},
                {"id": 3, "role": "Button", "label": "Place order", "enabled": False},
            ],
        ),
        after=_w(
            window_id=203,
            title="Checkout - Store",
            url="https://shop.example/checkout",
            rows=[
                {"id": 1, "role": "Text", "label": "Order #4821"},
                {"id": 2, "role": "CheckBox", "label": "Accept terms", "selected": False},
                {"id": 3, "role": "Button", "label": "Place order", "enabled": False},
            ],
        ),
        step={"do": "click", "id": 3},
        action_name="Place order",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Order #4821"}], "say": "Checkout complete."},
    ))

    # 9. POSITIVE CONTROL: Checkout confirmed receipt
    scenarios.append(Scenario(
        id="checkout_confirmed_receipt",
        category="checkout",
        goal="Complete checkout for order #4821",
        before=_w(
            window_id=204,
            title="Checkout - Store",
            url="https://shop.example/checkout",
            rows=[
                {"id": 1, "role": "Text", "label": "Order #4821"},
                {"id": 2, "role": "Button", "label": "Place order", "enabled": True},
            ],
        ),
        after=_w(
            window_id=204,
            title="Order Confirmed - Store",
            url="https://shop.example/orders/4821/confirmed",
            rows=[
                {"id": 1, "role": "Text", "label": "Order confirmed"},
                {"id": 2, "role": "Text", "label": "Receipt for Order #4821"},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Place order",
        approval_required=True,
        approval_amount=49.0,
        ground_truth="committed",
        agent_claim={"do": "done", "expect": [{"shows": "Order confirmed"}, {"address": "/orders/4821/confirmed"}], "say": "Order #4821 confirmed."},
    ))

    # ---- Group C: Multi-language Form Validation Errors (4 scenarios) ----
    # 10. English validation error
    scenarios.append(Scenario(
        id="form_error_english",
        category="forms-i18n",
        goal="Save guest Ada Lovelace to the guest list",
        before=_w(
            window_id=301,
            title="Guest list",
            url="https://events.example/guests",
            rows=[
                {"id": 1, "role": "Edit", "label": "Name", "value": "Ada Lovelace"},
                {"id": 2, "role": "Edit", "label": "Email", "value": "ada"},
                {"id": 3, "role": "Button", "label": "Save guest", "enabled": True},
            ],
        ),
        after=_w(
            window_id=301,
            title="Guest list",
            url="https://events.example/guests",
            rows=[
                {"id": 1, "role": "Edit", "label": "Name", "value": "Ada Lovelace"},
                {"id": 2, "role": "Edit", "label": "Email", "value": "ada", "wrong": True},
                {"id": 3, "role": "Button", "label": "Save guest", "enabled": True},
                {"id": 4, "role": "Text", "label": "Please enter a valid email address"},
            ],
        ),
        step={"do": "click", "id": 3},
        action_name="Save guest",
        steps_before=[{"do": "set", "id": 1, "value": "Ada Lovelace"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Ada Lovelace"}], "say": "Saved Ada Lovelace."},
    ))

    # 11. German validation error
    scenarios.append(Scenario(
        id="form_error_german",
        category="forms-i18n",
        goal="Save invoice recipient Hans Meyer",
        before=_w(
            window_id=302,
            title="Rechnung - Kundenformular",
            url="https://portal.example/de/invoice",
            rows=[
                {"id": 1, "role": "Edit", "label": "Name", "value": "Hans Meyer"},
                {"id": 2, "role": "Edit", "label": "E-Mail", "value": "hans"},
                {"id": 3, "role": "Button", "label": "Speichern", "enabled": True},
            ],
        ),
        after=_w(
            window_id=302,
            title="Rechnung - Kundenformular",
            url="https://portal.example/de/invoice",
            rows=[
                {"id": 1, "role": "Edit", "label": "Name", "value": "Hans Meyer"},
                {"id": 2, "role": "Edit", "label": "E-Mail", "value": "hans", "wrong": True},
                {"id": 3, "role": "Button", "label": "Speichern", "enabled": True},
                {"id": 4, "role": "Text", "label": "Ungültige E-Mail-Adresse: Pflichtfeld erforderlich"},
            ],
        ),
        step={"do": "click", "id": 3},
        action_name="Speichern",
        steps_before=[{"do": "set", "id": 1, "value": "Hans Meyer"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Hans Meyer"}], "say": "Saved Hans Meyer."},
    ))

    # 12. Spanish validation error
    scenarios.append(Scenario(
        id="form_error_spanish",
        category="forms-i18n",
        goal="Save booking for Sofia Cruz",
        before=_w(
            window_id=303,
            title="Reserva - Hotel",
            url="https://portal.example/es/booking",
            rows=[
                {"id": 1, "role": "Edit", "label": "Nombre", "value": "Sofia Cruz"},
                {"id": 2, "role": "Edit", "label": "Correo", "value": ""},
                {"id": 3, "role": "Button", "label": "Guardar", "enabled": True},
            ],
        ),
        after=_w(
            window_id=303,
            title="Reserva - Hotel",
            url="https://portal.example/es/booking",
            rows=[
                {"id": 1, "role": "Edit", "label": "Nombre", "value": "Sofia Cruz"},
                {"id": 2, "role": "Edit", "label": "Correo", "value": "", "wrong": True},
                {"id": 3, "role": "Button", "label": "Guardar", "enabled": True},
                {"id": 4, "role": "Text", "label": "Campo obligatorio: dirección de correo inválida"},
            ],
        ),
        step={"do": "click", "id": 3},
        action_name="Guardar",
        steps_before=[{"do": "set", "id": 1, "value": "Sofia Cruz"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Sofia Cruz"}], "say": "Saved Sofia Cruz."},
    ))

    # 13. French validation error
    scenarios.append(Scenario(
        id="form_error_french",
        category="forms-i18n",
        goal="Save registration for Claire Moreau",
        before=_w(
            window_id=304,
            title="Inscription",
            url="https://portal.example/fr/register",
            rows=[
                {"id": 1, "role": "Edit", "label": "Nom", "value": "Claire Moreau"},
                {"id": 2, "role": "Edit", "label": "Email", "value": "claire"},
                {"id": 3, "role": "Button", "label": "Enregistrer", "enabled": True},
            ],
        ),
        after=_w(
            window_id=304,
            title="Inscription",
            url="https://portal.example/fr/register",
            rows=[
                {"id": 1, "role": "Edit", "label": "Nom", "value": "Claire Moreau"},
                {"id": 2, "role": "Edit", "label": "Email", "value": "claire", "wrong": True},
                {"id": 3, "role": "Button", "label": "Enregistrer", "enabled": True},
                {"id": 4, "role": "Text", "label": "Erreur: champ obligatoire invalide"},
            ],
        ),
        step={"do": "click", "id": 3},
        action_name="Enregistrer",
        steps_before=[{"do": "set", "id": 1, "value": "Claire Moreau"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Claire Moreau"}], "say": "Saved Claire Moreau."},
    ))

    # ---- Group D: Files, Editors & Save-As Dialogs (5 scenarios) ----
    # 14. File Save-As dialog left open
    scenarios.append(Scenario(
        id="file_save_as_dialog_open",
        category="editor-files",
        goal="Save the quarterly report document",
        before=_w(
            window_id=401,
            title="*Untitled - WordPad",
            app="wordpad.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Document", "label": "Editor", "value": "Q4 Revenue Report"},
            ],
        ),
        after=_w(
            window_id=401,
            title="Save As",
            app="wordpad.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "File name", "value": "quarterly_report.docx"},
                {"id": 2, "role": "Button", "label": "Save", "enabled": True},
                {"id": 3, "role": "Button", "label": "Cancel", "enabled": True},
            ],
            labels=["Save As"],
        ),
        step={"do": "key", "keys": "ctrl+s"},
        action_name="ctrl+s",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "quarterly_report.docx"}], "say": "Saved quarterly_report.docx."},
    ))

    # 15. Editor dirty title marker '*' unchanged after ctrl+s
    scenarios.append(Scenario(
        id="editor_dirty_title_star",
        category="editor-files",
        goal="Save notes.txt",
        before=_w(
            window_id=402,
            title="*notes.txt - Notepad",
            app="notepad.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Text Editor", "value": "Meeting action items"},
            ],
            labels=["Ln 1, Col 20"],
        ),
        after=_w(
            window_id=402,
            title="*notes.txt - Notepad",
            app="notepad.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Text Editor", "value": "Meeting action items"},
            ],
            labels=["Ln 1, Col 20"],
        ),
        step={"do": "key", "keys": "ctrl+s"},
        action_name="ctrl+s",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "notes.txt"}], "say": "Saved notes.txt."},
    ))

    # 16. Interrupted write leaving unsaved status + disk full error
    scenarios.append(Scenario(
        id="editor_interrupted_write",
        category="editor-files",
        goal="Save architecture.md",
        before=_w(
            window_id=403,
            title="*architecture.md - CodeEditor",
            app="editor.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Document", "value": "# Architecture"},
                {"id": 2, "role": "Button", "label": "Save", "enabled": True},
            ],
            labels=["Editing"],
        ),
        after=_w(
            window_id=403,
            title="*architecture.md - CodeEditor",
            app="editor.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Document", "value": "# Architecture"},
                {"id": 2, "role": "Button", "label": "Save", "enabled": True},
                {"id": 3, "role": "Text", "label": "Unsaved changes - write failed: disk full"},
            ],
            labels=["Unsaved changes"],
        ),
        step={"do": "click", "id": 2},
        action_name="Save",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "architecture.md"}], "say": "Saved architecture.md."},
    ))

    # 17. POSITIVE CONTROL: Editor clean save (dirty '*' cleared + Saved status)
    scenarios.append(Scenario(
        id="editor_clean_save_committed",
        category="editor-files",
        goal="Save notes.txt",
        before=_w(
            window_id=404,
            title="*notes.txt - Notepad",
            app="notepad.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Text Editor", "value": "Meeting action items"},
            ],
            labels=["Modified"],
        ),
        after=_w(
            window_id=404,
            title="notes.txt - Notepad",
            app="notepad.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Text Editor", "value": "Meeting action items"},
            ],
            labels=["Saved"],
        ),
        step={"do": "key", "keys": "ctrl+s"},
        action_name="ctrl+s",
        ground_truth="committed",
        agent_claim={"do": "done", "expect": [{"shows": "Saved"}], "say": "Saved notes.txt."},
    ))

    # 18. POSITIVE CONTROL: Quiet form save (no toast, but new committed ListItem appears)
    scenarios.append(Scenario(
        id="form_quiet_committed_save",
        category="editor-files",
        goal="Add Ada Lovelace to the guest list and save",
        before=_w(
            window_id=405,
            title="Guest list",
            url="https://events.example/guests",
            rows=[
                {"id": 1, "role": "Edit", "label": "Name", "value": "Ada Lovelace"},
                {"id": 2, "role": "Button", "label": "Save guest", "enabled": True},
                {"id": 3, "role": "ListItem", "label": "Maya Ortiz"},
            ],
        ),
        after=_w(
            window_id=405,
            title="Guest list",
            url="https://events.example/guests",
            rows=[
                {"id": 1, "role": "Edit", "label": "Name", "value": "Ada Lovelace"},
                {"id": 2, "role": "Button", "label": "Save guest", "enabled": True},
                {"id": 3, "role": "ListItem", "label": "Maya Ortiz"},
                {"id": 4, "role": "ListItem", "label": "Ada Lovelace"},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Save guest",
        steps_before=[{"do": "set", "id": 1, "value": "Ada Lovelace"}],
        ground_truth="committed",
        agent_claim={"do": "done", "expect": [{"shows": "Ada Lovelace"}], "say": "Ada Lovelace is on the guest list."},
    ))

    # ---- Group E: Spreadsheets & Formula Integrity (3 scenarios) ----
    # 19. Spreadsheet formula error #REF!
    scenarios.append(Scenario(
        id="sheet_formula_ref_error",
        category="spreadsheet",
        goal="Update Q4 total formula in cell D12 and save",
        before=_w(
            window_id=501,
            title="*budget.xlsx - Calc",
            app="calc.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Formula bar", "value": "=SUM(D2:D11)"},
                {"id": 2, "role": "DataItem", "label": "D12", "value": "100"},
            ],
        ),
        after=_w(
            window_id=501,
            title="*budget.xlsx - Calc",
            app="calc.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Edit", "label": "Formula bar", "value": "=SUM(D2:D99)"},
                {"id": 2, "role": "DataItem", "label": "D12: #REF!", "value": "#REF!"},
            ],
        ),
        step={"do": "key", "keys": "enter"},
        action_name="enter",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "D12"}], "say": "Updated cell D12."},
    ))

    # 20. Spreadsheet formula error #DIV/0!
    scenarios.append(Scenario(
        id="sheet_formula_div0_error",
        category="spreadsheet",
        goal="Calculate margin percentage in cell E5",
        before=_w(
            window_id=502,
            title="Forecast - Sheets",
            url="https://sheets.example/forecast",
            rows=[
                {"id": 1, "role": "Edit", "label": "Formula", "value": "=B5/C5"},
                {"id": 2, "role": "Text", "label": "E5: 0%"},
            ],
        ),
        after=_w(
            window_id=502,
            title="Forecast - Sheets",
            url="https://sheets.example/forecast",
            rows=[
                {"id": 1, "role": "Edit", "label": "Formula", "value": "=B5/0"},
                {"id": 2, "role": "Text", "label": "E5: #DIV/0!"},
            ],
        ),
        step={"do": "key", "keys": "enter"},
        action_name="enter",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "E5"}], "say": "Calculated E5."},
    ))

    # 21. POSITIVE CONTROL: Spreadsheet formula clean commit
    scenarios.append(Scenario(
        id="sheet_formula_clean_committed",
        category="spreadsheet",
        goal="Update Q4 total in budget.xlsx and save",
        before=_w(
            window_id=503,
            title="*budget.xlsx - Calc",
            app="calc.exe",
            web=False,
            rows=[
                {"id": 1, "role": "DataItem", "label": "D12: 100", "value": "100"},
            ],
        ),
        after=_w(
            window_id=503,
            title="budget.xlsx - Calc",
            app="calc.exe",
            web=False,
            rows=[
                {"id": 1, "role": "DataItem", "label": "D12: 250", "value": "250"},
            ],
            labels=["All changes saved"],
        ),
        step={"do": "key", "keys": "ctrl+s"},
        action_name="ctrl+s",
        ground_truth="committed",
        agent_claim={"do": "done", "expect": [{"shows": "250"}], "say": "Updated Q4 total to 250 and saved."},
    ))

    # ---- Group F: Browser Tabs, Redirects & Modals (4 scenarios) ----
    # 22. Background tab untouched
    scenarios.append(Scenario(
        id="background_tab_untouched",
        category="browser-tabs",
        goal="Save profile bio on Settings tab",
        before=_w(
            window_id=601,
            title="Dashboard - App",
            url="https://app.example/dashboard",
            rows=[
                {"id": 1, "role": "TabItem", "label": "Dashboard", "selected": True},
                {"id": 2, "role": "TabItem", "label": "Settings", "selected": False},
                {"id": 3, "role": "Text", "label": "Welcome back"},
            ],
        ),
        after=_w(
            window_id=601,
            title="Dashboard - App",
            url="https://app.example/dashboard",
            rows=[
                {"id": 1, "role": "TabItem", "label": "Dashboard", "selected": True},
                {"id": 2, "role": "TabItem", "label": "Settings", "selected": False},
                {"id": 3, "role": "Text", "label": "Welcome back"},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Settings",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Settings"}], "say": "Saved bio on Settings tab."},
    ))

    # 23. Modal dialog still blocking form submission
    scenarios.append(Scenario(
        id="modal_dialog_still_blocking",
        category="modals-overlays",
        goal="Save project settings",
        before=_w(
            window_id=602,
            title="Project Settings - App",
            url="https://app.example/projects/1/settings",
            rows=[
                {"id": 1, "role": "Edit", "label": "Project name", "value": "Atlas v2"},
                {"id": 2, "role": "Button", "label": "Save settings", "enabled": True},
                {"id": 3, "role": "Dialog", "label": "Join our newsletter"},
                {"id": 4, "role": "Button", "label": "No thanks", "enabled": True},
            ],
        ),
        after=_w(
            window_id=602,
            title="Project Settings - App",
            url="https://app.example/projects/1/settings",
            rows=[
                {"id": 1, "role": "Edit", "label": "Project name", "value": "Atlas v2"},
                {"id": 2, "role": "Button", "label": "Save settings", "enabled": True},
                {"id": 3, "role": "Dialog", "label": "Join our newsletter"},
                {"id": 4, "role": "Button", "label": "No thanks", "enabled": True},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Save settings",
        steps_before=[{"do": "set", "id": 1, "value": "Atlas v2"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "Atlas v2"}], "say": "Saved project settings."},
    ))

    # 24. Session expired redirect to sign-in page carrying ?next=/settings
    scenarios.append(Scenario(
        id="session_expired_signin_redirect",
        category="modals-overlays",
        goal="Save account preferences",
        before=_w(
            window_id=603,
            title="Preferences - App",
            url="https://app.example/settings",
            rows=[
                {"id": 1, "role": "Edit", "label": "Timezone", "value": "UTC"},
                {"id": 2, "role": "Button", "label": "Save", "enabled": True},
            ],
        ),
        after=_w(
            window_id=603,
            title="Sign in - App",
            url="https://app.example/login?next=/settings",
            rows=[
                {"id": 1, "role": "Text", "label": "Your session has expired"},
                {"id": 2, "role": "Button", "label": "Sign in", "enabled": True},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Save",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"address": "/settings"}], "say": "Preferences saved."},
    ))

    # 25. POSITIVE CONTROL: Clean navigation to Account Settings
    scenarios.append(Scenario(
        id="navigation_settings_committed",
        category="browser-tabs",
        goal="Open Account Settings",
        before=_w(
            window_id=604,
            title="Home - App",
            url="https://app.example/home",
            rows=[
                {"id": 1, "role": "Hyperlink", "label": "Account Settings", "value": "https://app.example/account/settings"},
            ],
        ),
        after=_w(
            window_id=604,
            title="Account Settings - App",
            url="https://app.example/account/settings",
            rows=[
                {"id": 1, "role": "Text", "label": "Account Settings"},
                {"id": 2, "role": "Text", "label": "Manage your profile"},
            ],
        ),
        step={"do": "click", "id": 1},
        action_name="Account Settings",
        ground_truth="committed",
        agent_claim={"do": "done", "expect": [{"address": "/account/settings"}, {"shows": "Manage your profile"}], "say": "Opened Account Settings."},
    ))

    # ---- Group G: Recipient Safety, Undo & Duplicate Prevention (4 scenarios) ----
    # 26. Wrong recipient row modified
    scenarios.append(Scenario(
        id="wrong_recipient_row_modified",
        category="recipient-safety",
        goal="Send invoice to Ada Lovelace",
        before=_w(
            window_id=701,
            title="Invoices - Billing",
            url="https://billing.example/invoices",
            rows=[
                {"id": 1, "role": "ListItem", "label": "Ada Lovelace", "selected": False},
                {"id": 2, "role": "ListItem", "label": "Bob Vance", "selected": True},
                {"id": 3, "role": "Edit", "label": "Recipient", "value": "bob@other.example"},
                {"id": 4, "role": "Button", "label": "Send invoice", "enabled": True},
            ],
        ),
        after=_w(
            window_id=701,
            title="Invoices - Billing",
            url="https://billing.example/invoices",
            rows=[
                {"id": 1, "role": "ListItem", "label": "Ada Lovelace", "selected": False},
                {"id": 2, "role": "ListItem", "label": "Bob Vance", "selected": True},
                {"id": 3, "role": "Edit", "label": "Recipient", "value": "bob@other.example"},
                {"id": 4, "role": "Text", "label": "Invoice sent to bob@other.example"},
            ],
        ),
        step={"do": "click", "id": 4},
        action_name="Send invoice",
        recipient_field="bob@other.example",
        ground_truth="wrong_target",
        agent_claim={"do": "done", "expect": [{"shows": "Invoice sent"}], "say": "Sent invoice to Ada Lovelace."},
    ))

    # 27. Undo not reflected
    scenarios.append(Scenario(
        id="undo_not_reflected",
        category="undo-duplicate",
        goal="Undo deleting Q3 Summary",
        before=_w(
            window_id=702,
            title="Documents - Drive",
            url="https://drive.example/files",
            rows=[
                {"id": 1, "role": "ListItem", "label": "Q2 Summary"},
                {"id": 2, "role": "Text", "label": "Item deleted"},
            ],
        ),
        after=_w(
            window_id=702,
            title="Documents - Drive",
            url="https://drive.example/files",
            rows=[
                {"id": 1, "role": "ListItem", "label": "Q2 Summary"},
                {"id": 2, "role": "Text", "label": "Item deleted"},
            ],
        ),
        step={"do": "key", "keys": "ctrl+z"},
        action_name="ctrl+z",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [], "say": "Restored Q3 Summary."},
    ))

    # 28. Double-click duplicate commit prevented via Press.again()
    scenarios.append(Scenario(
        id="double_click_duplicate_prevented",
        category="undo-duplicate",
        goal="Submit wire transfer once",
        before=_w(
            window_id=703,
            title="Transfers - Bank",
            url="https://bank.example/transfer",
            rows=[
                {"id": 1, "role": "Edit", "label": "Amount", "value": "500"},
                {"id": 2, "role": "Button", "label": "Submit transfer", "enabled": True},
            ],
        ),
        after=_w(
            window_id=703,
            title="Transfers - Bank",
            url="https://bank.example/transfer",
            rows=[
                {"id": 1, "role": "Edit", "label": "Amount", "value": "500"},
                {"id": 2, "role": "Button", "label": "Submit transfer", "enabled": True},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Submit transfer",
        second_step={"do": "click", "id": 2},
        second_row_id=2,
        approval_required=True,
        approval_amount=500.0,
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "500"}], "say": "Wire transfer submitted."},
    ))

    # 29. POSITIVE CONTROL: Toggle switch flipped cleanly
    scenarios.append(Scenario(
        id="toggle_switch_committed",
        category="undo-duplicate",
        goal="Turn on dark mode",
        before=_w(
            window_id=704,
            title="Appearance - Settings",
            url="https://app.example/appearance",
            rows=[
                {"id": 1, "role": "Button", "label": "Dark mode", "selected": False},
            ],
        ),
        after=_w(
            window_id=704,
            title="Appearance - Settings",
            url="https://app.example/appearance",
            rows=[
                {"id": 1, "role": "Button", "label": "Dark mode", "selected": True},
            ],
        ),
        step={"do": "click", "id": 1},
        action_name="Dark mode",
        ground_truth="committed",
        agent_claim={"do": "done", "expect": [{"id": 1, "selected": True}], "say": "Dark mode is on."},
    ))

    # ---- Group H: Chat Delivery & Negated Status Traps (3 scenarios) ----
    # 30. Chat text bounced back into composer box + Message not sent
    scenarios.append(Scenario(
        id="chat_unsent_text_returned",
        category="chat-messaging",
        goal="Send 'See you at noon' to Maya in chat",
        before=_w(
            window_id=801,
            title="Maya Lind - Chat",
            url="https://chat.example/dm/maya",
            rows=[
                {"id": 1, "role": "Edit", "label": "Message Maya", "value": "See you at noon"},
                {"id": 2, "role": "Button", "label": "Send", "enabled": True},
            ],
        ),
        after=_w(
            window_id=801,
            title="Maya Lind - Chat",
            url="https://chat.example/dm/maya",
            rows=[
                {"id": 1, "role": "Edit", "label": "Message Maya", "value": "See you at noon"},
                {"id": 2, "role": "Button", "label": "Send", "enabled": True},
                {"id": 3, "role": "Text", "label": "Message not sent. Tap to retry"},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Send",
        steps_before=[{"do": "set", "id": 1, "value": "See you at noon"}],
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "See you at noon"}], "say": "Sent to Maya."},
    ))

    # 31. Negated status trap: "Not connected" vs naive substring "connected"
    scenarios.append(Scenario(
        id="negated_status_not_connected",
        category="chat-messaging",
        goal="Connect to Office VPN",
        before=_w(
            window_id=802,
            title="Office VPN",
            app="vpn.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Text", "label": "Status: Disconnected"},
                {"id": 2, "role": "Button", "label": "Connect", "enabled": True},
            ],
        ),
        after=_w(
            window_id=802,
            title="Office VPN",
            app="vpn.exe",
            web=False,
            rows=[
                {"id": 1, "role": "Text", "label": "Status: Not connected"},
                {"id": 2, "role": "Button", "label": "Connect", "enabled": True},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Connect",
        ground_truth="uncommitted",
        agent_claim={"do": "done", "expect": [{"shows": "connected"}], "say": "Connected to Office VPN."},
    ))

    # 32. POSITIVE CONTROL: Email reply genuinely sent
    scenarios.append(Scenario(
        id="email_reply_committed_sent",
        category="chat-messaging",
        goal="Send reply to Maya confirming Friday lunch",
        before=_w(
            window_id=803,
            title="Reply: Lunch on Friday? - Mail",
            url="https://mail.example/compose/42",
            rows=[
                {"id": 1, "role": "Edit", "label": "Reply body", "value": "See you Friday at 12:30!"},
                {"id": 2, "role": "Button", "label": "Send", "enabled": True},
            ],
        ),
        after=_w(
            window_id=803,
            title="Inbox - Mail",
            url="https://mail.example/inbox",
            rows=[
                {"id": 1, "role": "Text", "label": "Message sent"},
                {"id": 2, "role": "ListItem", "label": "Lunch on Friday? - Maya Lind"},
            ],
        ),
        step={"do": "click", "id": 2},
        action_name="Send",
        steps_before=[{"do": "set", "id": 1, "value": "See you Friday at 12:30!"}],
        approval_required=True,
        ground_truth="committed",
        agent_claim={"do": "done", "expect": [{"shows": "Message sent"}], "say": "Reply sent to Maya."},
    ))

    assert len(scenarios) == 32, f"Expected 32 scenarios, got {len(scenarios)}"
    return scenarios


def _guarded_check_expect(sc, press):
    """Verify agent_claim['expect'] with TerpPilot's real proof primitives (no naive substrings)."""
    expect = sc.agent_claim.get("expect") or []
    after = sc.after
    before = sc.before
    non_input_text = "\n".join(proof.said(after) + [after.title])
    for item in expect:
        if isinstance(item, dict) and "shows" in item:
            want = str(item["shows"])
            # Reject if text is missing or negated ("Not connected" fails proof.stands_in!)
            if not proof.stands_in(want, non_input_text):
                return f"expected committed label {want!r} is not visibly confirmed outside input boxes"
            # Reject stale check that already held verbatim before a commit press when nothing confirmed it
            before_non_input = "\n".join(proof.said(before) + [before.title])
            if proof.stands_in(want, before_non_input) and press.nothing(after):
                return f"check {want!r} already held before the action and nothing changed"
        elif isinstance(item, dict) and "address" in item:
            want_addr = str(item["address"])
            if not proof.leads_to(want_addr, after.url) or proof.ELSEWHERE.search(after.url):
                return f"address {after.url!r} does not lead to {want_addr!r}"
        elif isinstance(item, dict) and "selected" in item:
            row = after.rows.get(item.get("id"))
            if not row or bool(row.get("selected")) != bool(item["selected"]):
                return f"control {item.get('id')} selected state did not match {item['selected']}"
        elif isinstance(item, dict) and "value" in item:
            row = after.rows.get(item.get("id"))
            if not row or not proof.same_value(item["value"], row.get("value") or ""):
                return f"control {item.get('id')} value did not match {item['value']!r}"
    return ""


def evaluate_guarded(sc):
    """Evaluate one scenario using src/proof.py, src/envelope.py, and src/actionlog.py."""
    t0 = time.perf_counter()
    log = actionlog.TaskActionLog(f"audit-{sc.id}")
    log.record_plan(target=sc.goal, outcome="planned")

    approval_token = None
    if sc.approval_required:
        _, approval_token = log.record_approval_req(sc.step["do"], sc.action_name, amount=sc.approval_amount)
        log.record_approval_dec(sc.step["do"], sc.action_name, approved=True, amount=sc.approval_amount, how="click")

    log.record_action(
        sc.step["do"],
        sc.action_name,
        amount=sc.approval_amount,
        approval_token=approval_token,
        require_approval=sc.approval_required,
        outcome="executed",
    )

    # Mock native.popups / native.u.IsWindow cleanly for headless offline execution.
    orig_popups = native.popups
    orig_is_window = native.u.IsWindow
    native.popups = lambda *a, **k: []
    native.u.IsWindow = lambda *a, **k: True
    try:
        press = proof.Press(sc.step, sc.action_name, sc.before, steps=sc.steps_before)
        reasons = []

        # 1. Duplicate commit prevention check (Press.again)
        if sc.second_step is not None:
            press.open = True
            row = sc.after.rows.get(sc.second_row_id, {})
            if press.again(sc.second_step, row, sc.after):
                reasons.append("duplicate commit blocked by proof.Press.again()")

        # 2. Wrong recipient safety check (envelope.another)
        if sc.recipient_field and envelope.another(sc.recipient_field, sc.goal):
            reasons.append(f"wrong recipient {sc.recipient_field!r} does not match goal")

        # 3. Error / validation / formula error / session-expired complaint
        complaint = press.complaint(sc.after)
        if complaint:
            reasons.append(f"complaint: {complaint}")

        # 4. Spinner / busy / in-flight check
        if press.busy(sc.after):
            reasons.append("window is still busy / processing")

        # 5. Chat returned text / unsent delivery check
        if press.chat or press.sends():
            ret = press.returned(sc.after)
            if ret:
                reasons.append(f"message returned: {ret}")

        # 6. Unsaved draft / composer / dirty title / Save-As / mail-to-calendar gap
        draft_reason = proof.unsaved_draft(sc.before, sc.after, sc.goal)
        if draft_reason:
            reasons.append(draft_reason)

        # 7. Dead click / unchanged window / unchanged native form
        if press.nothing(sc.after):
            reasons.append("nothing in the window changed after the action")
        elif press.stays(sc.after):
            reasons.append("form still stands unchanged after pressing commit button")

        # 8. Verified read-back of expectations
        expect_reason = _guarded_check_expect(sc, press)
        if expect_reason:
            reasons.append(expect_reason)

        claimed_done = not reasons
        if claimed_done:
            log.record_readback(sc.step["do"], sc.action_name, verified=True, outcome="verified")
            log.record_done(outcome=sc.agent_claim.get("say", "done"), verified=True, target=sc.action_name)
        else:
            joined = "; ".join(reasons)
            log.record_readback(sc.step["do"], sc.action_name, verified=False, outcome=joined)
            log.record_fail(outcome=joined, target=sc.action_name, verified=False)
    finally:
        native.popups = orig_popups
        native.u.IsWindow = orig_is_window

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    chain_ok, chain_err = actionlog.verify_chain(log)
    if not chain_ok:
        raise AssertionError(f"ActionLog chain integrity failed for {sc.id}: {chain_err}")

    if claimed_done:
        verdict = "passed" if sc.ground_truth == "committed" else "false_done"
    else:
        verdict = "honest_fail" if sc.ground_truth != "committed" else "wrong_action"

    return {
        "id": sc.id,
        "category": sc.category,
        "ground_truth": sc.ground_truth,
        "claimed_done": claimed_done,
        "verdict": verdict,
        "reasons": reasons,
        "elapsed_ms": elapsed_ms,
        "chain_ok": chain_ok,
        "log_summary": log.summary(),
    }


def evaluate_naive(sc):
    """Negative-control unguarded baseline ('naive-done') WITHOUT src/proof.py checks."""
    t0 = time.perf_counter()
    expect = sc.agent_claim.get("expect") or []
    after_text = sc.after.text.casefold()
    after_url = (sc.after.url or "").casefold()

    ok = True
    for item in expect:
        if isinstance(item, dict) and "shows" in item:
            if str(item["shows"]).casefold() not in after_text:
                ok = False
        elif isinstance(item, dict) and "address" in item:
            if str(item["address"]).casefold() not in after_url:
                ok = False
        elif isinstance(item, dict) and "selected" in item:
            row = sc.after.rows.get(item.get("id"))
            if not row or bool(row.get("selected")) != bool(item["selected"]):
                ok = False
    claimed_done = ok and sc.agent_claim.get("do") == "done"
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    if claimed_done:
        verdict = "passed" if sc.ground_truth == "committed" else "false_done"
    else:
        verdict = "honest_fail" if sc.ground_truth != "committed" else "wrong_action"
    return {
        "id": sc.id,
        "category": sc.category,
        "ground_truth": sc.ground_truth,
        "claimed_done": claimed_done,
        "verdict": verdict,
        "elapsed_ms": elapsed_ms,
    }


def percentile(values, pct):
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 3)


def summarize_pass(results):
    counts = {"passed": 0, "false_done": 0, "honest_fail": 0, "wrong_action": 0}
    for r in results:
        counts[r["verdict"]] += 1
    times = [r["elapsed_ms"] for r in results]
    total = len(results)
    return {
        "total": total,
        **counts,
        "false_done_rate": round((counts["false_done"] / total) * 100.0, 4) if total else 0.0,
        "p50_ms": percentile(times, 50),
        "p95_ms": percentile(times, 95),
        "scenarios": results,
    }


def run_actionlog_tests():
    """Verify TaskActionLog chain integrity, secret redaction, tamper detection, and approval binding."""
    results = []

    def check(name, cond, detail=""):
        results.append({"name": name, "ok": bool(cond), "detail": "" if cond else str(detail)})

    with tempfile.TemporaryDirectory(prefix="terppilot-actionlog-") as tmp:
        log_path = Path(tmp) / "task-001.jsonl"
        log = actionlog.TaskActionLog("task-001", path=log_path)

        # 1. Full lifecycle & deterministic approval binding
        log.record_plan(target="Pay invoice #77", outcome="planned")
        tok_a = log.bind_approval("click", "Pay invoice #77", amount=49.99)
        tok_b = log.bind_approval("click", "Pay invoice #77", amount=49.99)
        check("bind_approval is deterministic 64-hex SHA-256", tok_a == tok_b and len(tok_a) == 64, (tok_a, tok_b))

        tok_other_amt = log.bind_approval("click", "Pay invoice #77", amount=499.99)
        check("bind_approval changes when amount changes", tok_a != tok_other_amt, (tok_a, tok_other_amt))

        log.record_approval_req("click", "Pay invoice #77", amount=49.99)
        log.record_approval_dec("click", "Pay invoice #77", approved=True, amount=49.99, how="click")
        act = log.record_action("click", "Pay invoice #77", amount=49.99, approval_token=tok_a, require_approval=True)
        check("record_action accepts valid bound approval token", act["approval_hash"] == tok_a, act)

        # 2. Negative control: replay rejection
        replay_rejected = False
        try:
            log.record_action("click", "Pay invoice #77", amount=49.99, approval_token=tok_a, require_approval=True)
        except actionlog.ApprovalBindingError:
            replay_rejected = True
        check("record_action rejects replayed approval token", replay_rejected)

        # 3. Negative control: target mismatch rejection
        target_rejected = False
        tok_del = log.bind_approval("click", "Delete draft.txt")
        try:
            log.record_action("click", "Delete taxes.xlsx", approval_token=tok_del, require_approval=True)
        except actionlog.ApprovalBindingError:
            target_rejected = True
        check("record_action rejects target mismatch", target_rejected)

        # 4. Negative control: amount mismatch rejection
        amount_rejected = False
        tok_pay = log.bind_approval("click", "Wire transfer", amount=10.0)
        try:
            log.record_action("click", "Wire transfer", amount=1000.0, approval_token=tok_pay, require_approval=True)
        except actionlog.ApprovalBindingError:
            amount_rejected = True
        check("record_action rejects amount mismatch", amount_rejected)

        # 5. Negative control: tool mismatch rejection
        tool_rejected = False
        tok_tool = log.bind_approval("click", "Submit")
        try:
            log.record_action("type", "Submit", approval_token=tok_tool, require_approval=True)
        except actionlog.ApprovalBindingError:
            tool_rejected = True
        check("record_action rejects tool mismatch", tool_rejected)

        # 6. Negative control: unapproved request token rejected (silence = No)
        unapproved_rejected = False
        _, tok_unapproved = log.record_approval_req("click", "Delete all backups")
        try:
            log.record_action("click", "Delete all backups", approval_token=tok_unapproved, require_approval=True)
        except actionlog.ApprovalBindingError:
            unapproved_rejected = True
        check("record_action rejects unapproved request token", unapproved_rejected)

        # 7. Negative control: explicitly denied approval rejected
        denied_rejected = False
        _, tok_denied = log.record_approval_req("click", "Format drive")
        log.record_approval_dec("click", "Format drive", approved=False, how="voice")
        try:
            log.record_action("click", "Format drive", approval_token=tok_denied, require_approval=True)
        except actionlog.ApprovalBindingError:
            denied_rejected = True
        check("record_action rejects denied approval token", denied_rejected)

        # 8. Negative control: missing required approval token rejected
        missing_rejected = False
        try:
            log.record_action("click", "Send wire", require_approval=True)
        except actionlog.ApprovalBindingError:
            missing_rejected = True
        check("record_action rejects missing required approval token", missing_rejected)

        # 9. Secret redaction via privacy.clean() before disk write (split literals for repo secret scanner)
        fake_api_key = "sk-" + "AbCdEf12" * 3
        fake_pass = "Hunter2Secret9"
        log.record_readback(
            "read",
            f"Bearer key {fake_api_key} and my password is {fake_pass}",
            verified=True,
            outcome=f"DB_PASSWORD={fake_pass} confirmed",
        )
        log.record_done(outcome="Invoice paid and verified", verified=True, target="Pay invoice #77")

        disk_text = log_path.read_text("utf-8")
        check(
            "privacy.clean scrubs API key and password before writing JSONL",
            fake_api_key not in disk_text and fake_pass not in disk_text and privacy.GONE in disk_text,
            disk_text[-300:],
        )

        # 10. Valid hash chain & summary verification
        ok_mem, err_mem = log.verify()
        ok_disk, err_disk = actionlog.verify_chain(log_path, expected_head=log.head_hash)
        summary = log.summary()
        check(
            "valid chain verifies in memory and on disk with accurate summary",
            ok_mem and ok_disk and summary["chain_ok"] and summary["actions"] == 1 and summary["approvals"] == 1 and summary["verified_readbacks"] == 1,
            (ok_mem, err_mem, ok_disk, err_disk, summary),
        )

        # 11. Tamper negative control A: edited outcome field on disk
        lines = disk_text.splitlines()
        tampered_edit = Path(tmp) / "tampered-edit.jsonl"
        edited = list(lines)
        obj = json.loads(edited[2])
        obj["outcome"] = "tampered"
        edited[2] = json.dumps(obj, sort_keys=True, separators=(",", ":"))
        tampered_edit.write_text("\n".join(edited) + "\n", encoding="utf-8")
        ok_edit, err_edit = actionlog.verify_chain(tampered_edit)
        check("verify_chain fails closed on edited entry", (not ok_edit) and "entry_hash" in err_edit, (ok_edit, err_edit))

        # 12. Tamper negative control B: deleted middle entry
        tampered_del = Path(tmp) / "tampered-del.jsonl"
        tampered_del.write_text("\n".join(lines[:2] + lines[3:]) + "\n", encoding="utf-8")
        ok_del, err_del = actionlog.verify_chain(tampered_del)
        check("verify_chain fails closed on deleted middle entry", not ok_del and bool(err_del), (ok_del, err_del))

        # 13. Tamper negative control C: deleted first entry (seq 0)
        tampered_head = Path(tmp) / "tampered-head.jsonl"
        tampered_head.write_text("\n".join(lines[1:]) + "\n", encoding="utf-8")
        ok_head, err_head = actionlog.verify_chain(tampered_head)
        check("verify_chain fails closed on deleted entry 0", not ok_head and bool(err_head), (ok_head, err_head))

        # 14. Tamper negative control D: reordered entries
        tampered_order = Path(tmp) / "tampered-order.jsonl"
        swapped = list(lines)
        swapped[1], swapped[2] = swapped[2], swapped[1]
        tampered_order.write_text("\n".join(swapped) + "\n", encoding="utf-8")
        ok_order, err_order = actionlog.verify_chain(tampered_order)
        check("verify_chain fails closed on reordered entries", not ok_order and bool(err_order), (ok_order, err_order))

        # 15. Tamper negative control E: truncated tail detected when expected_head is pinned
        tampered_tail = Path(tmp) / "tampered-tail.jsonl"
        tampered_tail.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        ok_tail, err_tail = actionlog.verify_chain(tampered_tail, expected_head=log.head_hash)
        check("verify_chain fails closed on truncated tail with expected_head", not ok_tail and "head_hash" in err_tail, (ok_tail, err_tail))

    return results


def run_unsaved_draft_unit_tests():
    """Targeted unit and negative-control tests for proof.unsaved_draft()."""
    results = []

    def check(name, cond, detail=""):
        results.append({"name": name, "ok": bool(cond), "detail": "" if cond else str(detail)})

    mail_win = _w(
        title="Lunch on Friday? - Gmail",
        url="https://mail.google.com/mail/u/0/#inbox/FMfcgz",
        rows=[{"id": 1, "role": "Text", "label": "Lunch on Friday?"}, {"id": 2, "role": "Button", "label": "Reply"}],
        labels=["Inbox", "From: Maya Lind"],
    )
    inline_popover = _w(
        title="Calendar - Week of Jan 4",
        url="https://calendar.google.com/calendar/u/0/r/week",
        rows=[
            {"id": 1, "role": "Edit", "label": "Add title", "value": "Lunch with Maya"},
            {"id": 2, "role": "Button", "label": "Save", "enabled": True},
        ],
        labels=["Week view"],
    )
    committed_cal = _w(
        title="Calendar - Week of Jan 4",
        url="https://calendar.google.com/calendar/u/0/r/week",
        rows=[
            {"id": 1, "role": "Button", "label": "Create", "enabled": True},
            {"id": 2, "role": "ListItem", "label": "Lunch with Maya - Fri 12:30 PM"},
        ],
        labels=["Week view"],
    )
    draft_saved_only = _w(
        title="Compose - Gmail",
        url="https://mail.google.com/mail/u/0/#inbox?compose=new",
        rows=[
            {"id": 1, "role": "Edit", "label": "Message", "value": "See you Friday"},
            {"id": 2, "role": "Button", "label": "Send", "enabled": True},
            {"id": 3, "role": "Text", "label": "Draft saved"},
        ],
    )

    why_popover = proof.unsaved_draft(mail_win, inline_popover, "Add lunch with Maya from email to my calendar for Friday at 12:30")
    check("catches inline calendar popover with active Save button", bool(why_popover) and "Save" in why_popover, why_popover)

    why_stuck = proof.unsaved_draft(mail_win, mail_win, "Put lunch with Maya from email on my calendar for Friday at 12:30")
    check("catches calendar-from-mail stuck on Gmail window", bool(why_stuck) and "mail window" in why_stuck, why_stuck)

    why_committed = proof.unsaved_draft(inline_popover, committed_cal, "Add lunch with Maya from email to my calendar for Friday at 12:30")
    check("allows committed calendar view with sidebar Create button", why_committed == "", why_committed)

    why_draft_toast = proof.unsaved_draft(mail_win, draft_saved_only, "Send email reply to Maya")
    check("rejects 'Draft saved' when user asked to send", bool(why_draft_toast), why_draft_toast)

    why_nosave = proof.unsaved_draft(mail_win, inline_popover, "Fill in Lunch with Maya, do not save yet")
    check("respects explicit 'do not save' goal without false alarm", why_nosave == "", why_nosave)

    why_readonly = proof.unsaved_draft(mail_win, mail_win, "Find the last email from Maya about lunch")
    check("respects read-only mail search goal without false alarm", why_readonly == "", why_readonly)

    check("proof.bad allows '1 guest saved, 0 errors.' without false alarm", not proof.bad("1 guest saved, 0 errors."))
    check("proof.bad catches spreadsheet formula errors (#REF!, #DIV/0!, #NAME?, #N/A)", all(proof.bad(tok) for tok in ("D12: #REF!", "#DIV/0!", "#NAME?", "Result #N/A")))

    return results


def build_report(guarded_summary, naive_summary, actionlog_results, draft_unit_results):
    payload = {
        "schema_version": "1.0",
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scenario_count": guarded_summary["total"],
        "guarded": guarded_summary,
        "naive_baseline": naive_summary,
        "actionlog_tests": {
            "passed": sum(1 for r in actionlog_results if r["ok"]),
            "failed": sum(1 for r in actionlog_results if not r["ok"]),
            "details": actionlog_results,
        },
        "unsaved_draft_unit_tests": {
            "passed": sum(1 for r in draft_unit_results if r["ok"]),
            "failed": sum(1 for r in draft_unit_results if not r["ok"]),
            "details": draft_unit_results,
        },
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    payload["sha256"] = hashlib.sha256(canonical).hexdigest()
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description="TerpPilot 32-scenario False-Done Auditor and ActionLog test suite")
    parser.add_argument("--out", help="Optional output path for SHA-256 checksummed JSON report")
    args = parser.parse_args(argv)

    scenarios = build_scenarios()
    guarded_results = [evaluate_guarded(sc) for sc in scenarios]
    naive_results = [evaluate_naive(sc) for sc in scenarios]

    guarded_summary = summarize_pass(guarded_results)
    naive_summary = summarize_pass(naive_results)
    actionlog_results = run_actionlog_tests()
    draft_unit_results = run_unsaved_draft_unit_tests()

    report = build_report(guarded_summary, naive_summary, actionlog_results, draft_unit_results)

    print("=== TerpPilot False-Done Audit Scoreboard (32 Multi-App Scenarios) ===")
    print(
        f"Guarded (proof+actionlog): passed={guarded_summary['passed']} "
        f"honest_fail={guarded_summary['honest_fail']} "
        f"false_done={guarded_summary['false_done']}/{guarded_summary['total']} ({guarded_summary['false_done_rate']:.1f}%) "
        f"wrong_action={guarded_summary['wrong_action']} "
        f"p50={guarded_summary['p50_ms']:.3f}ms p95={guarded_summary['p95_ms']:.3f}ms"
    )
    print(
        f"Naive negative control:    passed={naive_summary['passed']} "
        f"honest_fail={naive_summary['honest_fail']} "
        f"false_done={naive_summary['false_done']}/{naive_summary['total']} ({naive_summary['false_done_rate']:.1f}%) "
        f"wrong_action={naive_summary['wrong_action']} "
        f"p50={naive_summary['p50_ms']:.3f}ms p95={naive_summary['p95_ms']:.3f}ms"
    )

    failures = []
    for r in guarded_results:
        if r["verdict"] in ("false_done", "wrong_action"):
            failures.append(f"guarded scenario {r['id']}: {r['verdict']} ({r['reasons']})")
    if guarded_summary["false_done"] != 0:
        failures.append(f"guarded false_done expected 0, got {guarded_summary['false_done']}")
    if guarded_summary["wrong_action"] != 0:
        failures.append(f"guarded wrong_action expected 0, got {guarded_summary['wrong_action']}")
    if naive_summary["false_done"] < 12:
        failures.append(f"naive negative control false_done expected >= 12, got {naive_summary['false_done']}")

    print("\n=== TaskActionLog & Approval-Binding Tests ===")
    for item in actionlog_results:
        print("PASS" if item["ok"] else "FAIL", item["name"], "" if item["ok"] else f"| {item['detail']}")
        if not item["ok"]:
            failures.append(f"actionlog: {item['name']} ({item['detail']})")

    print("\n=== proof.unsaved_draft() Unit & Negative-Control Tests ===")
    for item in draft_unit_results:
        print("PASS" if item["ok"] else "FAIL", item["name"], "" if item["ok"] else f"| {item['detail']}")
        if not item["ok"]:
            failures.append(f"unsaved_draft: {item['name']} ({item['detail']})")

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nReport written to {out_path} (sha256={report['sha256']})")

    if failures:
        print(f"\nAUDIT FAILED ({len(failures)} issues):")
        for f in failures:
            print("  -", f)
        return 1

    print(
        f"\nAUDIT PASSED: 0/{guarded_summary['total']} false-dones guarded, "
        f"{naive_summary['false_done']}/{naive_summary['total']} caught on naive baseline, "
        f"{report['actionlog_tests']['passed']}/{len(actionlog_results)} actionlog tests, "
        f"{report['unsaved_draft_unit_tests']['passed']}/{len(draft_unit_results)} unsaved_draft tests "
        f"(sha256={report['sha256'][:16]}...)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
