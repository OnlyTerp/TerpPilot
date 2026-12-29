"""Offline tests for real-phone guards in phone.py and the 30-minute session script.

Run with python -B lab/phone_session_test.py.
"""
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import phone
import phone_session as session

FAKE_PNG = phone.PNG_MAGIC + b"fake-image-bytes"


def reply(stdout="", returncode=0):
    return SimpleNamespace(returncode=returncode, stdout=stdout)


@patch.dict(phone.os.environ, {"TERP_LAB_WRAPPER": ""})
class RealPhoneGuardTest(unittest.TestCase):
    rtl_devices = "List of devices attached\nlocalhost:49380\tdevice\n"
    unauth_devices = "List of devices attached\nlocalhost:49380\tunauthorized\n"

    def test_choose_accepts_rdb_localhost_serial_only_with_real_phone_flag(self):
        self.assertEqual("localhost:49380", phone.choose(self.rtl_devices, "localhost:49380", True))
        with self.assertRaisesRegex(RuntimeError, "Refusing a real phone"):
            phone.choose(self.rtl_devices, "localhost:49380", False)

    def test_choose_explains_unauthorized_usb_debugging_prompt(self):
        with self.assertRaisesRegex(RuntimeError, "unauthorized"):
            phone.choose(self.unauth_devices, "localhost:49380", True)

    def test_choose_requires_explicit_serial_with_real_phone(self):
        with self.assertRaisesRegex(RuntimeError, "--serial"):
            phone.choose(self.rtl_devices, None, True)

    def test_lab_targets_only_the_debug_installation(self):
        self.assertEqual("com.onlyterp.terppilot.debug", phone.APP)
        self.assertEqual(phone.APP + "/com.onlyterp.terppilot.lab.Lab", phone.LAB)
        self.assertEqual(phone.APP + "/com.onlyterp.terppilot.hands.Hands", phone.SERVICE)
        self.assertEqual(phone.APP + "/com.onlyterp.terppilot.ui.MainActivity",
                         phone.drill.component(phone.APP, "ui.MainActivity"))
        release = "Bound services:{Service[label=TerpPilot, id=com.onlyterp.terppilot/.hands.Hands]}\n"
        self.assertEqual({"bound": False, "crashed": True},
                         phone.accessibility_state(release + "Crashed services:{" + phone.SERVICE + "}\n"))
        other = "Bound services:{Service[id=com.onlyterp.terppilot.debug.extra/.hands.Hands]}\n"
        self.assertFalse(phone.accessibility_state(other)["bound"])

    def test_accessibility_state_parses_single_line_multiline_and_crashed(self):
        self.assertEqual(
            {"bound": True, "crashed": False},
            phone.accessibility_state("Bound services:{Service[label=TerpPilot Debug]}\nCrashed services:{}\n"),
        )
        multiline = (
            "User state[0]:\n"
            "  Bound services:\n"
            "    Service[id=com.onlyterp.terppilot.debug/com.onlyterp.terppilot.hands.Hands]\n"
            "  Enabled services:{}\n"
            "  Crashed services:{}\n"
        )
        self.assertEqual({"bound": True, "crashed": False}, phone.accessibility_state(multiline))
        crashed = (
            "Bound services:{Service[label=Other]}\n"
            "Crashed services:{com.onlyterp.terppilot.debug/com.onlyterp.terppilot.hands.Hands}\n"
        )
        self.assertEqual({"bound": False, "crashed": True}, phone.accessibility_state(crashed))

    @patch("phone.subprocess.run")
    def test_real_phone_requires_explicit_flags_and_blocks_dangerous_commands(self, run):
        run.return_value = reply(self.rtl_devices)
        for bad in (["--serial", "localhost:49380"], ["--real-phone"]):
            with self.assertRaisesRegex(RuntimeError, "--serial and --real-phone"):
                phone.RealPhone(phone.options().parse_args(bad))

        device = phone.RealPhone(phone.options().parse_args(["--serial", "localhost:49380", "--real-phone"]))
        run.reset_mock()
        for blocked in (
            ("shell", "am", "broadcast", "-n", phone.LAB),
            ("shell", "settings", "put", "secure", "enabled_accessibility_services", phone.SERVICE),
            ("shell", "settings", "delete", "secure", "enabled_accessibility_services"),
            ("shell", "input", "tap", "100", "200"),
            ("shell", "input", "text", "secret"),
            ("shell", "locksettings", "set-pin", "1234"),
            ("shell", "cmd", "lock_settings", "set-pin", "1234"),
            ("shell", "appops", "set", phone.APP, "ACCESS_RESTRICTED_SETTINGS", "allow"),
            ("shell", "pm", "grant", phone.APP, "android.permission.RECORD_AUDIO"),
            ("shell", "settings", "reset", "secure", "enabled_accessibility_services"),
            ("push", "local.txt", "/sdcard/local.txt"),
            ("shell", "settings put secure accessibility_enabled 1"),
        ):
            with self.subTest(blocked=blocked), self.assertRaisesRegex(RuntimeError, "Refusing"):
                device.adb(*blocked)
        run.assert_not_called()

        run.return_value = reply("SM-S948U\n")
        self.assertEqual("SM-S948U", device.adb("shell", "getprop", "ro.product.model"))

    @patch("phone.subprocess.run")
    def test_screencap_streams_png_and_rejects_blocked_capture(self, run):
        run.side_effect = [reply(self.rtl_devices), reply(FAKE_PNG), reply(b"")]
        device = phone.RealPhone(phone.options().parse_args(["--serial", "localhost:49380", "--real-phone"]))
        with TemporaryDirectory() as folder:
            good = Path(folder) / "ok.png"
            device.screencap(good)
            self.assertEqual(FAKE_PNG, good.read_bytes())
            self.assertEqual(["adb", "-s", "localhost:49380", "exec-out", "screencap", "-p"],
                             run.call_args_list[1].args[0])
            bad = Path(folder) / "blocked.png"
            with self.assertRaisesRegex(RuntimeError, "Screenshot"):
                device.screencap(bad)
            self.assertFalse(bad.exists())

    @patch("phone.RealPhone.identify")
    @patch("phone.subprocess.run")
    def test_phone_cli_identify_prints_safe_metadata_without_running_stories(self, run, identify):
        run.return_value = reply(self.rtl_devices)
        identify.return_value = {"model": "SM-S948B", "android": "16", "oneui": "80500", "locked": False}
        buf = io.StringIO()
        with patch("sys.argv", ["phone.py", "--serial", "localhost:49380", "--real-phone", "--identify"]), \
                patch("sys.stdout", buf):
            self.assertEqual(0, phone.main())
        self.assertIn("model=SM-S948B", buf.getvalue())
        self.assertIn("oneui=80500", buf.getvalue())
        with patch("sys.argv", ["phone.py", "--serial", "localhost:49380", "--real-phone", "--identify", "open"]), \
                patch("sys.stderr"):
            with self.assertRaises(SystemExit):
                phone.main()


