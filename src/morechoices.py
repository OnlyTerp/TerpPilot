"""Closed choices whose owners check the live document, list, device or session.

The index is just a shortlist. Each candidate must still account for the whole
sentence and compete with the other meanings in daywords. A word in the index
alone never decides a request. Names and arbitrary text stay with their owners.
"""
import re
from typing import NamedTuple

from quickchoices import ASK, Choice
from workwords import BEGIN, FRONT, GO, HERE, LIST, OPEN, WHAT


SHOW = ASK + r'|report|let me know|go through|run through|bring up|pull up|look at|give me|read out|read off|recite|say|speak|review'
ALL = HERE + ' all each every any your do you there are is out off available list names of aloud loud got can currently as'
READ = HERE + ' out aloud loud back please spoken directly right now screen'
PAGE = HERE + ' web page browser tab website visible shown displayed screen list results search here'
CHEAP = r'cheapest|least expensive|lowest priced|lowest price|lowest cost|most affordable|least costly'
SECOND = r'second|2nd|number (?:two|2)|no 2|two|2'
STEP = HERE + ' tutorial walkthrough guide instructions guided instruction video lesson guidance currently step'
SUMMARY = r'summari[sz]e|recap|summary|summari[sz]ation|sum up|brief|rundown|overview|digest|gist|main points|highlights|catch me up'
ON = r'turn on|switch on|enable|activate|start|(?:turn|switch|put)(?= .+ on$)|enabled|activated'

