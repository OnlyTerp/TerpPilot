"""Exercise the Android check with local JUnit files and no Gradle or SDK."""
from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import check


PRIVATE = "PRIVATE_SENTINEL"
PASS = "<testcase/>"
SKIP = "<testcase><skipped/></testcase>"
FAIL = f'<testcase name="{PRIVATE}"><failure message="{PRIVATE}">{PRIVATE}</failure></testcase>'
ERROR = f"<testcase><error>{PRIVATE}</error></testcase>"


def suite(cases=PASS, tests=1, failures=0, errors=0, skipped=0):
    return (f'<testsuite tests="{tests}" failures="{failures}" errors="{errors}" skipped="{skipped}">'
            f'{cases}</testsuite>')


class ReportTests(unittest.TestCase):
    def run_check(self, *reports, gradle_code=0, core_only=True, stdout=PRIVATE, stderr=PRIVATE, fresh=()):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / "core/build/test-results/test"
            directory.mkdir(parents=True)
            for index, xml in enumerate(reports):
                (directory / f"TEST-{PRIVATE}-{index}.xml").write_text(xml, encoding="utf-8")
            source = root / "core/src/test/kotlin/DemoTest.kt"
            source.parent.mkdir(parents=True)
            source.write_text("""package terp.core
class DemoTest {
    @Test fun checksCount() {}
    @Test(timeout = 5000) fun `two names, one check-in`() {}
    @Test fun olderTest() {}
}
""", encoding="utf-8")

            def run_gradle(*args, **kwargs):
                if gradle_code is None:
                    raise OSError(PRIVATE)
                for index, xml in enumerate(fresh):
                    (directory / f"TEST-new-{index}.xml").write_text(xml, encoding="utf-8")
                return subprocess.CompletedProcess([], gradle_code, stdout.encode(), stderr.encode())

            argv = ["check.py", "--core-only"] if core_only else ["check.py"]
            with (
                patch.object(check, "ROOT", root),
                patch.object(check, "MODULES", ["core"]),
                patch.object(check, "check_private", return_value=[]) as private,
                patch.object(check, "check_app", return_value=[]) as app,
                patch.object(subprocess, "run", side_effect=run_gradle) as gradle,
                patch.object(sys, "argv", argv),
                redirect_stdout(output), redirect_stderr(output),
            ):
                status = check.main()
            private.assert_called_once_with()
            self.assertEqual(app.call_count, int(not core_only and gradle_code == 0))
            gradle.assert_called_once()
            self.assertIn(":core:test", gradle.call_args.args[0])
            self.assertIn("-PcoreOnly" if core_only else ":app:lintDebug", gradle.call_args.args[0])
            self.assertIn("--console=plain", gradle.call_args.args[0])
            self.assertTrue(gradle.call_args.kwargs["capture_output"])
        self.assertFalse(PRIVATE in output.getvalue(), "private report contents reached the log")
        return status, output.getvalue()

    def test_mixed_results(self):
        status, log = self.run_check(suite(PASS + SKIP, tests=2, skipped=1), suite(), core_only=False)
        self.assertEqual(status, 0)
        self.assertIn("passed=2 failed=0 errors=0 skipped=1", log)

    def test_nested_namespaced_suites_count_once(self):
        xml = (f'<testsuites xmlns="urn:junit" tests="2"><testsuites>{suite()}'
               f'{suite(SKIP, skipped=1)}</testsuites></testsuites>')
        status, log = self.run_check(xml)
        self.assertEqual(status, 0)
        self.assertIn("passed=1 failed=0 errors=0 skipped=1", log)

    def test_missing_or_empty(self):
        for reports in ((), (suite("", tests=0),)):
            status, log = self.run_check(*reports)
            self.assertEqual(status, 1)
            self.assertIn("no_tests_found", log)

    def test_all_skipped(self):
        status, log = self.run_check(suite(SKIP, skipped=1))
        self.assertEqual(status, 1)
        self.assertIn("passed=0 failed=0 errors=0 skipped=1", log)
        self.assertIn("all_tests_skipped", log)

    def test_failed_or_errored(self):
        for xml, counts in ((suite(FAIL, failures=1), "failed=1 errors=0"),
                            (suite(ERROR, errors=1), "failed=0 errors=1")):
            status, log = self.run_check(suite(), xml)
            self.assertEqual(status, 1)
            self.assertIn(counts, log)
            self.assertIn("tests_failed", log)

    def test_invalid_counters(self):
        for xml in (suite(tests=PRIVATE), suite(errors=-1), suite(skipped="0.0"),
                    suite().replace(' failures="0"', "")):
            status, log = self.run_check(xml)
            self.assertEqual(status, 1)
            self.assertIn("invalid_counter", log)

    def test_contradictions(self):
        for xml in (suite(tests=2), suite(FAIL), suite(SKIP), suite(errors=1),
                    f'<testsuites tests="2">{suite()}</testsuites>'):
            status, log = self.run_check(xml)
            self.assertEqual(status, 1)
            self.assertIn("counter_mismatch", log)
        status, log = self.run_check(suite("<testcase><skipped/><failure/></testcase>"))
        self.assertEqual(status, 1)
        self.assertIn("contradictory_outcomes", log)

    def test_malformed_report(self):
        for xml in (suite(FAIL)[:-5], f'<?xml version="1.0" encoding="{PRIVATE}"?>{suite()}',
                    f'<!DOCTYPE testsuite [<!ENTITY name "{PRIVATE}">]>{suite()}',
                    suite("<testcase><system-out><failure/></system-out></testcase>")):
            status, log = self.run_check(suite(), xml)
            self.assertEqual(status, 1)
            self.assertIn("malformed_report", log)

    def test_failed_gradle_never_credits_old_results(self):
        for xml in (suite(), "<testsuite"):
            status, log = self.run_check(xml, gradle_code=1, core_only=False)
            self.assertEqual(status, 1)
            self.assertIn("gradle_failed", log)
            self.assertIn("reports_unverified", log)
            self.assertNotIn("passed=", log)
            self.assertNotIn("malformed_report", log)

    def test_gradle_prints_only_tasks_and_declared_tests(self):
        task = "> Task :app:compileDebugKotlin FAILED"
        test = "DemoTest > checksCount() FAILED"
        other = "terp.core.DemoTest > `two names, one check-in` FAILED"
        status, log = self.run_check(
            gradle_code=1, core_only=False,
            stdout=f"{task}\r\n{test}\n    java.lang.AssertionError: {PRIVATE}\n"
                   f"    at /tmp/{PRIVATE}/DemoTest.kt:1\n{test}: {PRIVATE}\n"
                   f"DemoTest > checksCount[{PRIVATE}] FAILED\nDemoTest > checksCount {PRIVATE} FAILED",
            stderr=f"{other}\n{task}\n{PRIVATE} {task}\n> Task :app:{PRIVATE}/file FAILED\n"
                   f"> Task :app:{PRIVATE} FAILED\n> Task :core:test FAILED\n"
                   f"{PRIVATE} > checksCount FAILED\n{PRIVATE}\r{test}\n\x1b[31m{PRIVATE}")
        self.assertEqual(status, 1)
        self.assertEqual(log.splitlines(), ["private words OK", task, "> Task :core:test FAILED", test, other,
                                            "core: reports_unverified", "FAIL gradle_failed", "CHECKS FAILED"])

    def test_gradle_falls_back_only_to_new_validated_failed_cases(self):
        old = '<testcase classname="DemoTest" name="olderTest"><failure/></testcase>'
        cases = (f'<testcase classname="terp.core.DemoTest" name="checksCount"><failure '
                 f'message="{PRIVATE}">{PRIVATE}</failure></testcase>'
                 f'<testcase classname="DemoTest" name="two names, one check-in"><error>{PRIVATE}</error></testcase>'
                 f'<testcase classname="DemoTest" name="{PRIVATE}"><failure/></testcase>'
                 f'<testcase classname="/tmp/{PRIVATE}" name="checksCount"><failure/></testcase>'
                 '<testcase classname="DemoTest" name="olderTest"/>')
        xml = f'<testsuites xmlns="urn:junit">{suite(cases, tests=5, failures=3, errors=1)}</testsuites>'
        status, log = self.run_check(suite(old, failures=1), gradle_code=1,
                                     stderr=f"DemoTest > {PRIVATE} FAILED",
                                     fresh=(xml, suite(old), "<testsuite"))
        self.assertEqual(status, 1)
        self.assertIn("terp.core.DemoTest > checksCount FAILED", log)
        self.assertIn("DemoTest > two names, one check-in FAILED", log)
        self.assertNotIn("olderTest", log)
        self.assertNotIn("passed=", log)
        self.assertIn("reports_unverified", log)

    def test_console_names_take_precedence_over_reports(self):
        fresh = suite('<testcase classname="DemoTest" name="olderTest"><failure/></testcase>', failures=1)
        test = "DemoTest > checksCount FAILED"
        _, log = self.run_check(gradle_code=1, stdout=test, stderr=test, fresh=(fresh,))
        self.assertEqual(log.count(test), 1)
        self.assertNotIn("olderTest", log)

    def test_private_words_block_even_well_formed_lines(self):
        with patch.dict(os.environ, {"TERP_PRIVATE_WORDS": "compileDebugKotlin,checksCount"}):
            _, log = self.run_check(gradle_code=1, stdout="> Task :app:compileDebugKotlin FAILED",
                                    stderr="DemoTest > checksCount FAILED")
        self.assertNotIn("compileDebugKotlin", log)
        self.assertNotIn("checksCount", log)

    def test_no_gradle_details_on_success_or_launch_error(self):
        for code in (0, None):
            status, log = self.run_check(suite(), gradle_code=code, stdout="> Task :core:test FAILED",
                                         stderr="DemoTest > checksCount FAILED")
            self.assertEqual(status, int(code is None))
            self.assertNotIn("> Task", log)
            self.assertNotIn("DemoTest", log)


if __name__ == "__main__":
    unittest.main()
