# A note to your phone

"Send this to my phone: buy milk." "Tell my phone when the render is done." You see the text, say yes, and it goes to your phone as a push message. Off until you set it up and switch the add-on **phone** on in the settings. This goes one way, from the PC to the phone.

It goes through [ntfy](https://ntfy.sh/), a free and open push service: an app on your phone listens to a **topic**, and TerpPilot sends to that topic.

## Who can read it

- **Anyone who knows the topic's name.** On ntfy.sh a topic has no other lock, so its name is a password. Use a long random one and show it to nobody.
- **Whoever runs the server.** The text is not encrypted from end to end. ntfy.sh keeps messages for 12 hours by default, and passes them on through Google's push service. Its log has topic names and internet addresses. [What its maker says](https://docs.ntfy.sh/faq/). If that is too many people, run a server of your own.
- **Whoever sees your phone's lock screen**, if it shows notifications.

So no passwords, no codes, nothing about others that they would mind.

## Set it up

1. Install the ntfy app on your phone and subscribe to a topic you make up: at least 16 random letters and digits.
2. On the PC, press the Windows key, type *environment variables*, open **Edit environment variables for your account** and add `NTFY_TOPIC` with your topic as its value. TerpPilot never writes the topic down.
3. In TerpPilot's folder, write `data/addons-data/phone/phone.json`. It holds the **name** of the variable, not the topic:

```json
{"server": "https://ntfy.sh", "topic": "NTFY_TOPIC"}
```

4. Switch **phone** on in the settings, start TerpPilot again and say "send this to my phone: hello".

A server of your own needs an address with https, unless it runs on this PC. If it wants an access token, put that in a variable too and add `"token": "NTFY_TOKEN"`.

## What it does and does not

- Every text is shown first and waits for your yes.
- **"Tell my phone when the render is done"** asks for that yes right away, because you may be gone later. It counts for that one text, once, for 24 hours. After that, or after TerpPilot was closed, it asks again when it happens, and without an answer nothing is sent. What it can watch for is in [Tell me when](ROUTINES.md#tell-me-when). TerpPilot has to stay open.
- **One way only.** This add-on reads nothing from your phone, and nobody can say yes or give an order through it.
- "Sent" would be too much to say: it tells you that the server has it. Whether your phone rang it cannot see. If the server gives no clear answer it says so, and does not send again by itself.
- Text only, 1000 letters at most.
- The text is not in TerpPilot's logs from this add-on. The words you said are, as with any request.

It was tried with a stand-in for ntfy on the same PC, not yet with ntfy.sh and a real phone.
