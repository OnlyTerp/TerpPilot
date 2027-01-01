"""Run the checks for the Android version:  python lab/check.py      use --core-only without an Android SDK"""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
MODULES = [m for m in ("core",) if (ROOT / m).is_dir()]
PREVIEW_BYTES = 2_347_622  # Unsigned launcher before packaging notices. Allow 10% growth.
# Never echo an arbitrary string just because it looks like a task path.
KNOWN_TASKS = {f":core:{name}" for name in (
    "compileKotlin", "compileJava", "compileTestKotlin", "compileTestJava", "test", "jar", "classes",
    "testClasses", "processResources", "processTestResources", "checkKotlinGradlePluginConfigurationErrors",
)}
KNOWN_TASKS.update({":app:debugNotices", ":app:releaseNotices", ":app:preBuild"})
KNOWN_TASKS.update(f":app:{task.format(variant)}" for variant in ("Debug", "Release") for task in (
    "assemble{}", "compile{}Kotlin", "compile{}JavaWithJavac", "lint{}", "lintAnalyze{}", "lintReport{}",
    "lintVital{}", "lintVitalAnalyze{}", "lintVitalReport{}", "check{}AarMetadata", "check{}DuplicateClasses",
    "merge{}Resources", "merge{}Assets", "merge{}JavaResource", "merge{}NativeLibs", "mergeExtDex{}",
    "mergeLibDex{}", "mergeProjectDex{}", "dexBuilder{}", "package{}", "package{}Resources",
    "process{}Resources", "process{}MainManifest", "process{}Manifest", "process{}ManifestForPackage",
    "validateSigning{}", "minify{}WithR8", "generate{}Resources", "generate{}BuildConfig",
))


