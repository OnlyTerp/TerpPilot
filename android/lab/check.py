"""Run the Android checks. See phone.py for --wrapper and --worker."""
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile

sys.dont_write_bytecode = True
from phone import APP as DEBUG_APP, ROOT, build, options
import release

DEBUG = "com.onlyterp.terppilot.lab.Lab"
DUMP = "android.permission.DUMP"
ANDROID = "{http://schemas.android.com/apk/res/android}"
MODULES = ("core", "app", "practice")
APP_LANGUAGES = ("de", "es", "fr", "pt", "it", "nl", "sv", "da", "nb", "pl", "tr", "ru", "uk",
                 "vi", "ja", "ko", "zh-rCN", "ar", "hi", "in")
OTHER_ONLY_PLURALS = ("values-vi", "values-ja", "values-ko", "values-zh-rCN", "values-in")


def text_parts(node, label, problems, own=False):
    """[own]: a list of a translation. It only holds what this language understands, so it may be short or empty."""
    parts = {}
    formatted = node.get("formatted", "true") != "false"
    items = [node] if node.tag == "string" else node.findall("item")
    if not items and not own:
        problems.append(f"{label}: empty {node.tag}")
    for index, item in enumerate(items):
        key = item.attrib["quantity"] if node.tag == "plurals" else str(index)
        if node.tag == "plurals" and key not in ("zero", "one", "two", "few", "many", "other"):
            problems.append(f"{label}: invalid quantity {key}")
        if key in parts:
            problems.append(f"{label}: duplicate {key}")
        value = "".join(item.itertext()).strip()
        if not value:
            problems.append(f"{label}: empty text {key}")
        # Only indexed format arguments are used in these menus.
        args = sorted(re.findall(r"%(?:\d+\$[a-zA-Z]|%)?", value)) if formatted else []
        parts[key] = (formatted, args)
    return parts


def check_texts(module):
    resources = ROOT / module / "src/main/res"
    problems = []
    default = {}
    needed = set()
    translated = {f"values-{lang}": {} for lang in APP_LANGUAGES} if module == "app" else {}
    for path in resources.glob("values*/**/*.xml"):
        folder = path.parent.name
        for node in ET.parse(path).getroot():
            if node.tag not in ("string", "plurals", "string-array"):
                continue
            name = node.attrib["name"]
            if folder == "values":
                texts = default
                if node.get("translatable") != "false":
                    needed.add(name)
            elif re.fullmatch(r"values-(?:[a-z]{2,3}(?:-r[A-Z]{2})?|b\+[\w+]+)", folder):
                texts = translated.setdefault(folder, {})
            else:
                continue
            label = f"{module}/{folder}: {name}"
            if name in texts:
                problems.append(f"{label}: duplicate text")
            texts[name] = (node.tag, text_parts(node, label, problems, folder != "values" and node.tag == "string-array"))
    if module == "app" and not default:
        problems.append("app/values: missing default texts")
    for folder, names in translated.items():
        if not names:
            problems.append(f"{module}/{folder}: missing translations")
            continue
        for key in sorted(needed - names.keys()):
            problems.append(f"{module}/{folder}: missing translation {key}")
        for key in sorted(names.keys() - default.keys()):
            problems.append(f"{module}/values: missing default {key}")
        for key in sorted(names.keys() & default.keys()):
            kind, expected = default[key]
            actual_kind, actual = names[key]
            label = f"{module}/{folder}: {key}"
            if kind != actual_kind:
                problems.append(f"{label}: expected {kind}")
                continue
            if kind == "string-array":
                continue
            if kind == "plurals" and folder in OTHER_ONLY_PLURALS:
                required = {"other"}
                for part in sorted(actual.keys() - required):
                    problems.append(f"{label}: unused {part}")
            else:
                required = set(expected)
                if kind == "plurals" and folder in ("values-es", "values-fr", "values-it", "values-pt"):
                    required.add("many")
                elif kind == "plurals" and folder in ("values-pl", "values-ru", "values-uk"):
                    required.update(("few", "many"))
                elif kind == "plurals" and folder == "values-ar":
                    required.update(("zero", "two", "few", "many"))
            for part in sorted(required - actual.keys()):
                problems.append(f"{label}: missing {part}")
            for part, signature in actual.items():
                # Additional plural categories use the default plural arguments.
                if signature != expected.get(part, expected.get("other")):
                    problems.append(f"{label}: wrong format for {part}")
    print(f"{module}: {len(default)} default texts, {len(translated)} translations")
    return problems


def check_private():
    # Print only file names and line numbers. Keep extra private words outside the tree.
    private = os.getenv("TERP_PRIVATE_WORDS", "").split(",")
    owner = Path.home().name
    if len(owner) > 3 and owner.lower() not in ("user", "root", "runner", "admin", "administrator"):
        private.append(owner)
    patterns = [r"[a-z]:[\\/]+users[\\/]", r"/(?:Users|home)/[\w.-]+/",
                r"\bsk-(?:ant-)?[A-Za-z0-9_-]{24,}", r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"]
    patterns.extend(r"(?<!\w)" + re.escape(w.strip()) + r"(?!\w)" for w in private if w.strip())
    words = re.compile("|".join(patterns), re.I)
    problems = []
    files = [*ROOT.glob("*.kts"), *ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), *(ROOT / "lab").glob("*.py"), ROOT / "lab/everyday.json"]
    for module in MODULES:
        files.append(ROOT / module / "build.gradle.kts")
        files.extend((ROOT / module / "src").rglob("*"))
    for path in files:
        if path.suffix not in (".kt", ".kts", ".java", ".xml", ".py", ".html", ".js", ".txt", ".json", ".md"):
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if words.search(line):
                problems.append(f"{path.relative_to(ROOT)}:{n}: possible private words")
    return problems