# Use a few distinctive words to avoid running every regular expression on
# every partial transcript. Nothing below is tried outside its own scope.
GENERAL = (
    ('numbers numbered number numbering numerals numeric',
     Choice('digits', dict(do='numbers', act='show'), 'show numbers', 'number the clickable controls',
            ask=OPEN + r'|overlay|place|put|label|mark|assign|add|draw|number|tag|apply|turn on|cover|give|enable|number each|number every|see|display',
            labels=r'numbers|numbered|numbering|numerals|number labels|number tags|numeric labels|number markers|number overlays|numeric tags',
            ignore=HERE + ' interactive clickable controls buttons elements items screen display labels markers tags over '
                          'every each everything all onto things numbers visible objects numeric control window respond '
                          'clicks their overlays onscreen button index individually those labelled top can click option '
                          'throughout icons accessible which belong identifiers parts displayed',
            reject=r'^(?!.*\b(?:clickable|controls|buttons|interactive|screen|elements|number labels|numbered|overlay|markers)\b)(?!show numbers$)')),
    ('mouse pointer cursor',
     Choice('pointer', dict(do='pointer', act='move', path=[((-1, 0), '')], more=True), 'move the mouse left',
            move=r'move|moving|motion|movement|slide|sliding|travel|send|go|head|steer|guide|shift|drift|going|shifting|pushing|navigating|travelling|heading|steering|guide',
            mouse=r'mouse|pointer|cursor', left=r'left|leftward|leftwards',
            ignore=HERE + ' start begin get by voice control towards toward direction going horizontally shifting make set '
                          'travelling heading over across screen command starts keep pointing',
            reject=r'^(?!.*\b(?:mouse|pointer|cursor movement|moving the cursor|cursor moving|cursor in motion|cursor move|shifting the cursor)\b)')),
    ('quiz test testing quizzing questions question',
     Choice('quiz', dict(do='quiz', more=True), 'quiz me', 'start a quiz about this screen',
            quiz=r'quiz|test|quizzing|testing|questions|question round', ask=BEGIN + r'|ask|give|create|set|put together|prepare|generate|run|build|conduct|take|launch|make|begin',
            omit=FRONT + r'|what(?: is|\'s)? (?:visible|on)|what i can see|based on',
            ignore=HERE + " screen window displayed visible contents content about covering questions material text based "
                          "using everything page begin viewing short understanding through information monitor showing answer "
                          "shown open onscreen knowledge what see there understand front given page's can over",
            reject=r'^(?!quiz me$)(?!.*\b(?:screen|window|display|visible|reading|page|monitor|what i can see|onscreen|material shown)\b)')),
    ('fix repair',
     Choice('playtest', dict(do='loop', act='status'), 'is the fix done', 'check on the game fix', 'status of the game fix',
            ask=SHOW + r'|is|has|are|any|status|update|progress|report|how is|how\'s',
            fix=r'fix|repair|patch|fixing', omit=r'how far along|how (?:is|are)|how\'s|working on',
            ignore=HERE + " game gaming coding code agent agent's ai developer bug done yet complete completed finished ready "
                          "still running going coming along doing update progress status task working handling job work much "
                          "far being made stand making quick underway progressing its news stands has see updated how report "
                          "almost been their completion does so")),
    ('backup backups',
     Choice('backup', dict(do='backup', act='list', jobs=True), 'list my scheduled backups', 'show backup jobs',
            ask=SHOW + r'|are|do|view', backup=r'backup|backups|back ups?', job=r'jobs?|scheduled|schedules?|plans?|tasks?|routines?|configured|configured jobs|configurations?|set up to run',
            ignore=ALL + ' defined configured saved set created computer pc system windows machine them exist been '
                         'configuration device settings configurations run')),
    ('meeting call',
     Choice('callnotes', dict(do='callnotes', act='recap'), 'summarize the call', 'give me a recap of the meeting notes',
            brief=SUMMARY, call=r'call|meeting', omit=SHOW + r'|based on|using|what was discussed|that were taken|according to|we (?:have|took)|you (?:have|took)|i took|from|provide|write|put together|briefly',
            ignore=HERE + ' notes short quick written taken recorded down during earlier file per existing using those '
                          'discussion conversation about only captured saved them together into briefly concise happened '
                          'words did cover')),
    ('mouse cursor pointer',
     Choice('pointat', dict(do='pointed', act='read'), 'read the word under the mouse', 'say the word my mouse is pointing at',
            read=SHOW + r'|voice|pronounce|speak|vocalize', under=r'under|underneath|beneath|below|hovering over|pointing at|pointed at|hovered over|resting on|is on|over',
            mouse=r'mouse|cursor|pointer',
            ignore=READ + " is that's says located hovering whatever speech need reading sitting does arrow touching resting "
                          "highlighted pointer text what shown hover say pronunciation which appears about")),
    ('lesson',
     Choice('lesson', dict(do='lesson', act='copy'), 'copy the lesson', 'put the lesson on the clipboard',
            copy=r'copy|put|place|send to clipboard|transfer|grab|save|copied', omit=r'that\'s open|and copy it',
            ignore=HERE + ' clipboard onto into open file entire whole contents viewing reading page course working text need '
                          'copied',
            reject=r'^(?!.*\b(?:copy|clipboard)\b)')),
    ('remaining rest leftover others list items entries rows',
     Choice('rest', dict(do='rest', act='go', aloud=True), 'do the rest', 'repeat that for each remaining row',
            do=r'do|repeat|apply|perform|continue|carry out|run|use|handle|finish|execute|replicate|redo|repeating|applying|keep going',
            rest=r'rest|remaining|leftover|others|still left|that\'s left|still on|other list|still in|others left|everything else|until the list runs out', omit=r'go through(?: the)?(?= rest)|and(?= repeat)|take(?= the (?:last|previous) action)|and(?= apply)', reject=r'^(?!.*\b(?:rest|others|leftover|remaining|list|rows?|entries|entry|items?)\b)',
            ignore=HERE + ' all every each other last previous same action step operation task again list items item rows row '
                          'entries entry line lines remainder things ones thing rest across throughout still left command '
                          'through these most recent prior doing your earlier which everything keep')),
    ('watch watching observe observing learn learning recording demonstration',
     Choice('teach', dict(do='teach', act='watch', name=''), 'watch me do this', 'learn a routine by watching me', 'start learning a routine from my actions',
            watch=r'watch(?:ing)?|observ(?:e|ing)|demonstration|seeing|captur(?:e|ing)', learn=r'learn(?:ing)?|study(?:ing)?|teach|memorize|record(?:ing)?|remember|learn|pick(?:ing)? up',
            ignore=HERE + ' start begin new routine workflow steps actions process sequence so you can by do doing as how '
                          'perform what work while demonstrate task through session demonstration way handle seeing training '
                          'and showing show yourself performing myself teaching',
            reject=r'^(?!.*\b(?:learn|learning|routine|workflow|sequence|demonstrate|teach)\b)(?!watch me do this$)')),
    ('notes note stickies',
     Choice('pins', dict(do='pin', act='hide'), 'hide my sticky notes', 'put all my sticky notes out of sight',
            hide=r'hide|conceal|put away|tuck away|hide away|minimi[sz]e|temporarily hide|tuck(?= .+ out of sight)|(?:make|get)(?= .+ (?:disappear|hidden|out of sight|out of the way))|put(?= .+ (?:out of sight|away)$)',
            omit=r"so (?:that )?they're not showing|i don't need them showing|by hiding them|from view", sticky=r'sticky notes|stickies|post it notes|pinned notes|desktop notes|notes (?:on|stuck to) (?:my |the )?desktop|notes i\'ve pinned|(?<=every )sticky note',
            ignore=HERE + " all every each desktop screen view sight out away while temporarily those these pinned showing "
                          "stuck off windows visible appearing want them hidden need they're so be way disappear open",
            reject=r'\b(?:only|just this|except)\b')),
    ('handover handoff done finished completed complete wrapped set contribution',
     Choice('handover', {'do': 'his turn'}, 'i am done', 'my handover is complete you can continue', 'i finished my part you may proceed',
            done=r'complete|completed|done|finished|through|wrapped up|all set|sign off', hand=r'handover|handoff|part|my step|portion|my half|my share|my bit|my end|my side|my assignment|my work|my section|my last step|my contribution',
            ignore=HERE + " is step part so you can may continue resume proceed go ahead carry start again and work take over "
                          "side keep going next yours end hand back pick where left your turn move forward everything that's "
                          "portion share off what's job fully it's ready last task myself consider contribution floor",
            reject=r'^(?!i am done$)(?!.*\b(?:handover|handoff|my part|my step|my portion|my side|my share|my bit|my half|my assignment|my end|my work|my section|my last step|my contribution)\b)|\b(?:if|once|after|until|when|whether|tell|ask|confirm|approve)\b')),
    ('todo do task tasks',
     Choice('lists', dict(do='list', act='read', list='to-do', count=False, aloud=True), 'read my to do list', 'what tasks are on my todo list',
            ask=SHOW + r'|go over|run down|say|speak|go through', todo=r'to do|todo', omit=r'so i can hear it',
            ignore=ALL + ' tasks items entries things one by today hear them unfinished daily done spoken reading back still '
                         'need finish left top again',
            reject=r'^(?!.*\b(?:to do|todo) (?:list|items|tasks)\b)')),
    ('hand',
     Choice('meetings', dict(do='call', act='raise hand'), 'raise my hand', 'put my hand up in this meeting',
            raise_hand=r'raise|raising|raised|lift|make(?= .+ up)|put(?= .+ up)|use(?= .+ raise)|click(?= .+ raise)',
            omit=r'let (?:the )?(?:everyone|presenter|host) know|i (?:want|need) to (?:speak|talk)|so i can ask a question|i want|activate',
            ignore=HERE + " meeting call video conference virtual online button feature function raising raised during group "
                          "session signal vertically go want need by everyone know question something add do so speak talk "
                          "presenter i'd like",
            reject=r'\b(?:other|their|your|his|her)\b')),
    ('snippets texts',
     Choice('styles', dict(do='saved', act='list'), 'list my snippets', ask=SHOW + r'|retrieve|view',
            snippets=r'snippets|saved texts',
            ignore=ALL + ' saved text dictation stored voice typing personal custom created use used phrases mode need view '
                         'speech ready tool while dictating typed under settings')),
    ('bluetooth',
     Choice('chores', dict(do='chore', act='bluetooth'), 'is bluetooth on', 'show bluetooth status',
            ask=SHOW + r'|is|do|does|verify|confirm|see|determine|find out|look', status=r'on|off|enabled|disabled|active|status|state|activated|switched on|turned on|running',
            ignore=HERE + ' windows computer pc laptop machine device system setting settings switched turned still or does '
                          'working moment quick adapter any question tell appear power condition connection can',
            reject=r'\b(?:or|turn|enable|disable|switch|activate|deactivate)\b')),
    ('tutorial video step',
     Choice('follow', dict(do='follow', act='back'), 'previous step', 'go back one step in this tutorial',
            back=r'back|previous|prior|backward|backwards|preceding|earlier|rewind|before', omit=GO + r'|let me see|scroll|step|one|before(?= (?:the |this )?current)',
            ignore=STEP + ' being followed following one by single last before again once watched viewing', reject=r'^(?!previous step$)(?!.*\b(?:tutorial|video|step)\b)')),
    ('step walkthrough repeat instruction instructions',
     Choice('guide', dict(do='guide', act='again'), 'repeat that', 'repeat the current step of your walkthrough',
            omit=r'i missed it|i (?:did not|didn\'t) catch it', again=r'repeat|restate|replay|reiterate|rerun|again|once more|one more time|go over|run through|remind|revisit|go back over',
            ignore=READ + " step instructions direction walkthrough guide guidance instruction your say tell give read "
                          "explain show through one last working stage progress where we're tutorial what did same you're "
                          "missed",
            reject=r'^(?!repeat that$)(?!.*\b(?:step|walkthrough|instruction)\b)')),
    ('recording clip',
     Choice('media', dict(do='media', act='info', file='recording'), 'how long is the recording', 'tell me the duration of my last recording',
            recording=r"recording(?:'s)?|clip(?:'s)?|thing i recorded", duration=r'total time|running time|how long|duration|length|run ?time|how much time|how many (?:minutes|seconds)', omit=LIST + r'|what(?: is|\'s)?|in total|look up',
            ignore=HERE + ' is did does last latest previous most recent recorded video audio total run take time full clip '
                          'made lasts running voice thing screen measured look has taken')),
    ('photo picture image',
     Choice('pickers', dict(do='pick', act='file', kind='photo'), 'choose the newest photo',
            pick=r'pick|select|choose|highlight|use|mark|grab|click|find|make(?= .+ selected$)', latest=r'latest|newest|most recent|last|freshest|taken most recently|most recently (?:saved|added|taken|created)',
            omit=r'go to the file picker and|find and|and select it|that was', photo=r'photo|picture|image',
            ignore=HERE + ' file picker dialog box selection open window list folder showing ahead make selected whichever '
                          'listed chooser image top recently most taken is find',
            reject=r'\b(?:upload|send|attach|share|insert)\b')),
    ('count counting',
     Choice('count', dict(do='count'), 'count out loud into a table', 'start counting items aloud into a table',
            count=r'count|counting', omit=r'and (?:put|enter|log|record|place|store)|and (?:create|make|fill) a', loud=r'(?:out )?loud|aloud|by voice|voice|spoken|verbal',
            ignore=HERE + ' start begin let help items objects things into using as them item each results while via creating '
                          'use log new filling one')),
    ('weather forecast raining rain sunny hot cold windy humid snow temperature snowing',
     Choice('weather', dict(do='weather', day='today', aloud=True), 'what is the weather today', 'local forecast for today',
            weather=r'weather|forecast|raining|rain|sunny|hot|cold|windy|humid|snow|rains|temperature|snowing|weather report|storm|nice day|freezing|snowing|stormy', omit=SHOW + r'|where i (?:live|am)|how does|how\'s|outside|how is|what is|where i live',
            ignore=HERE + " today's today local like look looking area conditions outside around location nearby going be "
                          "expected update report city town region will locally near expect wise doing is where day it's "
                          "coming standing evening nice",
            reject=r'^(?!.*\b(?:today|local|here|outside|now|location|area|near me|current|locally)\b)')),
    ('private',
     Choice('privacy', dict(do='privacy', act='list'), 'which apps are private', 'show my private list',
            ask=SHOW + r'|name',
            ignore=ALL + ' apps applications programs set marked listed flagged designated considered made mode hidden '
                         'installed computer app software device laptop')),
    ('remember know learned memory stored saved remembered noted recorded kept retained memories recall information',
     Choice('memory', dict(do='recall'), 'what do you remember about me', 'list everything in your memory about me', 'what personal information do you have on me',
            ask=SHOW + r'|recite|lay out', know=r'remember|know|learned|stored|saved|memory|remembered|noted|recorded|kept|retained|memories|recall|remembering',
            ignore=ALL + " about everything anything information details facts so far personal you've things been profile "
                         "notes before who myself told still retained previous knew had what how much life",
            reject=r'^(?!.*\b(?:about me|on me|my profile|about who i am|about myself|about my life)\b)')),
    ('calendar schedule agenda appointments commitments',
     Choice('agenda', dict(do='agenda', act='read', when='today', aloud=True), 'what is on my calendar today', 'read me today’s agenda',
            ask=SHOW + r'|walk me through|go over|run down', day=r"today|today's|for the day", calendar=r'calendar|schedule|agenda|appointments|commitments',
            ignore=ALL + ' events meetings scheduled entire full planned day everything going happening items entries plan '
                         'according says upcoming daily plans')),
    ('windows system computer pc settings',
     Choice('tweaks', dict(do='tweak', to='list'), 'what settings did you change in windows', 'show the changes you made to Windows settings', 'which settings have you changed',
            ask=SHOW + r'|have|did|name', windows=r'windows|system|computer|pc', changes=r'change[sd]?|modify|modified|tweaks?|tweaked|adjusted|adjustments|altered|modifications|edit(?:ed|s)?|adjust|alter|touch',
            ignore=ALL + " settings preferences options configuration did made you've been by so far altered system during "
                         "session lately today anything pc done computer configured recently recent", reject=r'^(?!.*\b(?:settings|preferences|system|windows|pc|computer)\b)|^(?!.*\b(?:you|your|you\'ve)\b)')),
    ('updates update updating outdated upgraded upgrade upgrades releases versions updatable updated',
     Choice('programs', dict(do='program', act='updates', more=True), 'check my programs for updates', 'which apps need updating',
            ask=SHOW + r'|are|do', programs=r'apps|applications|programs|software', updates=r'updates?|updating|outdated|new versions?|new releases?|updatable|upgrades?|needing updates?|ready to update|updated|updates to install|can be updated|upgraded|upgrade|new updates',
            omit=r"i haven't installed",
            ignore=ALL + ' need needs pending installed windows computer pc waiting ready require requiring newer versions '
                         'due releases updatable upgraded version behind needing notifications updated attention has software '
                         'program upgrade patches be might which new',
            reject=r'^(?:update|install|upgrade|download)\b')),
    ('game',
     Choice('gaming', dict(do='gaming', game=True), 'this is a game', 'mark this application as a game',
            say=r'is|mark|identify|treat|recognize|recognise|consider|classify|flag|register|designate|label|tag|count|regard|set|change|save|note|remember|update|make|declare|identify|recognised|recognized|record|categori[sz]e|acknowledge|counts',
            omit=r"i want|this one (?=is a game)|i(?:'m| am) telling you|tell yourself|let me tell you|and remember it|for future use|from now on|for the future|in your records|and (?:treat|remember) it as",
            ignore="that one the of it this current active foreground program app application window as a video running open "
                   "type category software currently now program's application's app's to identification classification kind "
                   "records itself be that's listed want me for future use go going forward such so considered recognized "
                   "class title about",
            reject=r'^(?:is|what|which|where|why|how|do|can|should)\b|^(?!.*\b(?:this|current|active|foreground)\b)|\b(?:not|if|when|please tell|should|ask)\b')),
    ('music songs song tune tunes tracks',
     Choice('tunes', dict(do='play', what='', more=True), 'play some music', 'put on some tunes',
            play=r'play|put on|start|turn on|get|put|give|start playing|listen to|surprise|find|choose|put on|give', music=r'music|songs?|tunes?|tracks', omit=r"i (?:have no|don't have a) preference|no preference|i don't mind what|you (?:want|find|like|choose)|any kind of|it doesn't matter what|and play it|whatever you want|i don't care what",
            ignore=HERE + ' some any random playing going whatever background something anything like hear listen kind tune '
                          'song genre',
            reject=r'\b(?:my|this|that|the|next|previous)\b')),
    ('terppilot pilot',
     Choice('renew', dict(do='renew', act='look', more=True), 'check for updates to terppilot', 'is a new TerpPilot version available',
            ask=SHOW + r'|is|are|look|see|verify|search|find out|scan', app=r"terp ?pilot(?:'s)?", updates=r'updates?|(?:new|newer|latest) versions?|(?:new|newer|fresh|latest) releases?|upgrades?|updating|patches',
            ignore=ALL + " newer new latest yet pending has been released ready version release know needs updating status "
                         "waiting information today recently installed software application there's update check",
            reject=r'\b(?:install|download|apply|get|run)\b')),
    ('java',
     Choice('java', dict(do='java', on=True), 'turn on the java access bridge', on=ON + r'|turned on|switched on',
            bridge=r"java(?:'s)? (?:access|accessibility) bridge",
            ignore=HERE + " windows computer pc system features support feature setting tool turned make sure want let's",
            reject=r'^(?:is|was|why|what|how|do|has)\b|\b(?:off|disable|stop)\b')),
    ('dwell',
     Choice('dwell', dict(do='dwell', act='on', more=True), 'turn on dwell clicking', on=ON + r'|turned on|switched on',
            dwell=r'dwell click(?:ing|s)?|dwell to click|click on dwell',
            ignore=HERE + ' mode feature option mouse cursor system clicks hover turned support running accessibility '
                          'settings pointer function make sure gets',
            reject=r'^(?:is|was|why|what|how|do|has)\b|\b(?:off|disable|stop)\b')),
    ('word',
     Choice('spelling', dict(do='spell', act='say', what='word'), 'spell this word', 'read the current word letter by letter',
            spell=r'spell|read|say|pronounce|speak|recite|give|tell', omit=r'letter by letter|one letter at a time|by letters|the spelling of|the letters of',
            ignore=READ + " selected highlighted under cursor text focus where each using speech voice clicked pointing has "
                          "whatever that's", reject=r'^(?!.*\b(?:spell|spelling|letter|letters)\b)')),
    ('score scoreboard',
     Choice('gamefeed', dict(do='gamefeed', act='ask', asks=['score'], more=False), 'what is the score', 'tell me the game score',
            score=r'score|scoreboard', ask=SHOW + r'|give|report|say|read|check',
            ignore=HERE + ' game match round live latest scoreboard so far update out loud stands quick question moment '
                          'running scoring between teams result know going check point as is points saying wise stand does',
            reject=r'\bmy score\b')),
    ('word',
     Choice('retouch', dict(do='retouch', act='select', what=['unit', 'word', 'last', 1], sure=True, open=True), 'select the last word',
            select=r'select|highlight|mark|pick|grab', last=r'last|final|most recent|end',
            ignore=HERE + ' text input field box document editing line typed end closing wrote')),
    ('time clock hour',
     Choice('sums', dict(do='sums', of='what time is it', aloud=True), 'what time is it', 'tell me the current time',
            ask=SHOW + r'|give|read|say|know', time=r'time|hour',
            ignore=HERE + " is local clock exact precise moment out loud aloud tell time computer pc system quick question "
                          "showing day it's",
            reject=r'^(?!.*\b(?:time|hour)\b)|\b(?:what time (?:is|was) (?:the|my|this|that)|did|was)\b')),
    ('chat viewers audience livestream',
     Choice('onair', dict(do='onair', act='chat', sum=True), 'summarize the chat', 'what is my live stream chat discussing',
            chat=r'chat|audience|viewers|livestream|livestream chat|live chat|stream chat', brief=SUMMARY + r'|talking about|discussing|saying|conversation|chatting about|discussion|talking|focused on|going on|happening|trending|topics|themes|bringing up|about|saying|buzz|came up|talk about|topic|having', omit=SHOW + r'|what people are|what people|going on in',
            ignore=HERE + " streaming stream livestream live viewers audience messages about topics people are conversation "
                          "discussion latest saying topic focused bringing has been centered themes trending chatters quick "
                          "main stream's livestream's broadcast channel which updates lately talk things happening being came "
                          "telling is showing big recently most")),
    ('escape esc',
     Choice('keys', dict(do='keyboard', act='press', keys='escape', times=1, more=True), 'press escape',
            press=r'press|hit|tap|push|simulate|use|strike', escape=r'esc|escape',
            ignore=HERE + ' keyboard key once button single time one only')),
    ('menu',
     Choice('menuing', dict(do='menuing', act='read'), 'read the menu', 'what is in this menu',
            ask=SHOW + r'|go over',
            ignore=ALL + ' options items entries choices commands contents visible open displayed popup drop down showing '
                         'does select which screen dropdown offers titles read shown')),
    ('pdf',
     Choice('pdfform', dict(do='pdf', act='fill', more=True), 'fill in this pdf form', 'complete this PDF',
            fill=r'fill|complete|populate|autofill|finish|help (?:me )?fill|help (?:me )?complete',
            ignore=HERE + ' form out fields document file application open blanks screen viewing filling front visible field '
                          'blank provided page necessary automatically')),
    ('seconds',
     Choice('hearsay', dict(do='hearsay', again=10, loop=False, more=True), 'replay the last ten seconds', 'rewind the audio ten seconds and play it again',
            replay=r'replay|play|repeat|hear|listen|rewind and play|rewind|rerun|play back|bring back|go back|run', last=r'last|previous|past|most recent|final', ten=r'ten|10', omit=r'and (?:play|replay|repeat)|once more|say that again|i missed that',
            ignore=HERE + " audio computer pc system sound again back output let playing played once part said heard over "
                          "playback ago get go loud by computer's missed so previously")),
    ('field box input entry',
     Choice('formfill', dict(do='field', act='next'), 'next field', 'go to the next field',
            go=GO + r'|tab|focus|place|position|select|shift|pick|proceed', next=r'next|following|subsequent', field=r'field|box|input|entry|input box',
            ignore=HERE + ' form text input cursor focus onto forward entry typing page step ahead over comes')),
)

