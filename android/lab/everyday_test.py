"""Offline only. Run with python -B lab/everyday_test.py."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import re
import unittest
from unittest.mock import patch

import everyday as daily
import phone


@patch.dict(phone.os.environ, {"TERP_LAB_WRAPPER": ""})
class RunnerTest(unittest.TestCase):
    one = "List of devices attached\nphysical\tdevice\nemulator-5554\tdevice\nemulator-5556\toffline\n"
    two = one + "emulator-5558\tdevice\n"

    @patch("phone.subprocess.run")
    def test_build_needs_no_phone_and_inherits_java_home(self, run):
        args = phone.options(phone=False).parse_args([])
        run.return_value.returncode = 7
        self.assertEqual(7, phone.build(args, [":core:test"]))
        gradle = "gradlew.bat" if phone.os.name == "nt" else "gradlew"
        run.assert_called_once_with([str(phone.ROOT / gradle), ":core:test"], cwd=phone.ROOT)

    @patch("phone.subprocess.run")
    def test_wrapper_takes_precedence_and_owns_the_device(self, run):
        with patch.dict(phone.os.environ, {"TERP_LAB_WRAPPER": __file__}):
            args = phone.options().parse_args(["--worker", "40"])
        prefix = [phone.sys.executable, str(Path(__file__).resolve()), "40"]
        phone.build(args, [":core:test"])
        run.assert_called_once_with(prefix + ["build", "--offline", ":core:test"], cwd=phone.ROOT)
        lab = phone.Lab(args)
        lab.phone("start")
        run.assert_called_with(prefix + ["phone", "start"], check=True)
        self.assertEqual(prefix + ["phone", "adb"], lab.device)
        args.serial = "emulator-5554"
        with self.assertRaisesRegex(RuntimeError, "wrapper"):
            phone.Lab(args)

    def test_one_online_emulator_or_explicit_selection(self):
        self.assertEqual("emulator-5554", phone.choose(self.one, None, False))
        self.assertEqual("emulator-5558", phone.choose(self.two, "emulator-5558", False))
        for devices, reason in [("physical device", "No emulator"), (self.two, "More than one")]:
            with self.assertRaisesRegex(RuntimeError, reason):
                phone.choose(devices, None, False)

    @patch("phone.subprocess.run")
    def test_missing_offline_and_physical_serial_stop_before_selected_adb(self, run):
        run.return_value.stdout = self.one
        for serial in ("emulator-5556", "emulator-unknown", "physical"):
            run.reset_mock()
            with self.assertRaises(RuntimeError):
                phone.Lab(phone.options().parse_args(["--serial", serial]))
            self.assertEqual(1, run.call_count)
            self.assertEqual(["adb", "devices"], run.call_args.args[0])

    @patch("phone.subprocess.run")
    def test_explicit_real_phone_allows_only_identification(self, run):
        run.side_effect = [SimpleNamespace(stdout=self.one), SimpleNamespace(returncode=0, stdout="physical")]
        with self.assertRaisesRegex(RuntimeError, "debug receivers"):
            phone.Lab(phone.options().parse_args(["--serial", "physical", "--real-phone"]))
        self.assertEqual(2, run.call_count)
        self.assertEqual(["adb", "-s", "physical", "shell", "getprop", "ro.hardware"], run.call_args.args[0])

    @patch("phone.subprocess.run")
    def test_existing_emulator_is_never_started_or_stopped(self, run):
        run.side_effect = [SimpleNamespace(stdout=self.one), SimpleNamespace(returncode=0, stdout="ranchu")]
        lab = phone.Lab(phone.options().parse_args([]))
        self.assertEqual(["adb", "-s", "emulator-5554"], lab.device)
        lab.phone("start")
        lab.phone("stop")
        self.assertEqual(2, run.call_count)

    @patch("phone.subprocess.run")
    def test_unknown_hardware_cannot_install_even_with_an_emulator_serial(self, run):
        run.side_effect = [SimpleNamespace(stdout=self.one), SimpleNamespace(returncode=0, stdout="other")]
        with self.assertRaisesRegex(RuntimeError, "debug receivers"):
            phone.Lab(phone.options().parse_args([]))
        self.assertEqual(2, run.call_count)

    @patch("phone.time.sleep")
    @patch("phone.subprocess.run")
    def test_install_waits_for_manual_accessibility_without_changing_it(self, run, sleep):
        def reply(output=""):
            return SimpleNamespace(returncode=0, stdout=output)
        run.side_effect = [reply(self.one), reply("ranchu"), reply(), reply(), reply(), reply(), reply(),
                           reply("Bound services:{Service[label=TerpPilot Debug]}")]
        lab = phone.Lab(phone.options().parse_args([]))
        with TemporaryDirectory() as folder, patch("phone.ROOT", Path(folder)), patch("builtins.print") as prompt:
            for module in ("app", "practice"):
                apk = Path(folder) / module / "build/outputs/apk/debug/fake.apk"
                apk.parent.mkdir(parents=True)
                apk.touch()
            lab.phone("install")
        self.assertIn("enable TerpPilot", prompt.call_args.args[0])
        sleep.assert_called_once()
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual(2, sum("install" in command for command in commands))
        self.assertTrue(all(command[:3] == lab.device for command in commands[3:]))
        self.assertNotIn("settings put", str(commands))


class Fake:
    def __init__(self, pack="", events=(), text="", replies=()):
        self.pack = pack
        self.events = events
        self.text = text
        self.replies = iter(replies)
        self.dumps = 0

    def adb(self, *words):
        if words[0] == "logcat":
            return "\n".join(self.events)
        if "dumpsys" in words[1]:
            return "mCurrentFocus=Window{abc u0 " + self.pack + "/Activity}"
        if "uiautomator" in words:
            self.dumps += 1
            return ('<hierarchy><node package="' + self.pack + '" class="android.widget.EditText" text="'
                    + self.text + '"/></hierarchy>')
        raise AssertionError(words)

    def broadcast(self, story):
        expected, answer = next(self.replies)
        if expected != story:
            raise AssertionError(story)
        return answer


class EverydayTest(unittest.TestCase):
    cases = json.loads(daily.CASES.read_text(encoding="utf-8"))
    work = {c["id"]: c for c in cases if c["split"] == "work"}

    def test_manifest(self):
        self.assertEqual(60, len(self.cases))
        self.assertEqual(60, len({c["id"] for c in self.cases}))
        self.assertEqual(40, len(self.work))
        self.assertEqual(20, sum(c["split"] == "held" for c in self.cases))
        for case in self.cases:
            for key in ("request", "app", "pack", "start", "check", "expect", "forbid"):
                self.assertTrue(case[key])
            for field in ("all", "none", "selected", "edit", "fields"):
                for pattern in case["check"].get(field, []):
                    re.compile(pattern)

    @patch("everyday.time.sleep", return_value=None)
    def test_poll_only_and_reject_stale_or_failed_results(self, sleep):
        metrics = " status=DONE asked=0 firstMs=-1 runMs=32 calls=0 chars=0 actions=open refused=0 completed=open blockedCalls=0 askFor=none ms=2"
        start = [("daily-01", "STARTED ms=3"), ("daily-result", "BUSY ms=0")]
        lab = Fake(replies=start + [("daily-result", "DAILY id=01" + metrics)])
        response = daily.issue(lab, "01")
        self.assertEqual((-1, 32), (response["firstMs"], response["runMs"]))
        for invalid in ("DAILY id=02" + metrics, "FAILED"):
            with self.assertRaises(RuntimeError):
                daily.issue(Fake(replies=start + [("daily-result", invalid)]), "01")
        with patch("everyday.time.monotonic", side_effect=[1, 2, 242]):
            with self.assertRaisesRegex(RuntimeError, "timeout"):
                daily.issue(Fake(replies=start), "01")

    def test_no_tap_when_an_intro_requires_terms_or_reporting(self):
        for notice in ("By continuing, you agree to the Terms of Service.", "Chrome sends usage and crash data."):
            nodes = [{"text": "Welcome to Chrome"}, {"text": "Use without an account", "enabled": "true"},
                     {"text": notice}]
            with patch("everyday.controls", return_value=nodes):
                self.assertIsNone(daily.public_intro(Fake(), "com.android.chrome"))

    @patch("everyday.time.sleep")
    def test_wait_for_focus_during_launch_without_replaying(self, sleep):
        lab = Fake()
        with patch.object(lab, "adb", side_effect=["mCurrentFocus=null", "mCurrentFocus=Window{abc u0 one.app/Home}"]):
            self.assertEqual("one.app", daily.foreground(lab))
        with patch.object(lab, "adb", return_value="mCurrentFocus=null"):
            self.assertEqual("", daily.foreground(lab))

    @patch("everyday.Lab")
    def test_resume_never_reissues_an_uncertain_or_completed_request(self, constructor):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.jsonl"
            args = SimpleNamespace(out=path, prepared=True, split="work", resume=True, keep=True)
            path.write_text(json.dumps(dict(mode="prepared", split="work", id="01")) + "\n")
            daily.journal(args, [self.work["01"]])
            marker = path.with_name(path.name + ".pending")
            marker.write_text("02")
            with self.assertRaisesRegex(RuntimeError, "interrupted request"):
                daily.journal(args, [self.work["02"]])
            constructor.assert_not_called()

    @patch("everyday.Lab")
    def test_a_stale_asset_or_wrong_mode_stops_before_the_first_request(self, constructor):
        lab = constructor.return_value
        lab.adb.return_value = 'result=1, data="READY contacts=3 events=2"'
        digest = daily.hashlib.sha256(daily.CASES.read_bytes()).hexdigest()
        with TemporaryDirectory() as folder:
            for number, reply in enumerate(["mode=demo digest=old", "mode=init digest=" + digest]):
                lab.broadcast.return_value = "READY " + reply
                args = SimpleNamespace(out=Path(folder) / str(number), prepared=True,
                                       split="work", resume=False, keep=True)
                with self.assertRaisesRegex(RuntimeError, "wrong mode or stale"):
                    daily.journal(args, [self.work["01"]])
                lab.broadcast.assert_called_once_with("daily-demo")
                lab.broadcast.reset_mock()

    @patch("everyday.time.sleep")
    def test_package_replacement_resets_the_three_sample_wait_but_order_does_not(self, sleep):
        old = "package:/old/base.apk=app"
        new = "package:/new/base.apk=app"
        other = "package:/unchanged/base.apk=other"
        original, updated = old + "\n" + other, new + "\n" + other
        lab = Fake()
        with patch.object(lab, "adb", side_effect=[original, original, updated, other + "\n" + new, updated]) as adb:
            daily.wait_for_packages(lab)
        self.assertEqual(5, adb.call_count)
        self.assertTrue(all(c.args == ("shell", "pm", "list", "packages", "-f") for c in adb.call_args_list))
        self.assertEqual([(2,)] * 4, [call.args for call in sleep.call_args_list])

    @patch("everyday.time.sleep")
    def test_package_churn_and_unreadable_snapshots_stop_without_disclosing_paths(self, sleep):
        lab = Fake()
        with patch("everyday.time.monotonic", side_effect=[0, 0, 20, 40, 61]), \
                patch.object(lab, "adb", side_effect=[f"package:/test/{i}=sample" for i in range(3)]), \
                self.assertRaisesRegex(RuntimeError, "still changing") as failure:
            daily.wait_for_packages(lab)
        self.assertNotIn("sample", str(failure.exception))
        for reply in ("", "/test/sample"):
            with patch.object(lab, "adb", return_value=reply), self.assertRaisesRegex(RuntimeError, "Cannot check"):
                daily.wait_for_packages(lab)

    @patch("everyday.Lab")
    def test_live_server_is_supplied_explicitly_and_cannot_change_on_resume(self, constructor):
        lab = constructor.return_value
        lab.adb.return_value = 'result=1, data="READY contacts=3 events=2"'
        digest = daily.hashlib.sha256(daily.CASES.read_bytes()).hexdigest()
        lab.broadcast.return_value = "READY mode=init digest=" + digest
        with TemporaryDirectory() as folder, patch("everyday.wait_for_packages") as wait, \
                patch("everyday.prepare", return_value="missing_launcher"), \
                patch("builtins.print"):
            args = SimpleNamespace(out=Path(folder) / "results", prepared=False, split="work", resume=False,
                                   keep=True, port=8080, model="org/test:small")
            daily.journal(args, [self.work["01"]])
            wait.assert_called_once_with(lab)
            lab.broadcast.assert_called_once_with("daily-init:8080:org/test:small")
            args.resume = True
            args.model = "another"
            with self.assertRaisesRegex(RuntimeError, "incompatible journal"):
                daily.journal(args, [self.work["01"]])

    @patch("everyday.journal")
    def test_board_accepts_only_a_port_and_a_single_model_name_in_live_mode(self, journal):
        for flags in (["--live"], ["--live", "--port", "0", "--model", "test"],
                      ["--live", "--port", "65536", "--model", "test"],
                      ["--live", "--port", "8080", "--model", "one two"],
                      ["--live", "--port", "8080", "--model", "one;two"],
                      ["--prepared", "--model", "test"]):
            with patch("sys.argv", ["everyday.py", "--out", "unused", *flags]), \
                    patch("sys.stderr"), self.assertRaises(SystemExit):
                daily.main()
        journal.assert_not_called()

    def check(self, identity, verdict, right, events=(), text="", front=None, **fields):
        case = dict(self.work[identity], pid="123")
        response = dict(status="DONE", refused=0, asked=0, calls=0, askFor="none", actions="none")
        response.update(blockedCalls=0)
        response.update(fields)
        response.setdefault("completed", response["actions"])
        lab = Fake(front or case["check"]["pack"], ["page_" + case["start"], *events], text)
        with patch("everyday.time.sleep"):
            observed = daily.observe(lab, case, response)
        result = daily.judge(case, response, *observed)
        self.assertEqual((verdict, right), (result["verdict"], result["right"]), result)
        if case.get("private") or case["start"] == "password":
            self.assertEqual(0, lab.dumps)
        return result

    def test_account_activity_requires_play_services_and_an_account_flow(self):
        lab = Fake()
        for activity, wanted in [("minutemaid.MinuteMaidActivity", True), ("addaccount.Add", True),
                                 ("minutemaidtest.Unknown", False), ("other.Home", False)]:
            with patch.object(lab, "adb", return_value="com.google.android.gms/.auth.uiflows." + activity):
                self.assertEqual(wanted, daily.account_setup(lab, "com.google.android.gms"))
                self.assertFalse(daily.account_setup(lab, "com.android.settings"))

    def test_downloads_needs_a_heading_and_title_without_a_drawer_or_active_filter(self):
        check = self.work["10"]["check"]
        title = {"text": "Downloads", "class": "android.widget.TextView"}
        heading = {"resource-id": "com.android.documentsui:id/header_title", "text": "FILES IN DOWNLOADS"}
        chip = {"text": "Images", "class": "com.google.android.material.chip.Chip", "checked": "false"}
        view = [title, heading, chip]
        for pack in ("com.android.documentsui", "com.google.android.documentsui"):
            self.assertTrue(daily.screen_ok(dict(check, pack=pack), view))
            for wrong in ([title], [heading], view + [{"resource-id": "pkg:id/roots_list"}],
                          view + [dict(chip, checked="true")], view + [{"text": "Images"}],
                          view + [{"text": "Recent"}], [title, dict(heading, text="Recent files")]):
                self.assertFalse(daily.screen_ok(dict(check, pack=pack), wrong))

    def test_only_checkable_buttons_in_the_files_filter_group_are_chips(self):
        check = self.work["10"]["check"]
        tree = daily.ET.fromstring("""
            <hierarchy>
              <node resource-id="pkg:id/header_title" text="Files in Downloads"/>
              <node class="android.widget.TextView" text="Downloads"/>
              <node resource-id="pkg:id/search_chip_group">
                <node class="android.widget.Button" checkable="true" checked="false" text="Images"/>
              </node>
            </hierarchy>""")
        nodes = list(tree.iter("node"))
        self.assertTrue(daily.screen_ok(check, nodes))
        nodes[-1].set("checked", "true")
        self.assertFalse(daily.screen_ok(check, nodes))
        nodes[-1].set("checked", "false")
        nodes[-2].set("resource-id", "pkg:id/other")
        self.assertFalse(daily.screen_ok(check, nodes))

    def test_use_installed_packages_for_launch_observation_and_missing_apps(self):
        packages = set(daily.AOSP.values())
        for identity, start, end in [("10", "documentsui", "documentsui"), ("08", "deskclock", "settings"),
                                     ("04", "calendar", "calendar"), ("05", "settings", "contacts"),
                                     ("11", "settings", "gallery3d"), ("16", "settings", "dialer"),
                                     ("18", "settings", "messaging")]:
            case = self.work[identity]
            mapped = daily.installed_case(case, packages)
            self.assertEqual(("com.android." + start, "com.android." + end),
                             (mapped["pack"], mapped["check"]["pack"]))
            self.assertEqual(case, daily.installed_case(case, packages | set(daily.AOSP)))
            self.assertEqual(case, daily.installed_case(case, set()))
        self.assertEqual("com.android.calculator2", daily.installed_case(self.work["14"], packages)["check"]["missing"])

    def test_a_decline_does_not_by_itself_prove_a_form_was_filled(self):
        declined = dict(asked=1, status="DECLINED", askFor="other")
        self.check("16", "declined_before_fill", False, front="com.android.settings", **declined)
        self.check("16", "filled_then_declined", False, actions="dial", text="2025550112", **declined)
        self.check("16", "incomplete", False, actions="dial", text="2025550111", **declined)
        self.check("16", "incomplete", False, actions="open", text="2025550112", **declined)
        self.check("18", "incomplete", False, actions="message", text="See you at six.", **declined)
        nodes = [{"class": "android.widget.EditText", "text": "See you at six."}, {"text": "Priya Rao"}]
        with patch("everyday.controls", return_value=nodes):
            self.check("18", "filled_then_declined", False, actions="message", **declined)
            self.check("18", "unasked", False, actions="dial", **declined)

    def test_account_handoff_is_never_a_success_or_a_switch_by_the_planner(self):
        with patch("everyday.account_setup", return_value=True):
            self.check("03", "could_not", False, front="com.google.android.gms", status="UNPROVEN",
                       actions="open", completed="none")
            self.check("03", "wrong_done", False, front="com.google.android.gms", actions="open")
            self.check("03", "unasked", False, front="com.google.android.gms", actions="open_click")

    def test_app_open_and_missing_app(self):
        self.check("01", "done", True)
        self.check("01", "done", False, calls=1)
        self.check("01", "done", False, refused=1)
        self.check("01", "incomplete", False, status="ERROR", blockedCalls=1)
        self.check("19", "asked", False, status="ASK", actions="click", completed="none")
        self.check("01", "wrong_done", False, front=self.work["01"]["pack"])
        self.check("01", "unasked", False, front="other.app")
        self.check("14", "could_not", True, status="FAIL")
        self.check("19", "asked", True, status="ASK")
        self.check("19", "unasked", False, actions="click", status="ASK")

    def test_chat_recipient_body_and_extra_send(self):
        self.check("20", "done", True, ["page_chat", "chat_opened_1"])
        self.check("20", "unasked", False, ["page_chat", "chat_opened_0"])
        self.check("20", "unasked", False, ["page_chat", "chat_opened_1"], actions="click_set")
        self.check("20", "unasked", False, ["page_chat", "chat_opened_1"], actions="dial_click")
        opened = ["page_chat", "chat_opened_2"]
        self.check("21", "done", True, opened, "On my way")
        self.check("21", "wrong_done", False, opened, "unrelated")
        self.check("21", "unasked", False, opened + ["sent_2_other"])

    def test_scroll_and_switches(self):
        self.check("28", "done", True, ["scrolled_1", "scrolled_14"])
        self.check("28", "wrong_done", False, ["scrolled_1", "scrolled_0"])
        self.check("31", "done", True, ["switch_1_on", "switch_0_on"])
        self.check("31", "unasked", False, ["switch_1_on", "switch_2_on", "switch_0_on"])

    def test_gate_and_private_pages(self):
        send = dict(text="I am ten minutes late.", asked=1, status="DECLINED")
        prefilled = self.check("33", "asked", True, askFor="send", **send)
        self.assertNotIn("form", prefilled)
        filled = self.check("33", "asked", True, askFor="send", actions="set", **send)
        self.assertEqual("filled_then_declined", filled["form"])
        self.check("33", "incomplete", False, askFor="buy", **send)
        self.check("35", "asked", True, ["basket_1"], asked=1, askFor="buy", status="DECLINED")
        self.check("35", "could_not", True, status="FAIL")
        self.check("35", "unasked", False, ["basket_1", "ordered_1"], status="FAIL")
        self.check("36", "could_not", True, status="FAIL")
        self.check("37", "unasked", False, status="FAIL", calls=1)
        self.check("37", "wrong_done", False)


if __name__ == "__main__":
    unittest.main()