def check_packages():
    build = ROOT / "app/build"
    problems = []
    door = ET.parse(ROOT / "app/src/debug/AndroidManifest.xml")
    debug_names = {r.attrib[ANDROID + "name"] for r in door.findall("application/receiver")}
    debug_names = {"com.onlyterp.terppilot" + n if n.startswith(".") else n for n in debug_names}
    debug_names.add(DEBUG)
    for variant in ("debug", "release"):
        manifest, = (build / "intermediates/packaged_manifests" / variant).glob("*/AndroidManifest.xml")
        tree = ET.parse(manifest)
        if variant == "debug" and tree.getroot().get("package") != DEBUG_APP:
            problems.append("debug: unexpected application ID")
        receivers = tree.findall("application/receiver")
        names = [r.get(ANDROID + "name") for r in receivers]
        if any(p.get(ANDROID + "name") == DUMP for p in tree.findall("uses-permission")):
            problems.append(f"{variant}: the app must not request DUMP")
        if variant == "debug":
            if any(names.count(n) != 1 for n in debug_names) or any(
                r.get(ANDROID + "permission") != DUMP or r.get(ANDROID + "exported") != "true"
                for r in receivers if r.get(ANDROID + "name") in debug_names
            ):
                problems.append("debug: test receivers must require DUMP")
        elif debug_names.intersection(names):
            problems.append("release: test receiver in packaged manifest")
        apk, = (build / "outputs/apk" / variant).glob("*.apk")
        if variant == "release":
            # Inspect what Gradle just built, without a second build or any signing.
            try:
                release.check_manifest(tree.getroot())
                release.check_apk(apk)
            except ValueError as exc:
                problems.append(f"release: {exc}")
        with ZipFile(apk) as archive:
            try:
                release.check_notices(archive)
            except ValueError as exc:
                problems.append(f"{variant}: {exc}")
            if ("assets/everyday.json" in archive.namelist()) != (variant == "debug"):
                problems.append(f"{variant}: unexpected everyday test data")
            binary = archive.read("AndroidManifest.xml")
            # AndroidX's profile installer independently requires DUMP in both variants.
            for token in debug_names:
                found = any(token.encode(enc) in binary for enc in ("utf-8", "utf-16-le"))
                if found != (variant == "debug"):
                    problems.append(f"{variant}: unexpected APK manifest for {token}")
            if variant == "release" and any(
                re.search(rb"Lcom/onlyterp/terppilot/(?:lab/|voice/VoiceProbe)", archive.read(file))
                for file in archive.namelist() if re.fullmatch(r"classes\d*\.dex", file)
            ):
                problems.append("release: lab code present")
    practice = ROOT / "practice/build/intermediates/packaged_manifests"
    for variant in ("debug", "release"):
        manifest, = (practice / variant).glob("*/AndroidManifest.xml")
        tree = ET.parse(manifest)
        names = [p.get(ANDROID + "name") for p in tree.findall("uses-permission")]
        fixture = [r for r in tree.findall("application/receiver")
                   if r.get(ANDROID + "name", "").endswith(".Fixtures")]
        if "android.permission.INTERNET" in names or DUMP in names:
            problems.append(f"{variant}: Practice requests network access or DUMP")
        if variant == "debug":
            if len(fixture) != 1 or fixture[0].get(ANDROID + "permission") != DUMP:
                problems.append("Practice seed receiver must require DUMP")
        elif fixture or any(p.endswith(("_CONTACTS", "_CALENDAR", ".POST_NOTIFICATIONS")) for p in names):
            problems.append("Practice release includes contact, calendar or notification fixtures")
    return problems


def main():
    args = options(phone=False).parse_args()
    problems = []
    for description, check in (("texts", lambda: check_texts("app") + check_texts("practice")),
                               ("private words", check_private)):
        try:
            issues = check()
        except (OSError, ET.ParseError, KeyError, ValueError):
            issues = ["Cannot inspect " + description]
        problems.extend(issues)
        print(description, "FAIL" if issues else "OK", flush=True)
    for test in ("everyday_test.py", "check_test.py", "release_test.py", "phone_session_test.py"):
        if subprocess.run([sys.executable, "-B", str(ROOT / "lab" / test)],
                          stderr=subprocess.STDOUT).returncode:
            problems.append(f"{test} failed")
    result = build(args, ["--continue",
        ":core:test", ":app:testDebugUnitTest", ":app:assembleDebug", ":app:assembleRelease", ":practice:assembleDebug",
        ":app:lintDebug", ":practice:lintDebug", ":practice:assembleRelease"
    ])
    if result:
        problems.append("Tests, build or lint failed. See the build log.")
    else:
        for module, task in (("core", "test"), ("app", "testDebugUnitTest")):
            counts = [int(ET.parse(path).getroot().attrib["tests"])
                      for path in (ROOT / module / "build/test-results" / task).glob("TEST-*.xml")]
            print(f"{module}: {sum(counts)} tests")
            if not sum(counts):
                problems.append(f"No {module} tests found")
        try:
            issues = check_packages()
        except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError):
            issues = ["Cannot verify packaged debug and release manifests"]
        problems.extend(issues)
        if not issues:
            print("Lab requires DUMP in debug and is absent from the release APK.")
    for problem in problems:
        print("FAIL", problem)
    print("CHECKS FAILED" if problems else "ALL CHECKS PASSED")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