@patch.dict(phone.os.environ, {"TERP_LAB_WRAPPER": ""})
class SessionScriptTest(unittest.TestCase):
    rtl_devices = "List of devices attached\nlocalhost:49380\tdevice\n"

    def test_thirty_minute_plan_is_contiguous_and_covers_cleanup_and_prohibitions(self):
        self.assertEqual(30, session.SESSION_MINUTES)
        self.assertEqual(0, session.STEPS[0].start)
        self.assertEqual(30, session.STEPS[-1].end)
        for prev, nxt in zip(session.STEPS, session.STEPS[1:]):
            self.assertEqual(prev.end, nxt.start)
            self.assertGreater(prev.end, prev.start)
        cleanup = next(s for s in session.STEPS if s.name == "cleanup")
        self.assertLessEqual(cleanup.start, 25)
        text = session.format_plan().lower()
        for required in ("rdb.exe", "accounts", "api keys", "personal", "messages", "calls", "pin", "uninstall"):
            self.assertIn(required, text)

    @patch("phone.subprocess.run")
    def test_plan_command_is_offline(self, run):
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            self.assertEqual(0, session.main(["plan"]))
        run.assert_not_called()
        self.assertIn("30-Minute Real-Phone Session Plan", buf.getvalue())

    def test_parsers_extract_only_safe_metadata(self):
        win = "mCurrentFocus=Window{123 u0 com.sec.android.app.clockpackage/com.sec.ClockActivity PrivateTitle}"
        self.assertEqual("com.sec.android.app.clockpackage", session.parse_foreground_package(win))
        self.assertEqual(48120, session.parse_pss_kb("  TOTAL PSS:   48120    TOTAL RSS: 99000\n"))
        self.assertEqual(31200, session.parse_pss_kb("        TOTAL    31200    12000\n"))
        self.assertIsNone(session.parse_pss_kb("No process found for: com.onlyterp.terppilot.debug"))
        self.assertEqual(
            ["com.sec.android.app.sbrowser/.SBrowserMainActivity"],
            session.parse_components("priority=0 preferredOrder=0\n  com.sec.android.app.sbrowser/.SBrowserMainActivity\n"),
        )
        self.assertEqual("05-bubble-edge-panel", session.check_label("05-bubble-edge-panel"))
        for bad in ("", "../escape", "bad space", "UpperCase", "a/b"):
            with self.assertRaises(RuntimeError):
                session.check_label(bad)

    @patch("phone.subprocess.run")
    def test_preflight_records_metadata_handlers_and_baseline_shot(self, run):
        def fake_adb(cmd, **kwargs):
            if cmd == ["adb", "devices"]:
                return reply(self.rtl_devices)
            if cmd[-2:] == ["screencap", "-p"]:
                return reply(FAKE_PNG)
            shell = " ".join(cmd[3:])
            table = {
                "shell getprop ro.product.manufacturer": "samsung",
                "shell getprop ro.product.model": "SM-S948B",
                "shell getprop ro.build.version.release": "16",
                "shell getprop ro.build.version.sdk": "36",
                "shell getprop ro.build.version.oneui": "80500",
                "shell getprop ro.build.version.sem": "3601",
                "shell getprop ro.build.display.id": "BP2A.test",
                "shell getprop ro.hardware": "qcom",
                "shell getprop sys.boot_completed": "1",
                "shell wm size": "Physical size: 1440x3120\nOverride size: 1080x2340",
                "shell wm density": "Physical density: 600\nOverride density: 450",
                "shell pm list packages": "package:com.android.settings\npackage:com.sec.android.app.clockpackage",
                "shell dumpsys accessibility": "Bound services:{}\nCrashed services:{}\n",
                "shell dumpsys window": "mCurrentFocus=Window{1 u0 com.sec.android.app.launcher/.Launcher}\n",
                "shell dumpsys connectivity": "NetworkAgentInfo{TRANSPORT_WIFI VALIDATED}",
                "shell dumpsys meminfo com.onlyterp.terppilot.debug": "No process found for: com.onlyterp.terppilot.debug",
                "shell settings get secure voice_recognition_service": "com.google.android.as/.Recognition",
                "shell settings get secure voice_interaction_service": "null",
                "shell settings get secure assistant": "null",
            }
            if shell in table:
                return reply(table[shell])
            if shell.startswith("shell cmd package query-"):
                return reply("  com.example.handler/.Main\n")
            raise AssertionError(f"unexpected command: {cmd}")

        run.side_effect = fake_adb
        with TemporaryDirectory() as folder, patch("builtins.print"):
            rc = session.main([
                "--serial", "localhost:49380", "--real-phone",
                "preflight", "--out", folder,
            ])
            self.assertEqual(0, rc)
            data = json.loads((Path(folder) / "preflight.json").read_text(encoding="utf-8"))
            self.assertEqual("SM-S948B", data["device"]["model"])
            self.assertEqual("80500", data["device"]["oneui"])
            self.assertEqual(["Physical size: 1440x3120", "Override size: 1080x2340"], data["device"]["wm_size"])
            self.assertTrue(data["network"]["validated"])
            self.assertEqual(["com.example.handler/.Main"], data["handlers"]["timer"])
            self.assertEqual(FAKE_PNG, (Path(folder) / "01-home-before.png").read_bytes())
            lines = (Path(folder) / "measurements.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(1, len(lines))
            self.assertEqual("com.sec.android.app.launcher", json.loads(lines[0])["foreground"])

    @patch("phone_session.time.sleep")
    @patch("phone.subprocess.run")
    def test_install_omits_auto_grant_and_waits_for_manual_accessibility(self, run, sleep):
        polls = iter(["Bound services:{}\n", "Bound services:{Service[label=TerpPilot Debug]}\n"])

        def fake_adb(cmd, **kwargs):
            if cmd == ["adb", "devices"]:
                return reply(self.rtl_devices)
            if cmd[-2:] == ["screencap", "-p"]:
                return reply(FAKE_PNG)
            if cmd[3] == "install":
                return reply("Success")
            shell = " ".join(cmd[3:])
            if shell == "shell dumpsys accessibility":
                return reply(next(polls, "Bound services:{Service[label=TerpPilot Debug]}\n"))
            if shell == "shell dumpsys window":
                return reply("mCurrentFocus=Window{1 u0 com.onlyterp.terppilot.debug/com.onlyterp.terppilot.ui.MainActivity}\n")
            if shell == "shell dumpsys meminfo com.onlyterp.terppilot.debug":
                return reply("TOTAL PSS: 52100\n")
            if shell == "shell wm size":
                return reply("Physical size: 1440x3120")
            if shell == "shell wm density":
                return reply("Physical density: 600")
            return reply("")

        run.side_effect = fake_adb
        with TemporaryDirectory() as root_dir, TemporaryDirectory() as out_dir, \
                patch("phone_session.ROOT", Path(root_dir)), patch("builtins.print"):
            for module in ("app", "practice"):
                apk = Path(root_dir) / module / "build/outputs/apk/debug/sample.apk"
                apk.parent.mkdir(parents=True)
                apk.touch()
            rc = session.main([
                "--serial", "localhost:49380", "--real-phone",
                "install", "--out", out_dir, "--no-build", "--wait-seconds", "10",
            ])
            self.assertEqual(0, rc)
            commands = [c.args[0] for c in run.call_args_list]
            installs = [c for c in commands if len(c) > 3 and c[3] == "install"]
            self.assertEqual(2, len(installs))
            for inst in installs:
                self.assertIn("-r", inst)
                self.assertNotIn("-g", inst)
            self.assertNotIn("settings put", str(commands))
            sleep.assert_called_once()
            entry = json.loads((Path(out_dir) / "measurements.jsonl").read_text(encoding="utf-8").strip())
            self.assertEqual(52100, entry["terppilot_pss_kb"])
            self.assertTrue(entry["accessibility"]["bound"])

    @patch("phone.subprocess.run")
    def test_cleanup_verifies_removal_and_fails_when_leftovers_remain(self, run):
        installed = {phone.APP, phone.PRACTICE, "com.android.settings", "com.onlyterp.terppilot"}
        bound = {"on": True}
        enabled_setting = {"val": phone.SERVICE}

        def fake_adb(cmd, **kwargs):
            if cmd == ["adb", "devices"]:
                return reply(self.rtl_devices)
            if cmd[-2:] == ["screencap", "-p"]:
                return reply(FAKE_PNG)
            if cmd[3] == "uninstall":
                installed.discard(cmd[4])
                if cmd[4] == phone.APP:
                    bound["on"] = False
                    enabled_setting["val"] = ""
                return reply("Success")
            shell = " ".join(cmd[3:])
            if shell == "shell pm list packages":
                return reply("\n".join(f"package:{p}" for p in sorted(installed)))
            if shell == "shell dumpsys accessibility":
                return reply("Bound services:{Service[label=TerpPilot Debug]}\n" if bound["on"] else "Bound services:{}\n")
            if shell == "shell settings get secure enabled_accessibility_services":
                return reply(enabled_setting["val"])
            if shell == "shell dumpsys window":
                return reply("mCurrentFocus=Window{1 u0 com.sec.android.app.launcher/.Launcher}\n")
            return reply("")

        run.side_effect = fake_adb
        with TemporaryDirectory() as out_dir, patch("builtins.print"):
            rc = session.main([
                "--serial", "localhost:49380", "--real-phone",
                "cleanup", "--out", out_dir,
            ])
            self.assertEqual(0, rc)
            self.assertEqual(FAKE_PNG, (Path(out_dir) / "99-home-after-cleanup.png").read_bytes())

            self.assertEqual({"com.android.settings", "com.onlyterp.terppilot"}, installed)

            # Now simulate an unclean state where the app remains listed in enabled_accessibility_services.
            enabled_setting["val"] = phone.SERVICE
            rc_dirty = session.main([
                "--serial", "localhost:49380", "--real-phone",
                "cleanup", "--out", out_dir, "--no-shot",
            ])
            self.assertEqual(1, rc_dirty)

    @patch("phone.subprocess.run")
    def test_shot_and_check_accept_flags_after_subcommand_and_reject_bad_labels(self, run):
        def fake_adb(cmd, **kwargs):
            if cmd == ["adb", "devices"]:
                return reply(self.rtl_devices)
            if cmd[-2:] == ["screencap", "-p"]:
                return reply(FAKE_PNG)
            shell = " ".join(cmd[3:])
            if shell == "shell dumpsys window":
                return reply("mCurrentFocus=Window{1 u0 com.android.settings/.SubSettings Secret}\n")
            if shell == "shell dumpsys accessibility":
                return reply("Bound services:{Service[label=TerpPilot Debug]}\n")
            if shell == "shell dumpsys meminfo com.onlyterp.terppilot.debug":
                return reply("TOTAL PSS: 41000\n")
            if shell == "shell wm size":
                return reply("Physical size: 1440x3120")
            if shell == "shell wm density":
                return reply("Physical density: 600")
            return reply("")

        run.side_effect = fake_adb
        with TemporaryDirectory() as out_dir, patch("builtins.print"):
            rc_bad = session.main(["shot", "--serial", "localhost:49380", "--real-phone",
                                   "--out", out_dir, "--name", "../bad"])
            self.assertEqual(1, rc_bad)
            rc_shot = session.main(["shot", "--serial", "localhost:49380", "--real-phone",
                                    "--out", out_dir, "--name", "05-bubble-edge-panel"])
            self.assertEqual(0, rc_shot)
            rc_check = session.main(["check", "--serial", "localhost:49380", "--real-phone",
                                     "--out", out_dir, "--label", "after-wake"])
            self.assertEqual(0, rc_check)
            self.assertEqual(FAKE_PNG, (Path(out_dir) / "05-bubble-edge-panel.png").read_bytes())
            rows = [json.loads(line) for line in (Path(out_dir) / "measurements.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(["shot", "check"], [r["event"] for r in rows])
            self.assertEqual("com.android.settings", rows[0]["foreground"])
            self.assertNotIn("Secret", json.dumps(rows))

    @patch("phone.subprocess.run")
    def test_cleanup_continues_uninstalling_second_package_if_first_fails(self, run):
        installed = {phone.APP, phone.PRACTICE}

        def fake_adb(cmd, **kwargs):
            if cmd == ["adb", "devices"]:
                return reply(self.rtl_devices)
            if cmd[3] == "uninstall" and cmd[4] == phone.APP:
                return reply("Failure", returncode=1)
            if cmd[3] == "uninstall" and cmd[4] == phone.PRACTICE:
                installed.discard(phone.PRACTICE)
                return reply("Success")
            shell = " ".join(cmd[3:])
            if shell == "shell pm list packages":
                return reply("\n".join(f"package:{p}" for p in sorted(installed)))
            if shell == "shell dumpsys accessibility":
                return reply("Bound services:{}\n")
            if shell == "shell settings get secure enabled_accessibility_services":
                return reply("")
            if shell == "shell dumpsys window":
                return reply("mCurrentFocus=Window{1 u0 com.android.launcher3/.Launcher}\n")
            return reply("")

        run.side_effect = fake_adb
        with TemporaryDirectory() as out_dir, patch("builtins.print"):
            rc = session.main(["cleanup", "--serial", "localhost:49380", "--real-phone",
                               "--out", out_dir, "--no-shot"])
            self.assertEqual(1, rc)
            self.assertNotIn(phone.PRACTICE, installed)
            entry = json.loads((Path(out_dir) / "measurements.jsonl").read_text(encoding="utf-8").strip())
            self.assertEqual([phone.PRACTICE], entry["removed"])
            self.assertFalse(entry["clean"])
            self.assertIn(f"failed to uninstall {phone.APP}", entry["remaining"])


if __name__ == "__main__":
    unittest.main()
