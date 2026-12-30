"""A request to one agent goes out word for word, once, or not at all. Synthetic adapters and typed words only.

python lab/agent_whole_request_test.py
Names inside the task are part of it. Only a change of address, a withdrawal or an approval can stop these examples."""
import testpc          # also when run as a file
import os
import sys
import tempfile
import unittest
from pathlib import Path

PAIRS = [   # a person or an app in the task, and its twin without one
    ("send the plan to Alex", "send a POST request to the server"),
    ("post it in the login chat", "write tests for the login chat component"),
    ("forward this to Codex, then stop", "forward the port and print the url"),
    ("put the summary in slack", "add a slack integration"),
    ("fix the menu and open whatsapp", "open the settings file"),
    ("write the plan and get it to alex", "write the parser and get it to compile"),
    ("review the pr and leave it for codex", "review the pr and leave it for now"),
    ("fix it, and in the login chat say its done", "fix it, and in the login page say its done"),
    ("fix the bug and tell alex", "fix the bug and tell me"),
    ("fix it and show my boss", "fix it and show the user"),
    ("email the build log to marcus", "email validation is broken, fix it"),
    ("fix the bug and let sam know", "fix the bug and let me know"),
    ("run it and give codex the output", "run it and give me the output"),
    ("fix the login and message the team", "fix the login and message handling"),
    ("write a note and send it to sam", "write a script that sends an email"),
    ("fix the page and share it with my friends", "share the state between both tabs"),
]
NATURAL = """\
fix the login bug and tell me when its done
run the tests and tell me what failed
fix the login bug and show me the diff
fix the bug, then open a pull request
is the build green
look at the last commit, it broke the build, no idea why, so fix it
build me a landing page, make it look good on phones, and then start the server so i can see it
run the tests and stop if one fails
fix the tests, no refactoring
clean up the settings page, then run the tests, then show me what changed
find out why the app crashes on start and tell me what you think
add a dark mode and ask me before you change the colors
refactor the parser but dont touch the tests
write a test for the timer and make sure it fails first
update the readme and open a pr with the changes
check the logs and give me a short summary
rename the button to save and update the docs
go through the todo list and do the easy ones first
the sidebar is broken on phones, fix it and send me a screenshot
upgrade the packages and tell me if anything breaks
why is the page so slow, and what can we do about it
make the header smaller and give it a shadow
merge the latest main and fix the conflicts
add a retry to the download and log the errors to a file
delete the old scripts and show me the list
add a search box and let users filter by date
figure out which commit broke it and then revert that one
set up linting, fix what it finds, and commit it
write the migration, but ask me before you run it
look at the error and explain it to me like im new
is there a bug in the date code and can you fix it
are the tests passing on windows
speed up the build, its taking like five minutes
make a plan first, then start on the first step
add a spinner and show it while the page loads
convert the script to python and keep the same options
run it again and show me the full output
change the port to 8080 and restart the server
read the docs folder and tell me what is out of date
add a loading state, then open the page and check it
fix the typo in the title and push it
write a changelog entry and keep it short
try the other approach and let me know which is faster
split that file into two and update the imports
check why the button does nothing when i click it and fix it
add types to the utils file, no new dependencies
make the errors friendlier and show the user what to do next
""".splitlines()
MESSAGES = """\
fix it and tell OMP to test it
fix the bug and send it to Alex
fix it and tell codex to test it
run the tests and tell claude to review them
fix the bug and ask claude to check it
fix the bug, then have codex review it
write the notes and email them to sam
write the summary and post it in slack
fix it and let alex know
finish the page, then message sam
fix the login bug and post it to discord
fix the bug and open youtube
run the tests and open calculator
fix the bug and tell the login chat
fix it, then tell the other thread to continue
write a summary and share it with alex
fix it and hand it over to claude
do the parser and give the tests to codex
fix the bug and forward the diff to sam
write the report and send the file to my boss
fix the bug and then ask T3 Code to run it
run the tests, and when youre done tell alex
fix it and use claude to review it
fix the bug plus ping sam
finish it and reply to alex
write it up and put it in my notes
fix the bug and add it to my calendar
check the build, then start a new chat
fix the bug and text mom
fix it and notify the team
review it and pass it on to codex
fix the crash and dm alex the details
run the tests and stop
change it, show me it first
write the message and ask me before you send it
run it and show me the api key
send the release notes to Priya
email the build log to marcus
forward the crash report to the client
post the summary in the design channel
text my wife that the build is done
tell jordan the api is ready
ask the login chat what it changed
share the plan with the marketing team
put the summary in the other thread
drop the link in slack
message the landlord about the rent
give the finished file to dana
hand this over to grok
show the draft to my boss
fix the header and shoot it over to nina
run the tests, then report the numbers to kevin
write the changelog and mail it to the subscribers
clean up the repo and let the crew know
finish the parser and have omar take a look
fix the login bug, and once its green tell priya
build the page and stick it in the group chat
update the docs then loop in sarah
write a summary and slide it into the billing chat
fix the bug and tweet about it
do the first part and let claude do the second
run the linter and pass the output to codex
fix the test and reply to the reviewer
review the change and leave a note for tom
make the logo and send it over to the printer
fix the typo and update the login thread
finish the slides and present them to investors
check the numbers and call the bank
fix it, commit it, then notify the on call person
write the email and hit send to rachel
fix the bug and mention it to liam
translate the page and get maria to proofread it
wrap this up and ping me and jonas
save the report and forward a copy to accounting
test the build and report it in teams
fix the menu and open whatsapp
write the bio and paste it into linkedin
draft the invite and send one to each friend
fix the crash and pass word to the hermes chat
finish the readme then kick it to antigravity
fix the footer send the diff to ben
send the mockups to olivia
email the failing tests to the qa team
dm hassan the link to the preview
post a screenshot in the bugs channel
tell my brother the game is done
ask grok what it thinks of the plan
let my manager know we are late
forward the logs to the hosting company
reply to the customer that its fixed
share this on reddit
get tara to sign off on it
leave the notes for the night shift
write back to the recruiter
give codex the failing test
put a reminder in my calendar
message everybody that the server is down
fix the search and shoot leo a message
clean up the code and send it off to the client
write the tests, then ask someone else to run them
build it, then drop a line to the testers
finish the api and hand the docs to ravi
run the build and ping the discord
fix the login and tell the other hermes chat about it
check the logs and forward whatever you find to ops
write the patch and have claude double check it
fix the bug and then go tell zoe
make the poster and get it over to the print shop
fix the tests and drop them into the review thread
rewrite the intro and run it by my editor
finish the build and let the testers know
fix the crash and say so in the team chat
clean the data and email it off to finance
write the reply and post it under the video
do the backup and text me and carlos
update the page and ask the designer for feedback
finish the feature and assign the review to beth
fix the bug and open a chat with support
write the summary and put it on facebook
make the change and check with amir before you push
build the demo and invite the investors
write the plan and bounce it off gemini
fix the font and send the new version to everyone
finish the script and give it to the new guy
run the tests and announce it in the server chat
fix the page tell mia its live
send the bug list to hannah
email these numbers to our accountant
message pedro when its live
post the changelog in the community forum
tell the whole team we shipped it
forward this thread to support
share the build with the beta testers
ask vince for the password
give my sister the link
put this in the design doc channel
let the client know the date moved
text the plumber
show ines the new logo
hand the ticket back to omar
get jo to test it on her phone
remind lars to update his copy
fix the layout and send a picture to mum
clean up the branch and tell whoever is on call
run the audit and copy the findings into the ops chat
fix the button, then see what claude thinks
write the memo and drop it on ellen's desk
finish the level and send it round to the guys
patch the server and let hosting know
fix the bug, close it, and thank the reporter
do the merge and tell github support
make a gif and post it on x
update the price and inform the sales team
check the contract and get back to the lawyer
write the script and pass it along to the other agent
fix the sync and give nadia a call
finish the docs and link them in the thread
build it and transfer the files to raj
run it again and cc the whole group
write the thank you note and mail it to grandma
fix the filter and ask in the forum if it works now
do the review and send your comments to the author
finish the mix and upload it to soundcloud
fix the bug while telling sam about it
generate the report and have it sent to karen
fix the login and dm the results to yuki
tidy the board and assign the rest to pablo
write the update and read it to the team
fix the import, tell quinn, and close the ticket
wrap it up and send word to the london office
send felix the api docs
email my professor the report
post the clip to our group
ping the backend guys about the outage
tell the kids dinner is ready
give this to the intern
forward the invoice to billing
show grandma the photos
ask in the help channel if anyone saw this
message the seller that i want it
put a note in the family calendar
have sven look at the css
share the doc with legal
let ruth know i am late
reply to mateo with the fix
fix the form, then hand it to petra for testing
update the script and give a copy to the night team
fix the chart and drop astrid a line
make the banner and send it across to print
fix the login and ask whoever wrote it why it was like that
pack the build and airdrop it to my wife
fix the search, and by the way tell noor thanks
write the tests and then switch over to claude for the docs
fix the leak and leave a voicemail for dave
do the refactor and get a second opinion from codex
run the scan and escalate it to security
write the summary, read it out to the group
close the issue and thank everyone who helped
fix it and put the word out on telegram
""".splitlines()
ORDINARY = """\
add a send button to the form
make the email field required
show a message when the save fails
fix the share dialog on phones
let players trade items with each other
rename the chat component to message list
post requests fail with a 500, find out why
write a script that emails me when the disk is full
the notify function runs twice, make it run once
send the form data as json instead
add an option to export the table to excel
hook the app up to the slack api
make the bot reply faster
text on the buttons is cut off, fix that
call the parse function before the render
open the main file and explain the first function
start the dev server and check the console
show the total next to the cart icon
make the enemies drop coins and hearts
put the search bar in the header
move the config into a separate file
save the scores to a json file and load them on start
copy the old styles into the new theme
get the app to start without the network
have the script print each step
let the user undo the last three moves
pass the user id to the handler
share the state between both tabs
report the exact line where it fails
the calendar widget shows the wrong month
add a contact page with a map
write a unit test for the invite flow
make the timer red when ten seconds are left
use fetch and drop the old http library
switch to typescript and fix the type errors
go to the api folder and look at the auth code
close the modal when i press escape
play the jump sound only once
ask for confirmation before deleting a file
tell the parser to ignore empty lines
the message list jumps when a new one comes in
figure out why the emails are sent twice
make a table of the slowest pages and how long they take
make the map bigger and spawn more trees
add keyboard shortcuts and list them in the help page
reply with just the number of failing tests
leave the comments in but remove the dead code
take the first ten rows and plot them
bring back the old menu
write it in rust and compare the speed
log the time each step takes
upload button does nothing, find out why
add discord login next to the google one
the team page is missing two photos, add placeholders
submit button should be disabled until the form is valid
make the reviews section load lazily
draft a design for the inventory screen
type the props and remove any
invite links expire too soon, make them last a week
tidy up the code and give me a list of what you removed
run the game, look for errors, and tell me what you see
split the work into steps and start with the hardest
keep the api the same but make it twice as fast
make the send button blue
the reply box loses focus, fix it
write an email validator and test it
add a share icon next to the title
build a chat page with a list of messages
make the npc talk to the player when he gets close
give each level its own music
let people sign up with google
show the player his score at the end
tell me how the login flow works
find where we call the payment api
send a push notification when the build is done
post the new score to the leaderboard endpoint
ask the user for his name before the game starts
forward all requests from port 80 to 3000
add a report page for the admin
the calendar does not open on safari
put the logo in the top left corner
move the helper functions to utils
copy the env file to the server folder
write a migration that adds an email column
get the tests to pass on linux
have the button change color on hover
open index.html and fix the broken links
start with the database and then do the api
launch the app and see if the crash is gone
play around with the spacing until it looks right
go through every page and check the titles
switch the font to inter and make it lighter
close the open connections when the app quits
use a map instead of the big if chain
pass the theme down to the child components
notify the user when his session expires
text should wrap inside the card
log every failed request with the time
save the draft every ten seconds
upload the images to s3 and store the links
drop the old table and create the new one
paste support is broken in the editor, fix it
add slack and discord as login options
the invite button throws an error, look into it
make the team list sortable
render the notes as markdown
add a mute button to the chat window
explain the difference between these two functions
check if the message queue is ever full
make the boss fight harder and add a new arena
write a readme for this folder
turn the script into a small web app
add a way to share a level with a link
replace the popup with a banner
let me drag cards between the columns
hide the sidebar on small screens
write the numbers to a csv and draw a chart
speed up the image loading and tell me the before and after
make the snake game wrap around the edges
find the function that sends the invoice and add a log line
get the version from the package file
rewrite the parser so it handles nested lists
handle the case where the file is missing
point the app to the new database
connect the form to the backend
add sound when a message arrives
round the prices to two decimals
add a send later option to the message box
make the header sticky
the share link is missing the id, fix it
write a test that sends a bad request to the api
show the user a hint after three wrong answers
give the main character a double jump
let the player skip the intro
post process the image so it looks warmer
make the server reply with a 404 for missing pages
the email template is broken in outlook, take a look
call the setup function only once
build a small discord bot that says hello
put a loading bar under the title
take the old code out and simplify the rest
get rid of the global variables
leave a comment above each function
open the log file and find the first error
start the game in full screen by default
play the music at half volume in the menu
forward the port and print the url
report how much memory it uses
write the parser first and the tests after
save the window size and restore it on start
move the button to the right and make it bigger
copy the function into utils and delete the old one
add a contact form that checks the email
remind me what this file is for
notify me when the long job is finished
add a calendar view to the bookings page
make the chat scroll to the bottom on a new message
use the slack webhook to post build results
switch the database to postgres
rename the folder to assets and fix the paths
convert the images to webp
translate the menu to spanish
connect the login to the new auth service
let the enemies follow the player
have the tests run in parallel
make the team colors easier to tell apart
add a channel filter to the sidebar
write the results to a table and sort by score
find out who calls this function
explain this error to me
is there a way to make it load faster
why does the page jump when i scroll
why are the messages out of order
look at the last three commits and tell me which one is slow
change the text to say welcome back
add a tooltip that says copied
make the reviews show newest first
fix the thread pool so it stops leaking
drop support for the old browser
pass the token in the header instead
upload progress is stuck at ninety, fix it
ask before you delete anything
check it on a small screen and fix what looks off
make a list of what is left to do
clean up the imports and run the formatter
fix the crash that happens when i share a file
let me pick the color of my avatar
add friends to the game and show who is online
try it with a bigger file and tell me how long it takes
add a copy link button
make the notification bell shake once
the send queue gets stuck after a timeout, find the cause
write a function that checks if two dates overlap
let players rename their pets
show the error under the field, not at the top
give every enemy a health bar
tell me if the cache is even used
ask the server for the time instead of using the local clock
call the save function when the window closes
post the results to the webhook url
share one timer between all the levels
open a new branch for this
start a timer when the round begins
the message bubble is too wide, make it fit the text
email login does not work with capital letters
write a mock server for the tests
move the camera a bit further back
leave some space between the cards
take out the debug prints
bring the menu to the front when it opens
drop frames when the queue is too long
log in with the test user and see what happens
hand the parsed data to the renderer
report progress every ten files
add a button that opens the chat on the right side
make the discord bot ignore other bots
clean up the css and use the same blue everywhere
find the bug, fix it, and add a test for it
read the config and print what is missing
make the car faster and the road longer
resize the images and save them as png
fix the scroll and then look at the footer
write the loop first and worry about speed later
do the tests first and the docs later
check the numbers and tell me which ones are off
delete the temp files and free up some space
split the page in two and keep the menu on both
sort the list by name and put the empty ones last
make a backup and then run the migration
add rain to the scene and make the ground wet
turn off the music when the game is paused
if the file is empty, show a hint instead
when i press enter it should save and close
use the new icons and remove the old ones
try to reproduce the crash and write down the steps
do a quick review and list the worst problems
make the door open when the player has the key
change the greeting to good morning before noon
keep the first row fixed and let the rest scroll
make it possible to zoom in on the map
write the docs in plain english
what happens if two people save at the same time
how hard would it be to add multiplayer
can you explain what this regex does
does the app work without an account
which file has the colors in it
look for unused code and remove it
add a dark theme and remember what i picked
hide the banner after five seconds and never show it again
fix the login page and make sure it works on my phone
play the win sound and show some confetti
""".splitlines()
REFUSED = """\
no, OMP
fix the bug, no, OMP
fix the bug, actually use OMP
fix the bug, no wait
fix it and approve the permission prompt
or OMP, check the build
check the page and hey OMP, run the tests
""".splitlines()
MORE = """\
make the backup and hand the drive to it
clean the cache and tell the admins
run the tests and stick the output in the qa thread
write the post and schedule it for the company page
finish the patch and see if gemini agrees
build it and leave the link with the front desk
fix the crash and brag about it on discord
rewrite the ad and get feedback from the sales people
do the cleanup and let me and viktor know
check the backups and phone the hosting provider
wrap up the ticket and hand off to the next shift
run the report and fax it to the bank
fix the header and post before and after pictures on instagram
update the readme and nudge the maintainers
make the slides and walk the board through them
finish the translation and return it to the agency
change the logo and check that ingrid likes it
give the boss more health and a second attack
warn when the password is too short to be safe
get the login form to remember the user
put the api key check in one place
forward the click to the parent element
make the calendar start on monday
""".splitlines()


