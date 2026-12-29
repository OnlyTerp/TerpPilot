# What leaves this phone

[TerpPilot for Android](../README.md) · [Manual](MANUAL.md) · [Test report](TESTS.md)

Open **Settings → What leaves this phone**. It sorts **Requests**, **Pictures of the screen**, **Your voice** and **Spoken answers** by when they can leave: **Can leave when used**, **After Accessibility connects** or **Stays on this phone**. Tap one to see who gets what and the full server address. The button inside, such as **Change where requests go**, opens the setting.

At first, **No brain** is selected, screen pictures are off and speech recognition stays on the phone. An offline voice reads answers if available. TerpPilot has no analytics or automatic reports.

“No brain or speech service gets anything with your current settings” on that page and “No online service set up” in **Settings** refer only to those four rows. **After Accessibility connects** means that the brain you chose gets no requests until then. **Other ways data can leave** names the rest: connection checks, searches, directions, drafts and saved screenshots. Saying no to an action can’t recall data already sent.

## Requests

With **No brain**, no request goes to a chat model. Searches and directions still go to [other apps](#other-apps). Checking a connection can still contact a provider and send a key before Accessibility connects.

With Accessibility connected, a request that needs a brain goes to your server, OpenAI, OpenRouter, Google Gemini or Anthropic for Claude. OpenRouter passes it to the model provider. Even your own server may use the internet. Check with each service about costs and how long it keeps data. Every service or server also sees the internet address you connect from. TerpPilot gives only its own name with a connection, not the phone’s model or Android version.

The brain can receive your request, additions while it works, earlier replies, steps and results. Each step of a routine can be a request. It can also receive app names, page titles, web addresses, controls, selected text, unsent drafts and other text on the screen. This can happen again after each step. It can get the date, time, time zone, volume, next alarm, the last 20 notes and the last 30 routine names. TerpPilot leaves its own pages out of the screen text.

A short request handled on the phone can go along with a later one. TerpPilot uses up to four recent exchanges from the last three minutes, even with **History** off. It checks their age when each request or routine step starts. Turning the screen off clears this conversation. It doesn’t erase unsent drafts.

## Pictures of the screen

**Settings → Brain → Screen pictures** lets a supported model request pictures of the app in front. Changing the model or connection turns it off. TerpPilot checks for private screens and recognized password fields before taking a picture, and takes none while it hides a code in the text of that screen. It captures one window. **It can miss a code, and nothing in the picture is covered up.**

“Take a screenshot” saves a separate picture in your gallery under `Pictures/Screenshots`, even with **Screen pictures** off. TerpPilot doesn’t upload that file to the brain. Photo apps may sync it. Both kinds of picture need Android 14 or later.

TerpPilot asks Android to block screenshots of the digital assistant window and the bubble’s approval question. Other bubble cards, widgets and ordinary pages such as **History** can appear in screenshots and screen recordings. The API key field hides what you type.

## Your voice

Tap **Talk** or start a temporary **Say “Hey Terp”** session in voice settings. TerpPilot doesn’t save recordings. The recognizer gets sound before TerpPilot can check the words. Never dictate passwords, recovery phrases or codes. TerpPilot checks requests, notes and routines for words such as “password” or “PIN”. It can miss secrets, especially bare numbers.

Under **Settings → Hearing and voice**, **Understand me on this phone only** requires Android 12 or later and an installed recognizer. From Android 13, a tap on **Talk** can also give the on-device recognizer app names and short labels from the screen, at most 80 in all, to help it hear a new request. Private apps can be among the app names. Labels never come from a screen TerpPilot recognizes as private. TerpPilot can ask the speech service about language support without recording audio. Android may go online to download speech support or voices.

Choosing **Use Android’s service** or saving a listening server turns that switch off. Turning it back on keeps a saved server address. Turning it off again can send speech there. Check **Speech goes to**. Android’s speech service may send audio online, including a spoken yes or no. A **Server that listens** gets the recording and a language code, by default the menu language. The bubble doesn’t offer spoken approval with that server.

## Spoken answers

With **Answer out loud** on, an offline voice reads answers unless you choose a **Server that speaks**. That server gets answer text, including short local results, even if playback fails. TerpPilot checks for a call before sending text. A call that starts later can interrupt playback after the text has gone. With automatic reading off, **Read it aloud** still uses that server. Approval questions use the phone’s offline voice. People nearby may hear them. TalkBack has its own speech settings.

“Read my notifications” uses the visible Android notification panel. For this short request TerpPilot keeps the summary out of history, recent conversation, the brain and the voice server. It can show the summary and read it aloud locally. It tries to count private notifications without reading out their contents and to omit codes. Any other request about the open panel can send its text to a brain. TerpPilot leaves out the notifications of private apps where it recognizes them. It can miss some.

## Other apps

Web searches go to Google by default, also without a brain. Your browser or chosen app gets the address or search. Google Maps gets directions requests, the player gets music requests and Clock gets timer and alarm details. Android can pass phone numbers, message and email drafts, contacts and appointments to the app that handles them. An app can save, sync or send text as soon as it gets it. Searches, directions and calendar drafts in your own words go to that app without a question. TerpPilot asks first if it added something you didn’t say.

**Copy**, **Copy address** and **Copy full address** put text on Android’s clipboard. Your keyboard, QR scanner and other services you enable have their own rules. **Look for a new version** opens GitHub through an app on the phone. There is no automatic update check.

**Microphone**, **While TerpPilot works** and **Questions** are separate notification channels. **Questions** starts at normal importance with no sound. **Open** asks TerpPilot to show the question. It can’t approve it. **Status** can show the last answer time. On supported Android 16 or later Home screens, you can let the launcher display a saved answer or routine names for individual widgets. Both choices start off. The app asks to clear answer text after three minutes or when the screen turns off. The launcher may keep a copy. Those switches don’t hide routine names inside TerpPilot. The digital assistant card can show three and the bubble’s typing card can show two.

## Keep an app or site private

Open **Settings → App access** or choose **App access** on a privacy refusal. Choose **Allow TerpPilot** beside a private app or site and confirm to allow access again. Use **Make an app private** to block an app. The existing **Asking first → Private apps** shortcut also works. TerpPilot checks the app and, in a browser it recognizes, the page title and address. A listed domain covers its subdomains. If a recognized browser hides the address, TerpPilot stays out. For a page inside another app, make that app private. It also blocks known password managers, authenticators and secure folders. Add any it misses. If the list is unreadable, screen access is blocked until you repair it.

This blocks reading controls, tapping and taking pictures on screens it recognizes as private. TerpPilot checks destinations it can identify before opening an app or website or handing over a search or draft. **A site can forward you to another one after it opens**, so TerpPilot checks the page again when it appears. Hiding the bubble checks which app is open locally and doesn’t make it private.

A private app’s notifications and widgets can still be on a screen TerpPilot reads. In the open notification panel it leaves out those it recognizes before a brain gets the text. It reads widgets on the Home screen like any other text. Names you say in a request can reach the brain and history. TerpPilot skips recognized password fields and tries to replace sign-in codes in screen text with “(hidden code)”. It can miss a code.

## Nearby model servers

Opening Local models or My own server listens for compatible DNS-SD services on your local network. The app checks the model list on announced addresses, the selected local servers and addresses you explicitly saved. These read-only checks send no request text, screen data or API keys and refuse redirects. They stop when the page is paused or closed. They do not try ranges of IP addresses or ports. Saved addresses stay in private app storage until forgotten or erased. Anyone on a network could announce a service. Confirm the address on your own computer before choosing a model. Plain HTTP is unencrypted.

## Local models on your computer

The optional desktop connection uses your phone’s loopback port forwarded to a computer you trust. Check that the intended server is listening. A local model you choose receives requests and screen text for those requests. Switching to a new model from the list turns off pictures and any previous second brain. Remove the forwarding rule when you finish.

## ChatGPT plan

Only choose this if you want eligible requests to use your ChatGPT plan or credits. Your system browser handles sign-in at OpenAI. A temporary listener on this phone’s loopback address receives the result and closes. TerpPilot checks the identity and permission before saving the session in its encrypted key store. It sends a stable random installation identifier during sign-in. Your ChatGPT conversations are not imported.

The model list and requests go directly to OpenAI. Text requests can include the current screen description and prior turns. The app requests no server-side conversation storage and sends no screenshots to this provider. Your speech settings are separate. Sign out under **Settings → Brain**. TerpPilot removes local tokens and tries to revoke the session. If it cannot confirm revocation, disconnect it in ChatGPT settings. The client ID and account identifier remain encrypted for signing in again.

## Saved keys

Check the destination, especially after scanning a QR code. Keep secrets out of server addresses. Enter keys only in key fields. **Show the models**, **Try again**, the button to use a model and model requests can send the key.

TerpPilot encrypts saved keys using Android Keystore. It chooses the key by server address, including the path, or by the Claude connection. A custom model server can redirect a request with its key to another path on the same scheme, host and port. Use HTTPS. HTTP is unencrypted and restricted to local addresses. A key over HTTP is allowed only on the phone itself.

Choosing **No brain** leaves saved keys in place. To delete one, open the connection, tap **Remove** and confirm. Revoke the key with its provider to stop it working elsewhere. If **Brain** says **Your saved keys can’t be read**, opening the page leaves the file intact. Saving or removing a key can replace the whole file if TerpPilot still can’t decrypt it. You may need to enter other keys again.

## What stays on this phone

TerpPilot keeps settings, private entries, notes, routines, history and encrypted keys in its private no-backup folder. Only the key file gets separate encryption. An empty file marks an unfinished request. App preferences also record permission prompts, widget choices and whether the tile was added. Android’s backup and the transfer to a new phone leave out all of this. On a new phone, add your private apps again before you use TerpPilot.

Android can restore text such as a Home request, widget draft or history search with the page, even with **History** off. Unsent bubble text, routine edits and unfinished addresses under **Private apps** and **My own server** wait in memory. An unsaved API key can survive rotation. Leaving its page discards it.

**History** keeps up to 500 entries for 30 days by default. Entries can contain the time, request, steps, result and model name. Routine steps can have separate entries. Requests you stop, “Read my notifications” and refused sign-in requests aren’t kept. Under **Settings → History and storage**, choose **One day**, **One week**, **30 days** or **Off**. Shortening the time removes older entries after confirmation. **Off** clears saved history. Android can delay daily cleanup. Reading history and adding a request also remove expired entries. The current result can still appear on Home with history off.

Notes and routines have no expiry. You can keep up to 200 notes. Delete them separately under **Settings → What it remembers** and **Routines**. Forgetting a note doesn’t erase the request from history.

**Settings → Help and about → Delete everything TerpPilot saved** removes history, notes, routines, saved connections and keys, the private list and your settings. The usual settings apply again: history is kept for 30 days and answers are read aloud, even if you had turned that off. Add private apps again before using it. Android’s permissions, the digital assistant choice, widgets and Quick Settings tile stay. TerpPilot keeps the flag that says the tile was added. Screenshots, other apps’ copies and data already sent are outside this reset.

## Sharing a report

**Settings → Help and about → Something is wrong** shows the report before you choose **Share report**. Android’s share sheet receives the app and Android versions, phone brand and model, permission states, brain type and up to five recent trouble codes. It excludes requests, screen text, server addresses and keys. Choose who gets it.

For the full list of permissions and what each one does, see the [release manifest](RELEASE.md#release-manifest).

## Second brain

Open **Settings → Brain**. Choose **Primary** for quick everyday tasks, then **Local** for your computer or **Cloud** for your plan or provider. Under **Secondary**, you can choose a different model for harder questions. Pick a local server or a model on your ChatGPT plan. Only choose a server you trust. Check the destination before confirming. The secondary can receive your question, recent messages, saved notes and screen text. It cannot perform actions or receive pictures. **Turn off second brain** removes it. Changing your primary model or server clears the secondary choice.

The local model still plans every action. It can ask the second model for a harder answer. A read-only question about the screen can also pass to the second model if the local server is busy or unreachable before replying. A refusal or a partially executed action does not trigger that retry. The second model receives no pictures and cannot press anything. Choosing ChatGPT can send the request, recent conversation, saved notes, routine names, phone context, previous steps and relevant screen text to OpenAI. This is off by default.

## Flowchart drafts

The phone builds a text diagram from the steps you provide. Your chosen speech service can still receive the spoken request. Tap **Samsung Notes** to share the displayed diagram with that app. A private app stays blocked. The flowchart shortcut does not collect text from the open note. Normal history settings apply.

## Say “Hey Terp”

This switch starts one microphone session. The phone checks the wake phrase with Android’s on-device English recognizer for up to three minutes while unlocked. Wake detection uses no server, screen labels or saved requests. The app discards these transcripts. If offline recognition is unavailable, detection stops.

After a matching phrase, the app opens a new recording for a command. The speech service selected in Settings can receive that audio. Anyone nearby could say the phrase. The wake phrase cannot answer a pending question or approve an action. Tap **Stop** in the microphone notification to end the session.

## Keep listening

**Settings → Voice → Keep listening** is off by default. Turn it on, then tap to speak once. After a spoken request the listening card can open again for a reply. Use **Cancel** or say “Stop listening” to end it. Silence, an approval question, a private result, a lock or a change of settings ends this mode. A conversation lasts at most three minutes. Start with another tap after that. Typed requests do not start it.

With on-device recognition you can interrupt a spoken answer. TerpPilot compares transcripts with the reply to discard likely echoes. It can miss an echo or drop a genuine repetition. Turn it off around other people or loud playback. With a speech service, TerpPilot waits until the answer ends before listening again. Follow-up audio, including nearby voices, may go to that service. Changing the input destination turns this option off.

Keep listening also requires microphone access and the listening notification. Turning either off stops automatic follow-ups.

Speech discovery listens for nearby service announcements while the address page is open. It sends no recording, login or API key. An announcement is not proof of identity. Check the displayed address before choosing a server.
