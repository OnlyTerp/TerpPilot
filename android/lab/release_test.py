import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import release


class ReleaseTest(unittest.TestCase):
    def test_rejects_debug_application_id(self):
        root = ET.fromstring('<manifest package="com.onlyterp.terppilot.debug"><application/></manifest>')
        with self.assertRaisesRegex(ValueError, "application ID"):
            release.check_manifest(root)

    def test_manifest(self):
        for extra in (
            '<uses-permission android:name="android.permission.DUMP"/>',
            '<uses-permission-sdk-23 android:name="android.permission.CAMERA"/>',
            '<queries><package android:name="example"/></queries>',
            '<instrumentation android:name="example"/>',
            '<application android:debuggable="true"/>',
            '<application android:allowBackup="true"/>',
            '<activity-alias android:exported="true" android:name="example"/>',
            '<receiver android:exported="false" android:name=".lab.Lab"/>',
            '<service android:exported="true" android:name="com.onlyterp.terppilot.widgets.TalkTile"/>',
        ):
            with self.subTest(extra=extra):
                root = ET.fromstring(f'<manifest package="com.onlyterp.terppilot" xmlns:android="{release.A[1:-1]}"><application android:allowBackup="false" '
                                     'android:fullBackupContent="false" android:dataExtractionRules="@xml/nothing_leaves" '
                                     'android:networkSecurityConfig="@xml/network"/></manifest>')
                release.check_manifest(root)
                node = ET.fromstring(f'<root xmlns:android="{release.A[1:-1]}">{extra}</root>')[0]
                app = root.find("application")
                if node.tag == "application":
                    app.attrib.update(node.attrib)
                elif node.tag in ("activity-alias", "receiver", "service"):
                    app.append(node)
                else:
                    root.append(node)
                with self.assertRaises(ValueError):
                    release.check_manifest(root)

    def test_missing_or_outdated_notices(self):
        licence = (release.ROOT.parent / "LICENSE").read_bytes()
        notice = (release.ROOT / "NOTICE").read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            apk = Path(folder) / "test.apk"
            for missing in ("assets/LICENSE", "assets/android/NOTICE"):
                for stale in (False, True):
                    with self.subTest(missing=missing, stale=stale), ZipFile(apk, "w") as archive:
                        for name, content in (("assets/LICENSE", licence), ("assets/android/NOTICE", notice)):
                            if name != missing:
                                archive.writestr(name, content)
                            elif stale:
                                archive.writestr(name, b"old")
                        with self.assertRaisesRegex(ValueError, missing):
                            release.check_notices(archive)

    def test_size_and_debug_data(self):
        with tempfile.TemporaryDirectory() as folder, patch("builtins.print"):
            apk = Path(folder) / "test.apk"
            with ZipFile(apk, "w") as archive:
                archive.writestr("classes.dex", b"")
            with patch.object(release, "BASE_BYTES", 200):
                with apk.open("ab") as out:
                    out.write(bytes(220 - apk.stat().st_size))
                release.check_apk(apk)
                with apk.open("ab") as out:
                    out.write(b"x")
                with self.assertRaises(ValueError):
                    release.check_apk(apk)
            for name, data in (("assets/everyday.json", b""), ("classes2.dex", b"Lcom/onlyterp/terppilot/voice/VoiceProbe;")):
                with ZipFile(apk, "w") as archive:
                    archive.writestr(name, data)
                with self.assertRaises(ValueError):
                    release.check_apk(apk)

    def test_incomplete_or_local_signing(self):
        with patch.dict(os.environ, {"TERP_KEYSTORE": "test"}, clear=True), self.assertRaises(ValueError):
            release.main()
        with self.assertRaises(ValueError):
            release.sign(None, Path(__file__).resolve())


if __name__ == "__main__":
    unittest.main()
