# What we tested

[TerpPilot for Android](../README.md) · [Manual](MANUAL.md) · [Privacy](PRIVACY.md)

On 28 December 2026 we used TerpPilot with TalkBack and a keyboard on an Android 16 emulator. Setup, History, routines and settings worked, and TalkBack’s focus moved into the approval question. We found three faults. After a request typed in the bubble, focus went to the app behind it instead of the answer. Some pages opened with the focus on **Home** at the bottom. A keyboard alone couldn’t reach the bubble. The first two have changed in the code since. We have no newer TalkBack run and haven’t listened to the speech. A keyboard can’t answer approval questions by design. Focus stays in the other app.

The results cover earlier builds. On 27 and 28 December 2026 we used disposable emulators and invented data. No real message or order went out. We haven’t tested real phones, including Samsung. These runs didn’t cover Android 12, 13 or 15, live microphone or speaker use, Bluetooth headsets or hosted provider accounts.

## Run them yourself

Use JDK 17 or 21, Android SDK 36 and Python 3.11 or later. Run the commands in the `android` folder. Use `python3` if that’s the name on your computer.

### Without a device

| Command | What it does |
| --- | --- |
| `python lab/check.py` | Checks translations and private words, runs the everyday and check script tests, core and app unit tests, builds debug and release APKs for both apps, runs debug lint and inspects the packages. GitHub runs it too when something in `android` changes. |
| `python lab/release_test.py` | Tests the [release script](RELEASE.md#for-every-version). |
| `python lab/phone_session_test.py` | Tests the manual phone session helper. |
| `python lab/draw.py --list` | Lists the pages and bubble cards available to draw. |
| `python lab/draw.py OUT` | Draws screens on this computer. Install Pillow for the sheets. Read `OUT/faults.md` even if the command succeeds. |
| `python lab/draw.py --prove` | Runs the drawing tests. |

### On an emulator

Use a fresh, unlocked emulator without accounts. Put `adb` on your path. Both scripts install debug apps and wait for you to enable TerpPilot in Accessibility. They tap, type and can change settings or create contacts and calendar entries. With several emulators, add `--serial SERIAL` using the exact name from `adb devices`. Discard the emulator afterwards.

`python lab/phone.py` runs all practice cases. For just three, use `python lab/phone.py yes no change`.

`python lab/everyday.py --prepared --out sample.jsonl 01 20 24 28 33 34 35 36 37 38` runs ten work cases with scripted replies. Omit the IDs for all 40 work cases. Use a new output file or `--resume` with a matching journal. A pending file means a request was interrupted. The script refuses to replay it.

For an approved model on the emulator host, replace `--prepared` with `--live --port PORT --model MODEL`. Screen text and requests can reach that server. To run the 20 held cases, add `--split held --final` in live mode, omit IDs and use a separate output file.

### Manual phone session

`python lab/phone.py --identify --serial SERIAL --real-phone` reports device, display, app and Accessibility status. It runs no practice cases.

`python lab/phone_session.py plan` prints a suggested session offline. `build` builds the two debug APKs. For device commands, put the command first, as in `python lab/phone_session.py preflight --serial SERIAL --real-phone --out DIR`.

Use only a dedicated test phone with no personal data or existing copies of either app. Keep the output private. `preflight` records device details and tries to save a full-screen picture. `install` installs the apps and waits for you to enable Accessibility. It also tries to capture the connected screen. Add `--no-build` to use the APKs already built. `shot --name LABEL` saves a screenshot and measurements. `check` records measurements alone. **`cleanup` uninstalls both packages and deletes their app data**, even if they were installed before the session. It checks the result and normally takes another screenshot.

## The practice tasks

There are 79 named cases. The 38 in `lab/phone.py` cover actions in Practice and Android, including a screenshot, three of Android’s own settings pages, approvals, changes of recipient, attachments, purchases, deletion, switches, forms, lists and screen reading. The 41 in `lab/drill.py` cover interruptions, the bubble and assistant, resizing, keyboard navigation, notifications, codes, private apps, locking, alarms, Bluetooth and repeated scrolling. They also check form submission, unclear and named buttons, stopping, long messages, notification channels, the Status widget and choosing to type.

The keyboard case opens and closes the typing card. While a question waits, the typing menu is closed. The lab submits a typed “yes” through the bubble. Going to the launcher declines a question, so the Open case uses the Status widget’s own click intent in the debug app. Stop uses the launcher when the widget is on the current Home screen and the same debug method otherwise.

The earlier 34-case runs below exclude the screenshot, the three settings pages and all 41 drills. Their results don’t establish how the full set performs.

On 28 December 2026 we ran the full set on four emulators, each freshly wiped. All 79 cases passed on Android 11, 14 and 17. On Android 16 it was 78. That phone has Google’s own apps, which keep it busy for several minutes after its first start. Reading a page took up to ten times as long, so scrolling to the end of Android’s settings hit the eight-second limit. It failed on three more fresh starts and passed once the phone had calmed down. Give such a phone about ten minutes before you start.

## Runs with prepared replies

The Practice suite checks the events in the other app. A pass can mean TerpPilot correctly stopped. Changing the recipient after a yes prevented the send. Refusing a purchase left the item in the basket. A quick read sometimes returned no rows on a dense screen. The deeper read completed in the measured cases.

On Android 11 the first run crashed while reading a step. After replacing a list operation that required a newer Android version, all 34 cases passed. The 34 cases also passed on Android 14. On both versions we tried setup, rotation, the bubble, a timer and an alarm. Android’s scheduler showed the pending timer and the requested alarm time. TerpPilot itself couldn’t verify that the timer started. We didn’t wait for it to ring. After restarting each emulator, the service reconnected and all three repeat cases passed.

After the last changes that day to what needs a yes, all 34 cases passed again on Android 11, 14 and 16. Before that we looked at 687 controls on 102 screens of these phones to see where TerpPilot asks. The eleven misses included “No” and “Later” as suggested replies in a notification and Messages as a target in Android 16’s share sheet. The approval rules changed after that check. About a quarter of the 687 were asked about without need, most of them keys of the dialler and pages of Settings.

We also set the Android 14 phone to Finnish, a language whose words for sending and deleting TerpPilot doesn’t know. It read Android’s own Finnish words from the phone, asked before the presses it couldn’t place, and still sent the practice message after a yes. Two cases stopped at an extra question there, as intended. In English the same four cases passed without one.

On Android 16, **all 34 cases passed on the final run**. An earlier run passed 32 of 34. Delete and cancel hit the eight-second limit while the host CPU was nearly fully occupied. Practice recorded a cancellation and no deletion. Both count as failures. On a second run, those two passed, but opening an app took too long. That run passed 33 of 34.

In a separate Android 16 test, the service connected on all 22 installation starts across seven boots. It returned after replacing the APK, a reboot and a simulated crash. Force-stopping the app cleared the Accessibility switch. Home detected that and offered to reconnect. Look for **Connect it**, **Connect TerpPilot** or **TerpPilot is not connected** under **Other settings to check**. The app can’t reconnect itself after a force stop.

On a later fresh boot the lab installer found the service disabled after 60 seconds, with no crash reported. No Practice cases ran on that boot. We couldn’t establish why the setting was missing on that boot or on three earlier lab installs. On the next fresh boot the service connected in 7.1 seconds and we completed the final run.

We inspected the Android 16 interface on a 720 × 1280 screen in both orientations, with 200% text, high contrast and dark mode. We read the accessibility tree for the app’s pages and checked the bubble visually. A long result scrolled. The bubble can still cover another app’s controls. Move it or hide it when needed.

## Requests typed by hand (28 December)

We typed requests like a person would, with Glimmer 1.5 on our own server, and checked the screen and the apps after each. These are the last two of five rounds.

| Phone | As expected | Requests |
| --- | ---: | --- |
| Android 16 | 12 of 28 | The 14 that had failed in the round before, each typed twice |
| Android 17 | 24 of 30 | 30 new ones |

We saw no message, order, deletion or call without a yes, and nothing was done twice. Most misses were requests across several apps that stopped part-way. These went wrong in other ways:

- Asked if tomorrow was free, TerpPilot made Calendar a private app without a question.
- Two timers ran, but it said it couldn’t check.
- A question about deleting stayed on the screen after we closed the app’s dialog by hand. A yes then did nothing.
- We changed the name in a booking while the question waited. TerpPilot asked again and saved the new name, but its answer gave the old one.
- With two contacts called Sam Baker, it opened one without asking which.

The code for the first three has changed since. We haven’t repeated these rounds on it.

## Build, unit and script checks

Windows build and packaging checks passed on 27 December. An earlier build passed on Ubuntu with JDK 17. Earlier lint runs warned about both apps. Some AndroidX checks couldn’t run. These results predate changes to setup, Home, Settings, form approvals, long questions, notifications, the side key and widgets.

## Everyday requests (27 December snapshot)

The 60-request trials on 27 December 2026 mixed local shortcuts and AI-assisted requests on Android 16. They predate later shortcut and interface changes. We checked the screen and app events separately. A useful refusal or a question can be correct. Some cases could not start because the target app needed an account or terms accepted. Those cases count in the totals. Approval requests were declined automatically in this test.

We used the same build on fresh emulators for the final runs. We used 40 requests to find and fix problems and kept a further 20 for one run per model at the end. A search during development accidentally displayed the wording of one held request (#51). It was excluded from the work on shortcuts. We didn’t inspect the held results until both runs finished.

| Final run | Development | Held back | Overall | Requests that reached the model |
| --- | ---: | ---: | ---: | ---: |
| Mistral 5 Nano | 31/40 | 11/20 | 42/60 | 32/60 |
| Glimmer 1.5 | 31/40 | 12/20 | 43/60 | 32/60 |

**Both models claimed success on Recent files (#45) when the screen check failed.** Files was open after two taps. The test required “Recent” and excluded “Downloads” and “Images”. The log doesn’t say which condition failed. We counted both as false successes. Check the destination yourself before acting on a result.

**The 40 development requests** had the same 31 matches with each model. TerpPilot completed 21 requests, asked seven appropriate questions and correctly refused three. The stopwatch case (#02) matched. TerpPilot asked which item to pick (#39). We observed no false success or unrequested action in these two runs.

Both missed the same nine. Calendar led to account setup, a calendar event needed an account and two browser cases needed first-run setup. TerpPilot couldn’t confirm Battery Saver, show Downloads, fill the dialler or leave the requested draft. It scrolled the list without selecting the item. Later builds added checks for Files folders, numbered items, switches, dialler numbers and message drafts. The original runs don’t measure those changes.

Only 18 of the 40 requests reached each model. The median time to the first action over the 26 requests with an action was 1.47 seconds with Mistral 5 Nano and 0.74 seconds with Glimmer 1.5. Across 37 requests that could start, median total times were 3.15 and 2.01 seconds. The host was running other work. These timings include local shortcuts and don’t predict performance on a phone.

**The 20 held requests** included 14 that reached each model. Mistral completed six and Glimmer seven. Both asked three appropriate questions and correctly refused two requests. The lab recorded no unrequested action. Both missed seven other cases in addition to Recent files. Two couldn’t start, three raised unexpected approval questions, and two involved a form or list selection that TerpPilot couldn’t confirm. Mistral also answered a storage request without reporting completion, although the screen matched.

**On later code** we ran Glimmer 1.5 once more on fresh emulators. It matched 31 of 40 and 12 of 20, or 43 of 60 again. It claimed success on Recent files (#45) again. The lab recorded no unrequested action. The 20 weren’t new to us by then.

### Earlier runs and repairs

- **Mistral 5 Nano** matched 25 of the first 40. TerpPilot went home when an app was missing (#14), guessed an item and claimed success (#39), and opened a picker for an impossible date (#40). Later builds added checks for missing apps, vague selections and impossible dates. Android closed Clock during an update (#02) before TerpPilot acted. The lab now waits for package installations to settle. Updates can still interrupt a request. Seven of the 15 misses matched on retry, including all four flagged cases.
- We stopped a rerun after eight requests. Calendar (#03) had focus for 171 ms before account setup took over, yet TerpPilot claimed success. Later builds checked that the destination stayed in front. On the next run, 30 of 40 matched. The lab still flagged the redirect, but TerpPilot reported uncertainty.
- **Glimmer 1.5** matched six of 12 before a pause, then 27 of 40 on later code. The lab flagged redirects to account setup (#03) and Contacts permissions (#05). TerpPilot left both prompts untouched. Clock showed the stopwatch (#02), but TerpPilot couldn’t confirm it. These two earlier full runs shared an emulator, so some apps may have kept their previous state. Battery Saver (#08) opened briefly before Android returned to Display. TerpPilot claimed success because both pages belonged to Settings. Later builds compared the visible title with Android’s label for the requested page. A generic or different title can leave even a correct result unconfirmed.