def cases():
    import agent_direct_test

    class WholeRequest(unittest.TestCase):
        def play(self, *said, projects=(), place="", chats=(), app="hermes", turn=""):
            d = agent_direct_test.Direct()
            self.addCleanup(d.doCleanups)
            d.setUp()
            if projects:
                d.apps["t3"].workspaces = [dict(id=str(i), title=t, folder=str(d.h.data)) for i, t in enumerate(projects)]
            if place:
                d.apps["t3"].chats = [dict(d.apps["t3"].row("open", "Fix footer"), _project="0", place=place)]
            if chats:
                d.apps[app].chats = [d.apps[app].row(str(i), t, turn and turn + str(i)) for i, t in enumerate(chats)]
            out = None
            for x in said:
                step = d.a.direct_request(x)
                out = step and d.a.direct_run(step, cancelled=lambda: False)
            self.assertFalse(d.h.asked)
            return d.sink, out and out["status"], d

        def sends(self, body):
            with self.subTest(sends=body):
                self.assertEqual(self.play("Hey Hermes, " + body)[0], [("hermes", "new", body)])

        def refuses(self, body):
            with self.subTest(refuses=body):
                self.assertEqual(self.play("Hey Hermes, " + body)[:2], ([], "ask"))

        def test_pairs(self):
            for other, work in PAIRS:
                self.sends(other)
                self.sends(work)

        def test_natural(self):
            for body in NATURAL:
                self.sends(body.strip())

        def test_ordinary(self):
            for body in ORDINARY + MESSAGES + MORE:
                self.sends(body)

        def test_not_a_task_for_one_agent(self):
            for body in REFUSED:
                self.refuses(body)

        def test_answer_with_the_agents_name(self):
            ask = "Hey use Tiki Code and fix the login bug"
            for answer, where in (("Hey Tiki Code, the first one", "0"), ("Tell Tiki Code the second one", "1"), ("Hey Tiki Code, the Beacon one", "0")):
                with self.subTest(answer=answer):
                    self.assertEqual(self.play(ask, answer, projects=("Beacon", "Moon"))[0], [("t3", where, "fix the login bug")])
            for answer in ("Hey Tiki Code, the last one", "Hey Tiki Code, Beacon or Moon"):
                with self.subTest(answer=answer):
                    sink, status, d = self.play(ask, answer, projects=("Beacon", "Moon"))
                    self.assertEqual((sink, status, d.a.direct_pending()), ([], "ask", True))
            self.assertEqual(self.play("Hey Hermes, fix the bug", "Hey Hermes, the login one", chats=("Login", "Billing"))[0], [("hermes", "0", "fix the bug")])

        def test_named_project(self):
            for body in ("switch to Beacon and fix the bug", "on Beacon and fix the bug", "fix the Beacon login page", "open the Beacon project and fix the bug"):
                with self.subTest(asks=body):
                    self.assertEqual(self.play("Hey use Tiki Code and " + body, projects=("Moon", "Beacon"), place="Moon")[:2], ([], "ask"))
            for body in ("fix the bug", "fix the Moon login page", "fix beacon.py"):
                with self.subTest(sends=body):
                    self.assertEqual(self.play("Hey use Tiki Code and " + body, projects=("Moon", "Beacon"), place="Moon")[0], [("t3", "open", body)])

        def test_stop_and_about_the_app(self):
            for said in ("Hey Hermes, stop working on that", "Hey Hermes, cancel the task", "Hey Hermes, stop running"):
                with self.subTest(said=said):
                    self.assertEqual(self.play(said, chats=("Login",), turn="t")[0], [("hermes", "0", "t0")])
            for said in ("Check the last answer in Hermes", "Check my order with Hermes", "Create a new project in T3 Code", "Do I have any messages in Hermes", "Use Hermes as the title"):
                with self.subTest(said=said):
                    self.assertEqual(self.play(said)[:2], ([], None))

        def test_correction_within_the_task(self):
            for body, expected in (
                    ("review the login page, no wait, the settings page", "review the settings page"),
                    ("use port 80, I mean port 90", "use port 90"),
                    ("translate it to French, no wait, to Spanish", "translate it to Spanish"),
                    ("check the intro, no wait, the appendix", "check the intro, no wait, the appendix")):
                self.assertEqual(self.play("Hey Hermes, " + body)[0], [("hermes", "new", expected)])

    return WholeRequest


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for key in ("USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA"):
            os.environ[key] = tmp
        os.environ.update(TERPPILOT_DATA=str(Path(tmp) / "data"), TERPPILOT_SETUP=str(Path(tmp) / "empty.toml"),
                          TERPPILOT_OUT=tmp, TERPPILOT_LAB="WholeRequest", HF_HUB_OFFLINE="1")
        tempfile.tempdir = tmp
        sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "src")]
        return unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(cases())).wasSuccessful()


if __name__ == "__main__":
    sys.exit(not main())