WEB = (
    ("slack channel channel's",
     Choice('teamchat', dict(do='chat', act='missed', more=True, sure=True), 'what is new in this channel', 'catch me up on this Slack channel',
            news=r'miss(?:ed)?|catch me up|updates?|news|happened|new|recent|latest|changed|summari[sz]e|recap|summary|happening|highlights|catch up', omit=SHOW + r'|since i was (?:away|gone)|i haven\'t seen|i have missed',
            ignore=HERE + " slack messages channel channel's chat did do anything while away gone been happening going out "
                          "since last time summary recap conversation team's main points today seen highlights key quick "
                          "things brief what missed you've give tell show important telling newest information",
            reject=r'^(?!.*\bchannel\b)(?!.*\bslack\b)')),
    ('canvas drawing sketch board zoom',
     Choice('strokes', dict(do='drag', act='zoom', way='fit'), 'zoom to fit', 'fit the whole drawing on screen', 'show the entire canvas',
            fit=r'fits?|visible|show|see|display|scale|adjust|resize|fits on',
            ignore=HERE + ' zoom make drawing canvas entire whole complete all everything sketch board screen window view so '
                          'can into is full strokes once work size drawn onto stroke drew every include same time until '
                          'objects image visible viewing display out',
            reject=r'^(?!zoom to fit$)(?!.*\b(?:canvas|drawing|sketch|board)\b)')),
    ('words word',
     Choice('gdocs', dict(do='gdoc', count='words', more=True), 'count the words in this document', 'what is the word count in Google Docs',
            count=r'count|how many|number|total|tally|measure|calculate', word=r'words?', omit=LIST + r'|what(?: is|\'s)?|google docs?',
            ignore=HERE + ' doc document file text all total are there is does contain contains whole entire open has quickly '
                          'editing determine need measure full viewing page')),
    ('video clip',
     Choice('playit', dict(do='playit', n=1), 'play the second video', play=r'play|start|watch|put on|begin|launch|run|open|select|hit play on|press play on|get(?= .+ playing$)',
            second=SECOND, video=r'video|clip',
            ignore=PAGE + " playing playback listed videos one top player whichever order above result that's position number "
                          "appears ahead want")),
    ("yesterday yesterday's",
     Choice('before', dict(do='go'), 'open the page from yesterday', 'go back to the website i visited yesterday',
            open=OPEN + r'|return|reopen|revisit|navigate|restore|find|load|relaunch|reopened', page=r'page|webpage|site|website|tab', omit=r"yesterday's|yesterday",
            ignore=HERE + ' web visited looked opened viewed saw browsed again back yesterday went one single only browsing '
                          'used viewing had earlier', reject=r'^(?!.*\byesterday\b)')),
    ('results',
     Choice('trail', dict(do='trail', act='results'), 'go back to the search results', 'return to my results page',
            back=r'back|return|revisit|restore|reopen|switch back|go back|go|navigate|bring up',
            ignore=HERE + ' go take bring get navigate show move jump head search list page previous original again screen '
                          'had before listing searched earlier view switch')),
    ('cheapest lowest least affordable',
     Choice('results', dict(do='results', act='open', by='price', more=True), 'open the cheapest one',
            show=r'open|click|bring up|pull up|take|go|visit|load|view|navigate|select|pick|launch', cheap=CHEAP + r'|costs the least|costs least|least expensive',
            ignore=PAGE + ' result product item one option listing shopping these products those among items found deal link '
                          'available price listed into costs through which is options opening get clicking lowest most '
                          'affordable offer')),
    ('cheapest lowest least affordable',
     Choice('gather', dict(do='gather', scope='all', by='price', more=True), 'find the cheapest across all pages',
            ask=SHOW + r'|search|scan|look|go through|browse|compare|review|identify|locate', cheap=CHEAP, pages=r'pages?', all=r'all|every|each|entire',
            ignore=PAGE + ' across through over throughout result product thing item one option listing shopping these '
                          'products those among items deal available and price lowest',
            reject=r'\b(?:open|click|select|buy|order)\b')),
    ('price prices cheapest lowest',
     Choice('sift', dict(do='sift', act='sort', by='price', down=False), 'sort by price low to high', 'order by cheapest first',
            sort=r'sort|order|arrange|organize|rank|reorder|list|put|sorted|sorting|show|set|make', ascending=r'low(?:est)? to high(?:est)?|ascending|cheapest first|lowest first|lowest price first|increasing|low first|cheapest to most expensive|lowest priced first|lowest price first|lowest price|lowest prices first|cheapest to priciest|increasing price|price ascending|lowest cost first|cheapest item is on top|lowest cost',
            ignore=PAGE + ' shopping products items listings price prices by order cost starting these make sorted sorting '
                          'appear comes item top based start set listed so is')),
    ('pages screens twice times screenfuls',
     Choice('scrolls', dict(do='scrolls', way='down', pages=2), 'scroll down two pages', 'page down twice',
            scroll=r'scroll|move|go|navigate|jump|page|advance|drop|take', pages=r'pages|screens|times|screenfuls', two=r'two|2|twice', down=r'down(?:wards?)?', omit=r'and nothing else|nothing more',
            ignore=HERE + ' exactly by full whole view screen pdf document editor file window more another forward screenfuls '
                          'length position only browser')),
    ('second 2nd 2 two',
     Choice('pagelist', dict(do='listed', n=1, word='item'), 'open the second item', 'open number two in the list',
            open=r'open|click|activate|choose|pick|select|launch|access|load|hit|view|show', second=SECOND, item=r'item|entry|option|listing|element|row|thing|line|one|result|file',
            omit=r'and(?= open it)|that\'s|whatever is|by opening it', reject=r'^(?!.*\b(?:list|item|entry|option|listing|element|row|thing|line|result|items|entries)\b)',
            ignore=HERE + " list visible displayed shown screen page top down one items entries whatever place thing below "
                          "options list's")),
)