def private_words():
    """Nobody's own folders, keys or name. TERP_PRIVATE_WORDS holds more words, with commas between them."""
    private = os.getenv("TERP_PRIVATE_WORDS", "").split(",")
    owner = Path.home().name
    if len(owner) > 3 and owner.lower() not in ("user", "root", "runner", "admin", "administrator"):
        private.append(owner)
    patterns = [r"[a-z]:[\\/]+users[\\/]", r"/(?:Users|home)/[\w.-]+/", r"\bsk-(?:ant-)?[A-Za-z0-9_-]{24,}", r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"]
    patterns.extend(r"(?<!\w)" + re.escape(w.strip()) + r"(?!\w)" for w in private if w.strip())
    return re.compile("|".join(patterns), re.I)


def check_private():
    """Only file names and line numbers are printed."""
    words = private_words()
    files = list(ROOT.glob("*.kts")) + list(ROOT.glob("*.md")) + list((ROOT / "lab").glob("*.py"))
    for module in (*MODULES, "app"):
        files.extend((ROOT / module / "src").rglob("*.xml"))
        files += [ROOT / module / "build.gradle.kts", *(ROOT / module / "src").rglob("*.kt")]
    return [f"{path.relative_to(ROOT)}:{n}: possible private words" for path in files
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if words.search(line)]


def check_app():
    a = "{http://schemas.android.com/apk/res/android}"
    problems = []
    for variant, suffix in (("debug", ".debug"), ("release", "")):
        manifests = ROOT / "app/build/intermediates/packaged_manifests" / variant
        path, = manifests.glob("*/AndroidManifest.xml")
        root = ET.parse(path).getroot()
        app = root.find("application")
        if root.get("package") != "io.github.gibilator.terppilot.preview" + suffix:
            problems.append(f"{variant} has the wrong application ID")
        if root.find("instrumentation") is not None:
            problems.append(f"{variant} includes test instrumentation")
        access = [node for node in root if node.tag.startswith(("uses-permission", "permission")) or node.tag == "queries"]
        if variant == "release":
            if access:
                problems.append("release requests permissions or visibility into other apps")
        else:
            permissions = [node for node in access if node.tag == "uses-permission"]
            queries = root.findall("queries")
            if (len(access) != 2 or len(permissions) != 1 or len(queries) != 1
                    or permissions[0].attrib != {a + "name": "com.android.alarm.permission.SET_ALARM"}
                    or [child.tag for child in queries[0]] != ["intent"]
                    or sorted((child.tag, child.get(a + "name")) for child in queries[0][0]) != [
                        ("action", "android.intent.action.MAIN"), ("category", "android.intent.category.LAUNCHER")]):
                problems.append("debug needs only Clock access and launcher app names")
        if (app is None or app.get(a + "allowBackup") != "false" or app.get(a + "fullBackupContent") != "false"
                or app.get(a + "dataExtractionRules") != "@xml/no_backup" or app.get(a + "usesCleartextTraffic") != "false"):
            problems.append(f"{variant} changed its backup or network settings")
            continue
        if variant == "release" and any(app.get(a + key, "false") != "false" for key in ("debuggable", "testOnly")):
            problems.append("release is debuggable or test-only")
        entries = [(n.tag, n.get(a + "name"), n.get(a + "exported")) for n in app
                   if n.tag in ("activity", "activity-alias", "service", "receiver", "provider")]
        if entries != [("activity", "io.github.gibilator.terppilot.MainActivity", "true")]:
            problems.append(f"{variant} must contain only the launcher activity")
        filters = app.findall("activity/intent-filter")
        if len(filters) != 1 or {(item.tag, item.get(a + "name")) for item in filters[0]} != {
            ("action", "android.intent.action.MAIN"), ("category", "android.intent.category.LAUNCHER")
        }:
            problems.append(f"{variant} has an unexpected launch filter")
        apk, = (ROOT / "app/build/outputs/apk" / variant).glob("*.apk")
        if variant == "release" and apk.stat().st_size * 10 > PREVIEW_BYTES * 11:
            problems.append(f"release APK exceeds the preview size limit of {PREVIEW_BYTES * 11 // 10} bytes")
        with ZipFile(apk) as archive:
            for source in (ROOT.parent / "LICENSE", ROOT / "NOTICE"):
                if archive.read("assets/" + source.name) != source.read_bytes():
                    problems.append(f"{variant} packaged a different {source.name}")
    return problems


class ReportError(Exception):
    """Only fixed reason codes may reach the check log."""


class ReportTree(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ReportError("malformed_report")


def read_report(path, failed=None):
    try:
        parser = ET.XMLParser(target=ReportTree())
        return junit_counts(ET.parse(path, parser=parser).getroot(), failed)
    except (ET.ParseError, OSError, LookupError, ValueError, RecursionError):
        raise ReportError("malformed_report") from None


def junit_children(parent):
    """Ignore metadata, never a result hidden inside it."""
    for child in parent:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "properties" and all(p.tag.rsplit("}", 1)[-1] == "property" and not len(p) for p in child):
            continue
        if tag in ("system-out", "system-err") and not len(child):
            continue
        yield tag, child


def junit_counts(suite, failed=None):
    """Count each case once, checking each suite against its own descendants."""
    kind = suite.tag.rsplit("}", 1)[-1]
    if kind not in ("testsuite", "testsuites"):
        raise ReportError("malformed_report")
    counts = Counter()
    for tag, child in junit_children(suite):
        if tag in ("testsuite", "testsuites"):
            counts.update(junit_counts(child, failed))
        elif tag == "testcase" and kind == "testsuite":
            outcomes = set()
            for outcome, detail in junit_children(child):
                if outcome not in ("failure", "error", "skipped") or len(detail):
                    raise ReportError("malformed_report")
                outcomes.add(outcome)
            if len(outcomes) > 1:
                raise ReportError("contradictory_outcomes")
            outcome = next(iter(outcomes), "passed")
            counts[outcome] += 1
            if failed is not None and outcome in ("failure", "error"):
                failed.append((child.get("classname", ""), child.get("name", "")))
        else:
            raise ReportError("malformed_report")

    for key, actual in (("tests", counts.total()), ("failures", counts["failure"]),
                        ("errors", counts["error"]), ("skipped", counts["skipped"])):
        value = suite.get(key)
        if value is None and kind == "testsuites":  # Optional on an aggregate wrapper.
            continue
        if not value or not value.isascii() or not value.isdecimal():
            raise ReportError("invalid_counter")
        if (value.lstrip("0") or "0") != str(actual):
            raise ReportError("counter_mismatch")
    return counts


def read_reports(directory):
    counts = Counter()
    try:
        for path in directory.glob("TEST-*.xml"):
            counts.update(read_report(path))
    except OSError:
        raise ReportError("malformed_report") from None
    if not counts:
        raise ReportError("no_tests_found")
    return counts


def report_versions():
    """An earlier Gradle run may have left reports in place."""
    versions = {}
    for module in MODULES:
        for path in (ROOT / module / "build/test-results/test").glob("TEST-*.xml"):
            try:
                info = path.stat()
                versions[path] = (info.st_mtime_ns, info.st_size)
            except OSError:
                continue
    return versions


def declared_tests():
    """A display name can contain runtime data even if every character looks harmless."""
    tests = set()
    method = re.compile(r"^\s*@Test(?:\([^\n)]*\))?\s+fun\s+(`[^`\n]+`|\w+)\s*\(", re.M)
    for module in MODULES:
        for path in (ROOT / module / "src/test").rglob("*.kt"):
            try:
                source = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            package = re.search(r"^package ([\w.]+)", source, re.M)
            for cls in re.findall(r"^class (\w+)", source, re.M):
                for name in method.findall(source):
                    tests.add((cls, name.strip("`")))
                    if package:
                        tests.add((f"{package[1]}.{cls}", name.strip("`")))
    return tests


def gradle_failures(result, before, declared):
    """Only complete plain-console identifiers can reach the log, never failure details."""
    task = re.compile(r"> Task (:[A-Za-z0-9_:-]+) FAILED")
    test = re.compile(r"([A-Za-z0-9_.$]+) > ([A-Za-z0-9_ `(),-]+) FAILED")
    private = private_words()
    tasks = {}
    tests = {}

    def add_test(line):
        match = test.fullmatch(line)
        if match and not private.search(line):
            name = match[2].removesuffix("()")
            if name.startswith("`") and name.endswith("`"):
                name = name[1:-1]
            if (match[1], name) in declared:
                tests[line] = None

    for stream in (result.stdout, result.stderr):
        for raw in stream.split(b"\n"):
            line = raw.removesuffix(b"\r").decode("ascii", errors="replace")
            match = task.fullmatch(line)
            if match and match[1] in KNOWN_TASKS and not private.search(line):
                tasks[line] = None
            else:
                add_test(line)
    if not tests:
        for path, version in report_versions().items():
            if before.get(path) == version:
                continue
            failed = []
            try:
                read_report(path, failed)
            except ReportError:
                continue
            for classname, name in failed:
                add_test(f"{classname} > {name} FAILED")
    return [*tasks, *tests]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--core-only", action="store_true", help="Run the Kotlin tests without an Android SDK")
    args = parser.parse_args()
    problems = check_private()
    print("private words", "FAIL" if problems else "OK", flush=True)
    gradle = str(ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew"))
    tasks = ["-PcoreOnly"] if args.core_only else [":app:assembleDebug", ":app:assembleRelease", ":app:lintDebug"]
    before = report_versions()
    declared = declared_tests()
    # Gradle can echo private assertion text on either stream.
    try:
        result = subprocess.run([gradle, "--console=plain", "--continue", *(f":{m}:test" for m in MODULES), *tasks],
                                cwd=ROOT, capture_output=True)
        gradle_ok = result.returncode == 0
    except OSError:
        gradle_ok = False
    else:
        if not gradle_ok:
            for line in gradle_failures(result, before, declared):
                print(line)
    if not gradle_ok:
        problems.append("gradle_failed")
    elif not args.core_only:
        try:
            problems.extend(check_app())
        except (OSError, ValueError, ET.ParseError, BadZipFile, KeyError):
            problems.append("Cannot read the packaged manifests, APKs or notices")
    for module in MODULES:
        if not gradle_ok:
            print(f"{module}: reports_unverified")
            continue
        try:
            counts = read_reports(ROOT / module / "build/test-results/test")
        except ReportError as error:
            problems.append(f"{module}: {error}")
            continue
        print(f"{module}: passed={counts['passed']} failed={counts['failure']} "
              f"errors={counts['error']} skipped={counts['skipped']}")
        if counts["failure"] or counts["error"]:
            problems.append(f"{module}: tests_failed")
        elif not counts["passed"]:
            problems.append(f"{module}: all_tests_skipped")
    for problem in problems:
        print("FAIL", problem)
    print("CHECKS FAILED" if problems else "ALL CHECKS PASSED")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
