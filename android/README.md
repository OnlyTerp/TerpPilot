# TerpPilot for Android

Speak or type a request. TerpPilot can open apps, read the screen, tap, type and scroll. Try a sum first. For a timer or help in another app, connect TerpPilot to Android’s Accessibility service. Longer requests need a “brain”, an AI model you choose.

**Early preview.** Check the app before repeating a request. Even a result marked **Done** can be wrong.

[Manual](docs/MANUAL.md) · [What leaves this phone](docs/PRIVACY.md) · [Test report](docs/TESTS.md)

## Install

You need Android 11 or later. Look for a signed Android file (`TerpPilot.apk`) on the project’s [GitHub releases page](https://github.com/OnlyTerp/TerpPilot/releases). If one is available, open it on your phone and tap **Install**. [Blocked while installing?](#blocked-while-installing) If there’s no APK, build from source.

With Android SDK 36, open this folder in Android Studio, select **app** and press **Run**. Or use JDK 17 or 21 and run `./gradlew :app:assembleDebug` here (`.\gradlew.bat :app:assembleDebug` on Windows). Install `app/build/outputs/apk/debug/app-debug.apk` on a test device. This build includes test controls. Use a signed release for everyday use.

### Blocked while installing?

Check that the file came from the releases page above. After resolving a block, reopen it in **Files** or your browser.

- **Android says that your phone isn’t allowed to install unknown apps from this source**: tap **Settings** in that message and turn on **Allow from this source**. After installing, turn it off again under Android’s **Settings → Apps → Special app access → Install unknown apps**.
- **Google Play Protect**: tap **Scan app** if it offers that. If the scan passes, go on with **Install**. If Play Protect blocks the file, stop.
- **Auto Blocker on a Samsung Galaxy**: the controls may look different on your phone. Check **Settings → Security and privacy → Auto Blocker**. If you turn it off to install, turn it back on immediately. Leave managed settings alone.

If the switch for TerpPilot is grey under Accessibility, tap **Can’t turn it on?** on the connection page of setup. **Connect it** on Home opens that page again. The app leads you through [three steps](docs/MANUAL.md#if-android-blocks-the-switch).

### Update

Open **Settings → Help and about → Look for a new version**. It opens GitHub. Compare the release with the version shown in **Help and about**. Open the new APK and choose **Update**. The signing key must match. If Android reports a conflict, check the source before doing anything else. Uninstalling erases your data.

## Try it

On a first start, try all six pages without granting access or choosing a brain.

1. Tap **Get started**, then **Skip this step** (or **Skip**) on the connection page.
2. Choose **I’d rather type** if offered. Tap **Continue**. Leave **No brain for now** selected and tap **Go on without a brain**.
3. Tap **Do it** for “What is 17 times 23?” You should get 391. Tap **Continue**, then **Start using TerpPilot**.

Add sensitive apps under **Settings → Asking first → Private apps**. On Home, tap **Connect it** or **Connect TerpPilot** for [Accessibility](docs/MANUAL.md#first-start). If setup is unfinished, tap **Go on where you stopped**. In another app, hold the bubble for **Type**. With microphone access and speech support, tap it to talk.

Use **Stop** to end a request. What it did before stays, so check the other app for changes or drafts. See [the bubble](docs/MANUAL.md#the-bubble), [routines](docs/MANUAL.md#routines) and [widgets, Quick Settings and the side button](docs/MANUAL.md#widgets-tile-and-side-button).

[Read each question](docs/MANUAL.md#when-it-asks) before saying yes. TerpPilot asks before sends, purchases, calls and deletions it recognizes. Misleading labels can fool it. If two prices could be the total, check and finish in the app yourself.

## What leaves your phone

Open **Settings → What leaves this phone** to see what can leave, when and to whom. **No brain** keeps requests out of AI chat services. A brain can receive screen text, recent conversation and notes, even with **History** off. Screen pictures for a brain start off. Without a brain, a search still goes to Google or the app you name. Speech services, connection checks and other apps can send data too. See [what each gets](docs/PRIVACY.md).

## What we tested

A TalkBack check on an Android 16 emulator found faults. Two have changed since, but we haven’t repeated the check. Approval questions deliberately keep keyboard focus in the other app. We haven’t tried a real phone yet. See the [test report](docs/TESTS.md).

## For developers

Run `python lab/check.py` here with Python 3.11 or later, the JDK and the SDK. For `python lab/phone.py`, use a disposable emulator without accounts. It installs debug apps, types, taps and changes settings. See [how to run the tests](docs/TESTS.md#run-them-yourself).

### Making a release

`python lab/release.py` builds and checks the release APK. Without signing credentials it leaves the new APK unsigned. See [Putting out a version](docs/RELEASE.md#for-every-version).

[Core](core/) runs without Android. [App](app/) uses Android. [Practice](practice/) supplies test screens for the [lab scripts](lab/). See the [Apache 2.0 licence](../LICENSE) and [notices](NOTICE).
