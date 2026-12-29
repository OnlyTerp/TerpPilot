# Putting out a version

**Look for a new version** opens [GitHub releases](https://github.com/OnlyTerp/TerpPilot/releases). Publish one signed APK with [installation help](../README.md#install).

## Before the first release

The release package is `com.onlyterp.terppilot`. It uses Accessibility to read and act in other apps. Check the current [Google Play Accessibility policy](https://support.google.com/googleplay/android-developer/answer/10964491) before considering store distribution. Check [Android developer verification](https://developer.android.com/developer-verification/guides) for the intended devices and countries.

## Make the signing key once

Keep the keystore and its password outside the repository. Back them up securely. Updates need the same signing identity. TerpPilot Debug uses the separate ID `com.onlyterp.terppilot.debug` and has its own settings and permissions. The lab tools target this debug ID. Older debug builds shared the release ID. Installing the new debug build leaves them in place and does not migrate their data. Do not uninstall an older build unless you intend to erase its data.

The APK stores compressed DEX files to stay within the existing download limit. Android can extract them at install time, so download size does not measure installed size. The normal Android check runs the release manifest and APK checks on the unsigned build without signing it.

Run this in a private directory outside the repository. Java’s `keytool` asks for a password and certificate details. The certificate is public.

```
keytool -genkeypair -keystore terppilot.p12 -storetype PKCS12 -alias terppilot -keyalg RSA -keysize 4096 -validity 10000
```

## For every version

Run these commands in the `android` folder. Keep signing credentials out of the environment until the signing step.

1. Raise `versionCode` and set `versionName` in [app/build.gradle.kts](../app/build.gradle.kts). The minimum is Android 11 (API 30). The compile and target SDKs are both 36 (Android 16).
2. Run `python lab/check.py` and `python lab/release_test.py`. See the [other checks](TESTS.md#run-them-yourself).
3. Run `python lab/release.py` without signing variables. It builds the release, checks the manifest, backup exclusions, test files and size, then prints the SHA-256 of `app/build/outputs/apk/release/app-release-unsigned.apk`. An unsigned run can leave an older signed file in place.
4. For signing, set `JAVA_HOME` and `ANDROID_HOME`. The script uses the newest numbered SDK build-tools directory for `zipalign` and `apksigner`. Set `TERP_KEYSTORE` to the path of the single-key file outside the repository and `TERP_STORE_PASS` to its password. Set `TERP_KEY_PASS` only for a separate key password. Run `python lab/release.py` again. It rebuilds, checks, aligns, signs and verifies the APK.
5. Confirm the run succeeded and printed both hashes. Compare the **certificate SHA-256** with the previous release. Check the **file SHA-256** against the signed `app/build/outputs/TerpPilot.apk`. Both unsigned and signed APKs must stay within 10% growth over the 7,132,240-byte reference in [lab/release.py](../lab/release.py). Investigate changes before revising the reference or permission lists.
6. On a dedicated test device, run `adb install -r app/build/outputs/TerpPilot.apk` over the previous release. Check settings, keys, private entries, routines, notes, history, widgets, Accessibility and the bubble. Check **Open** on a question notification. Try a clean install separately.
7. Attach the verified signed APK and its file SHA-256 to the GitHub release. Include update instructions.

## Release manifest

Compare the packaged manifest, including AndroidX entries, with the lists in `lab/release.py`. The script checks permission names, query patterns and exported components against those lists. Check for missing entries and verify the Bluetooth SDK limit separately.

| Permission | Why |
| --- | --- |
| INTERNET | Reach a selected model or speech server. |
| RECEIVE_BOOT_COMPLETED | Keep the daily history cleanup job across restarts. |
| ACCESS_NETWORK_STATE | Check whether the phone is online. |
| BLUETOOTH, up to Android 11 only | Say whether Bluetooth is on. |
| RECORD_AUDIO | Hear a request when the person chooses to speak. |
| FOREGROUND_SERVICE | Keep a user-started listening session alive outside the app. |
| FOREGROUND_SERVICE_MICROPHONE | Identify that foreground service as a microphone user. |
| POST_NOTIFICATIONS | Show listening status, **Stop** during work and **Open** on the silent **Questions** channel. |
| com.android.alarm.permission.SET_ALARM | Hand timers and alarms to Clock. |
| MODIFY_AUDIO_SETTINGS | Change volume or ring mode on request. |
| WRITE_SETTINGS | Optional **Change system settings** for brightness. |
| ACCESS_NOTIFICATION_POLICY | Optional **Do Not Disturb access** for Do Not Disturb and changes to or from silent mode. |
| com.onlyterp.terppilot.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION | AndroidX declares and uses this signature permission for private runtime receivers. |

| Exported component | Why |
| --- | --- |
| ui.MainActivity | Launch TerpPilot from the app drawer. |
| ui.Assistant | Android invokes the assistant window with STATUS_BAR_SERVICE. |
| widgets.ConfigureWidget | The launcher configures a widget. |
| widgets.TalkTile | System UI binds the Quick Settings tile with BIND_QUICK_SETTINGS_TILE. |
| androidx.profileinstaller.ProfileInstallReceiver | AndroidX profile installation and benchmarking tools require DUMP. The app never requests DUMP. |

| Package query | Why |
| --- | --- |
| MAIN with LAUNCHER | Find launchable apps by name. |
| RecognitionService | Find speech recognizers. |
| TTS_SERVICE | Find installed voices. |
| SMS_DELIVER | Identify the default messaging app for unsent drafts. |
| VIEW with https | Identify browsers before working with web addresses. |

The non-exported Accessibility service requires `BIND_ACCESSIBILITY_SERVICE`. It can read window content, perform gestures and take pictures. The cleanup service requires `BIND_JOB_SERVICE`. These are requirements for callers. The app doesn’t request either permission.

Backup and full backup are off. Check [the cloud and device transfer exclusions](../app/src/main/res/xml/nothing_leaves.xml). The no-backup directory holds app data, including the API key file encrypted with Android Keystore. Check that screenshots omit the assistant window and bubble approval card. [Other pages can appear](PRIVACY.md#pictures-of-the-screen).

The app allows cleartext at the Android level. Its model and speech clients restrict HTTP to checked local addresses and bypass proxies for HTTP. HTTP with a key requires loopback. Preset model providers and speech servers reject redirects. A custom model server may redirect to another path with the same scheme, host and port. See [Address.kt](../core/src/main/kotlin/terp/core/brains/Address.kt) and [AddressCall.kt](../core/src/main/kotlin/terp/core/brains/AddressCall.kt).
