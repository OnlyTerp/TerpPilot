"""Run the checks for the Android version:  python lab/check.py      use --core-only without an Android SDK"""
import argparse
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


def check_private():
    """Nobody's own folders, keys or name. Only file names and line numbers are printed. TERP_PRIVATE_WORDS holds more words, with commas between them."""
    private = os.getenv("TERP_PRIVATE_WORDS", "").split(",")
    owner = Path.home().name
    if len(owner) > 3 and owner.lower() not in ("user", "root", "runner", "admin", "administrator"):
        private.append(owner)
    patterns = [r"[a-z]:[\\/]+users[\\/]", r"/(?:Users|home)/[\w.-]+/", r"\bsk-(?:ant-)?[A-Za-z0-9_-]{24,}", r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"]
    patterns.extend(r"(?<!\w)" + re.escape(w.strip()) + r"(?!\w)" for w in private if w.strip())
    words = re.compile("|".join(patterns), re.I)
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
            expected = {"com.android.alarm.permission.SET_ALARM", "android.permission.INTERNET", "android.permission.POST_NOTIFICATIONS"}
            if (len(access) != 4 or len(permissions) != 3 or len(queries) != 1
                    or {node.get(a + "name") for node in permissions if len(node.attrib) == 1} != expected
                    or [child.tag for child in queries[0]] != ["intent"]
                    or sorted((child.tag, child.get(a + "name")) for child in queries[0][0]) != [
                        ("action", "android.intent.action.MAIN"), ("category", "android.intent.category.LAUNCHER")]):
                problems.append("debug needs only Clock, launcher names, Internet and posting notices")
        if (app is None or app.get(a + "allowBackup") != "false" or app.get(a + "fullBackupContent") != "false"
                or app.get(a + "dataExtractionRules") != "@xml/no_backup" or app.get(a + "usesCleartextTraffic") != "false"):
            problems.append(f"{variant} changed its backup or network settings")
            continue
        if variant == "release" and any(app.get(a + key, "false") != "false" for key in ("debuggable", "testOnly")):
            problems.append("release is debuggable or test-only")
        entries = [(n.tag, n.get(a + "name"), n.get(a + "exported")) for n in app
                   if n.tag in ("activity", "activity-alias", "service", "receiver", "provider")]
        components = [("activity", "io.github.gibilator.terppilot.MainActivity", "true")]
        if variant == "debug":
            components.append(("service", "io.github.gibilator.terppilot.AgentNotice", "false"))
            service = app.find("service")
            if service is None or service.get(a + "permission") != "android.permission.BIND_JOB_SERVICE" or len(service):
                problems.append("debug agent notice must be a private Android job")
        if sorted(entries) != components:
            problems.append(f"{variant} has unexpected components")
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--core-only", action="store_true", help="Run the Kotlin tests without an Android SDK")
    args = parser.parse_args()
    problems = check_private()
    print("private words", "FAIL" if problems else "OK", flush=True)
    gradle = str(ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew"))
    tasks = ["-PcoreOnly"] if args.core_only else [":app:assembleDebug", ":app:assembleRelease", ":app:lintDebug"]
    if subprocess.run([gradle, "--continue", *(f":{m}:test" for m in MODULES), *tasks], cwd=ROOT).returncode:
        problems.append("Tests or build failed. The first lines above say where.")
    elif not args.core_only:
        try:
            problems.extend(check_app())
        except (OSError, ValueError, ET.ParseError, BadZipFile, KeyError):
            problems.append("Cannot read the packaged manifests, APKs or notices")
    for module in MODULES:
        count = sum(int(ET.parse(path).getroot().attrib["tests"]) for path in (ROOT / module / "build/test-results/test").glob("TEST-*.xml"))
        print(f"{module}: {count} tests")
        if not count:
            problems.append(f"No {module} tests found")
    for problem in problems:
        print("FAIL", problem)
    print("CHECKS FAILED" if problems else "ALL CHECKS PASSED")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