def index(groups):
    out = {}
    for keys, choice in groups:
        for word in keys.split():
            out.setdefault(word, []).append(choice)
    return out


BY_OWNER = {c.key: c for _, c in GENERAL + WEB}
DESKTOP = index(GENERAL)
BROWSER = index(GENERAL + WEB)


def candidates(said, browser):
    table = BROWSER if browser else DESKTOP
    return dict.fromkeys(c for word in said.split() for c in table.get(word, ()))


# These four have literal arguments. Never match a similar word, fill a
# default, or hand an owner just the first clause. Return a proposal only;
# compare the *whole* result of its own parser, retaining the bound step.
MAIL = re.compile(
    r"(?:show|find|locate|list|search for|pull up|get|look up|bring up|where are|what|check|i'm looking for)"
    r" (?:(?:me|my|the|all|any|of|what|everything) )*(?:e ?mails?|mail)"
    r"(?: i (?:got|received)| do i have)? (?:from (?P<who>[a-z]+)|(?P<sent>[a-z]+) sent(?: me)?)"
    r"(?: in my inbox)?")
SENT = re.compile(
    r"(?:find|show|locate|list|look up|pull up|get|bring up) (?:me )?(?:(?:what|everything|anything) "
    r"(?P<who>[a-z]+) (?:has )?(?:emailed(?: me)?|sent(?: me)? (?:by|via) email)|"
    r"(?P<whose>[a-z]+)'s emails(?: in my inbox)?)")
