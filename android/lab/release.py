"""Build and inspect one Android release. Signing is optional. See README.md."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "app/build"
BASE_BYTES = 7_132_240
A = "{http://schemas.android.com/apk/res/android}"
APP = "com.onlyterp.terppilot."
LOCAL = APP + "DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"
PERMISSIONS = {LOCAL, "com.android.alarm.permission.SET_ALARM"} | {"android.permission." + name for name in (
    "INTERNET", "RECEIVE_BOOT_COMPLETED", "ACCESS_NETWORK_STATE", "BLUETOOTH", "RECORD_AUDIO", "FOREGROUND_SERVICE",
    "FOREGROUND_SERVICE_MICROPHONE", "POST_NOTIFICATIONS", "MODIFY_AUDIO_SETTINGS", "WRITE_SETTINGS", "ACCESS_NOTIFICATION_POLICY")}
EXPORTED = {
    ("activity", APP + "ui.MainActivity"): None,
    ("activity", APP + "ui.Assistant"): "android.permission.STATUS_BAR_SERVICE",
    ("activity", APP + "widgets.ConfigureWidget"): None,
    ("service", APP + "widgets.TalkTile"): "android.permission.BIND_QUICK_SETTINGS_TILE",
    ("receiver", "androidx.profileinstaller.ProfileInstallReceiver"): "android.permission.DUMP",
}
QUERIES = {
    (("action", "android.intent.action.MAIN"), ("category", "android.intent.category.LAUNCHER")),
    (("action", "android.speech.RecognitionService"),),
    (("action", "android.intent.action.TTS_SERVICE"),),
    (("action", "android.provider.Telephony.SMS_DELIVER"),),
    (("action", "android.intent.action.VIEW"), ("data", "https")),
}


def check_manifest(root):
    if root.get("package") != APP.rstrip("."):
        raise ValueError("Unexpected release application ID")
    app = root.find("application")
    for attr, want in {"debuggable": "false", "testOnly": "false", "allowBackup": "false", "fullBackupContent": "false",
                       "dataExtractionRules": "@xml/nothing_leaves", "networkSecurityConfig": "@xml/network"}.items():
        default = "false" if attr in ("debuggable", "testOnly") else None
        if app.get(A + attr, default) != want:
            raise ValueError("Unexpected " + attr)
    for node in root:
        name = node.get(A + "name", "")
        if node.tag.startswith("uses-permission") and name not in PERMISSIONS:
            raise ValueError("Unreviewed permission " + name)
        if node.tag == "permission" and (name != LOCAL or node.get(A + "protectionLevel") != "signature"):
            raise ValueError("Unreviewed permission declaration " + name)
    for query in root.findall("queries/*"):
        parts = tuple((x.tag, x.get(A + ("scheme" if x.tag == "data" else "name"))) for x in query)
        if query.tag != "intent" or parts not in QUERIES:
            raise ValueError("Unreviewed package visibility query")
    for node in app:
        name = node.get(A + "name", "")
        if re.search(r"\.(lab|practice|debug|VoiceProbe)(\.|$)", name) or node.tag == "profileable":
            raise ValueError("Test hook " + name)
        if node.get(A + "exported", "false") != "false" or (A + "exported" not in node.attrib and node.find("intent-filter") is not None):
            key = node.tag, name
            if key not in EXPORTED or node.get(A + "permission") != EXPORTED[key]:
                raise ValueError("Unreviewed export or protection " + name)
    if root.find("instrumentation") is not None:
        raise ValueError("Test instrumentation")
    rules = ET.parse(ROOT / "app/src/main/res/xml/nothing_leaves.xml")
    for mode in ("cloud-backup", "device-transfer"):
        excluded = {x.get("domain") for x in rules.findall(mode + "/exclude") if x.get("path", ".") == "."}
        if not {"root", "file", "database", "sharedpref", "external"} <= excluded:
            raise ValueError("Incomplete exclusions for " + mode)


def check_size(path):
    size = path.stat().st_size
    if size * 10 > BASE_BYTES * 11:
        raise ValueError(f"{size} bytes exceeds the 10% growth allowance")
    return size


def check_notices(archive):
    for name, source in (("assets/LICENSE", ROOT.parent / "LICENSE"), ("assets/android/NOTICE", ROOT / "NOTICE")):
        if name not in archive.namelist() or archive.read(name) != source.read_bytes():
            raise ValueError("Missing or outdated " + name)


def check_apk(path):
    size = check_size(path)
    with ZipFile(path) as apk:
        for entry in apk.infolist():
            if entry.filename == "assets/everyday.json" or (entry.filename.endswith(".dex") and
                    re.search(rb"Lcom/onlyterp/(?:practice/|terppilot/(?:lab/|voice/VoiceProbe))", apk.read(entry))):
                raise ValueError("Test code or fixtures in " + entry.filename)
        print(size, "bytes. Largest entries by packed bytes:")
        for entry in sorted(apk.infolist(), key=lambda f: -f.compress_size)[:8]:
            print(entry.compress_size, entry.filename)


def sign(apk, store):
    if store.is_relative_to(ROOT.parent) or not store.is_file():
        raise ValueError("Use a keystore file outside the repository")
    tools = Path(os.environ["ANDROID_HOME"]) / "build-tools"
    sdk = max((p for p in tools.iterdir() if re.fullmatch(r"\d+\.\d+\.\d+", p.name)), key=lambda p: tuple(map(int, p.name.split("."))))
    java = Path(os.environ["JAVA_HOME"]) / "bin/java"
    signer = [java, "-jar", sdk / "lib/apksigner.jar"]
    passwords = ["--ks-pass", "env:TERP_STORE_PASS"]
    if "TERP_KEY_PASS" in os.environ:
        passwords += ["--key-pass", "env:TERP_KEY_PASS"]
    out = BUILD / "outputs/TerpPilot.apk"
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        aligned, signed = Path(folder) / "aligned.apk", Path(folder) / "signed.apk"
        subprocess.run([sdk / ("zipalign.exe" if os.name == "nt" else "zipalign"), "-P", "16", "4", apk, aligned], check=True)
        subprocess.run(signer + ["sign", "--ks", store, *passwords, "--out", signed, aligned], capture_output=True, stdin=subprocess.DEVNULL, check=True)
        result = subprocess.run(signer + ["verify", "--print-certs", signed], capture_output=True, check=True)
        digest, = re.findall(rb"certificate SHA-256 digest: ([a-fA-F0-9]{64})", result.stdout)
        print(check_size(signed), "bytes signed")
        signed.replace(out)
    print("Certificate SHA-256:", digest.decode())
    return out


def main():
    env = os.environ.copy()
    store = env.pop("TERP_KEYSTORE", None)
    password = env.pop("TERP_STORE_PASS", None)
    separate = env.pop("TERP_KEY_PASS", None)
    if any(x is not None for x in (store, password, separate)) and not (store and password):
        raise ValueError("Set both TERP_KEYSTORE and TERP_STORE_PASS or neither")
    wrapper = ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")
    subprocess.run([wrapper, ":app:assembleRelease", "--max-workers=3"], cwd=ROOT, env=env, check=True)
    manifest, = (BUILD / "intermediates/packaged_manifests/release").glob("*/AndroidManifest.xml")
    check_manifest(ET.parse(manifest).getroot())
    apk = BUILD / "outputs/apk/release/app-release-unsigned.apk"
    check_apk(apk)
    with ZipFile(apk) as archive:
        check_notices(archive)
    if store:
        apk = sign(apk, Path(store).resolve())
    else:
        print("Unsigned. No signing certificate.")
    print(apk.relative_to(ROOT), "SHA-256:", hashlib.sha256(apk.read_bytes()).hexdigest())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error) if isinstance(error, ValueError) else "Build or signing failed. Check the SDK, keystore and credentials.")