SENDER = re.compile(r"(?:find|show|search for|list|look for) (?:my |the )?(?:e ?mails?|mail) with ([a-z]+) as (?:the )?sender")
INBOX = re.compile(r"(?:check|look through|search|scan) (?:my |the )?(?:inbox|mail|emails) for (?:anything |messages |mail |emails )?from ([a-z]+)")
SITE = r"(?:this|the|current) (?:web ?site|site)"
QUERY = r"(?:(?:the )?(?:exact )?(?:words|phrase|text) )?([\w]+(?: [\w]+){0,6}?)"
SEARCH = (
    re.compile(rf"(?:search|look through|scan) {SITE}(?:'s content)? for {QUERY}(?: exactly)?", re.I),
    re.compile(rf"(?:find|look up|look for|lookup|search for|hunt down) {QUERY} (?:here |somewhere )?(?:on|in|within) {SITE}", re.I),
)
ONCE = r"(?: (?:only )?(?:once|one time|a single time)(?: only)?)?"
WHEN = r"(?:(?:right(?: away)?|immediately) )?(?:as soon as|the second|once|when|as)"
APPEARS = r"(?:first )?(?:appears|shows(?: up)?|comes up|pops up|(?:is |'s )(?:visible|displayed|shown|there))"
BUTTON = r"(?:(?:the )?button (?:named|called|label(?:l)?ed) |the )?([a-z]+)(?: button)?"
CLICK = (
    re.compile(rf"(?:press|tap|click) {BUTTON}{ONCE} {WHEN} (?:it |it(?='s)){APPEARS}{ONCE}"),
    re.compile(rf"{WHEN} {BUTTON} {APPEARS} (?:press|tap|click) it{ONCE}"),
)


class Literal(NamedTuple):
    key: str
    example: str
    step: dict


def literal(said, original, browser):
    if not said or re.search(r'\b(?:and|or|then|after|except|instead|not|never|no|stop)\b', said):
        return
    if 'mail' in said:
        if m := MAIL.fullmatch(said) or SENT.fullmatch(said) or SENDER.fullmatch(said) or INBOX.fullmatch(said):
            who = next(value for value in m.groups() if value)
            if who not in ('him', 'her', 'them', 'me', 'yesterday', 'today', 'someone', 'anyone'):
                return Literal('mailweb', 'find emails from ' + who, {'do': 'mail', 'act': 'find', 'from': who, 'more': True, 'sure': True})
    if browser and 'site' in said:
        for rule in SEARCH:
            if m := rule.fullmatch(said):
                # Query capitalization matters. No normalization of its contents.
                name = re.search(r'(?<!\w)' + re.escape(m[1]) + r'(?!\w)', original, re.I)
                if name and not re.search(r'\b(?:page|instead|here|below|above|from|near|under|only|price|cheapest|mention|text|every|all|about|exact|matches|results?|occurrences|examples|appears|appearing|word|phrase|words|term|anywhere|site|website)\b', m[1]):
                    return Literal('sitesearch', 'search this site for ' + name[0], dict(do='sitesearch', text=name[0], more=True))
    if re.search(r'\b(?:click|press|tap)\b', said):
        for rule in CLICK:
            if (m := rule.fullmatch(said)) and m[1] not in ('it', 'that', 'once', 'button', 'this'):
                return Literal('react', 'click ' + m[1] + ' when it appears', dict(do='react', press=m[1]))
    if 'my ' in said or 'our ' in said:
        import papers
        if papers.MINE.fullmatch(said):
            return Literal('papers', said, dict(do='papers', ask=said))
