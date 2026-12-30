"""Closed add-on choices. The example goes to that owner only, under the original request.

No file names, field values, web targets, names of people, or consent are
interpolated. The returned step (possibly a bound subclass) must match too.
"""
from wordsense import Meaning
from workwords import HERE, LIST, WHAT, FRONT, WANT, OPEN


class Choice(Meaning):
    def __init__(self, owner, step, example, *more, **words):
        super().__init__(owner, example, *more, **words)
        self.step, self.example = step, example


ASK = LIST + '|' + WHAT
SHOW = HERE + ' any all every each your are is there have can you do available list now currently out off names at moment'
BIGGER = r'bigger|larger|grow|increase|enlarge|make bigger|make larger|expand|bump up|raise'
SIZE = HERE + ' make size text font of increase little bit slightly please use'
PAGE = HERE + ' website site browser web tab document webpage screen open visible displayed'

GENERAL = (
    Choice('skills', dict(do='skill', act='list'), 'what skills do i have', 'list your skills',
           ask=ASK,
           ignore=SHOW + ' installed enabled ready use access perform online accessible running presently usable ones which '
                         'time today'),
    Choice('workers', dict(do='work', act='status'), 'check on my workers', 'what are the background agents doing',
           ask=ASK + r'|is|are|look|report|see|give me', team=r'workers|background workers?|background agents|swarm|worker status|worker processes',
           ignore=SHOW + ' doing status activity progress running working still busy anything operating background their '
                         'processes hung finished stopped health quick responding work been latest job process statuses yet '
                         'state hanging pending behind scenes us activities'),
    Choice('captions', dict(do='captions', act='bigger'), 'make the captions bigger', 'increase caption size',
           bigger=BIGGER + r'|turn up|scale up|blow up|boost|make larger', captions=r'captions?|captioning|subtitles?',
           ignore=SIZE + ' live screen words them ones easier read display while seeing be so run help scale'),
    Choice('fixit', dict(do='fix', what='sound'), 'i have no sound', 'troubleshoot the missing audio',
           problem=r"no|missing|not working|stopped working|broken|doesn't work|won't work|not playing|can't hear|cannot hear|not getting any|silent|quiet|gone|not producing|not making|no longer working|not coming through|isn't producing|won't|not hearing|nothing|stopped|lack of|isn't working|isn't making|isn't producing|can't get|no longer makes",
           audio=r'audio|sound|speakers|computer(?= (?:is|has gone|went) (?:silent|quiet))', omit=r'all of a sudden|coming (?:out )?of|all at once|find out|what(?:\'s| is) wrong|what(?:\'s| is)|look into|figure out|help me|tell me|has stopped working(?= because)',
           ignore=HERE + " troubleshoot fix diagnose check why is pc computer laptop windows output there system any speakers "
                         "has wrong help figure computer's pc's machine completely analyze causing through something cause "
                         "there's out working hear coming problem issue getting suddenly be went need seems still isn't tell "
                         "going something's come what's produce produces noise"),
    Choice('space', dict(do='space', act='full'), 'what is taking up my disk space', 'show me what uses the most disk space',
           ask=ASK + r'|identify', used=r'uses?|using|eating|consuming|takes?|taking|hogging|filling|fills|occupying|consumes?|hogs?|uses up|biggest|largest',
           disk=r'disk|storage|drive|ssd|hard drive',
           ignore=HERE + ' space most all so much pc computer laptop whatever is room stored portion machine windows consumer '
                         'thing items things out folders files are large big consumption local directories size usage'),
    Choice('across', dict(do='lift'), 'copy this table', 'copy the table in this picture to my clipboard',
           copy=r'copy|copied|grab|extract|lift|put', omit=r'(?:take|select)(?= .+ and copy)|and(?= copy)|i see|get(?= .+ copied)',
           ignore=HERE + " clipboard image photo picture screenshot visible shown displayed onto screen into appears pictured "
                         "showing that's"),
    Choice('redpen', dict(do='check', loose=True, more=True), 'check this for mistakes', 'look for errors in my writing',
           'proofread this text', check=r'are there|check|scan|review|look for|point out|find|spot|identify|flag|catch|proofread|go through|look over|mark|go over|tell|read through|catch',
           mistakes=r'mistakes?|errors?|typos?|grammar|spelling|misspellings?|misspelled words', omit=r'what i (?:wrote|typed)',
           ignore=HERE + ' writing text written document paragraph draft sentence message any grammatical letter note cover '
                         'screen quick has misspelled words error short story mark passage over essay problems see read off '
                         'quickly need notes anything wrong free catch punctuation paper resume checked content scan issue do '
                         'and caption are there',
           reject=r'^(?!.*\b(?:proofread|text|writing|spelling|grammar|written|document|paragraph|draft|sentence|message|grammatical|essay|passage|resume|writing|story|mistakes?|typos?|wrote|typed)\b)'),
    Choice('hello', dict(do='hello', act='ideas'), 'what can you do', 'list your capabilities', 'give me some examples of things you can do',
           ask=ASK + r'|describe|explain|outline|run down', ability=r"capabilities|abilities|things you can do|can you do|can you help with|can you handle|you(?:'re able to| can) do|i can ask you|can you|you can|you are able to|you're able to|are you able to|are you capable of|are you good for|functions|features|commands|services|your role|you offer|you're capable of|can do|help with|do you support|do you perform|are you good|can you assist me|are the things you can|are you able|can you fulfill|are you designed|do you have|can you assist with|can you help|can you perform|can you fulfill",
           ignore=HERE + ' some examples things your assistant available kinds sorts type types all quick rundown list main '
                         'tasks features requests people kind provide possible work jobs different common task help about '
                         'support overview useful sort handle assist fulfill perform good'),
    Choice('narrate', dict(do='narrate', act='again', aloud=True), 'say that again', 'repeat your last answer', 'repeat what you just said',
           repeat=r'repeat|say|read|speak|restate|replay|tell|repeating|go over', prior=r'again|once more|one more time|last|most recent|previous|what you (?:just )?said',
           omit=r'i missed (?:that|it)|i (?:didn\'t hear|missed) you|i wasn\'t listening|(?:can|could) you',
           ignore=HERE + ' your answer reply response message sentence spoken aloud out loud back thing you said told moment '
                         'ago answered mind gave words statement',
           reject=r'\bmy (?:last|most recent|previous) '),
    Choice('meter', dict(do='meter', act='cost'), 'how much did the last task cost', 'tell me the price of my previous request',
           ask=ASK, prior=r'last|previous|most recent|latest', target=r'task|request|job|query|command|action|run|thing you did',
           cost=r'cost|price|charge|spend|spent|costly|expense|bill|costs|consume|use up',
           ignore=HERE + ' how much what did you we total money ai model usage run completed when ran token latest reading '
                         'amount use figure consume execution there terms your meter full dollars'),
    Choice('barsize', dict(do='barsize', size='bigger', more=True), 'make the bar bigger', 'enlarge the TerpPilot bar',
           bigger=BIGGER + r'|scale up|scale(?= .+ up$)|blow up|boost|huge|more prominent', bar=r"bar(?:'s)?|toolbar", omit=r"terp ?pilot(?:'s)?|your|than it is",
           ignore=SIZE + ' control assistant voice resize set be screen scale prominent away made like huge dimensions give '
                         'let taller by need possible allow',
           reject=r'^(?!.*\b(?:terp ?pilot|your|assistant|voice)\b)(?!make the bar bigger$)'),
    Choice('ease', dict(do='ease', what='magnifier', to='on', more=True), 'turn on the magnifier', 'launch Windows Magnifier',
           open=OPEN + r'|turn on|switch on|enable|fire up|(?:turn|switch)(?= .+ on$)|turned on|activate|start',
           ignore=HERE + ' windows screen tool app desktop pc computer settings running feature accessibility'),
    Choice('notices', dict(do='notice', act='list'), 'what have you noticed', 'what tasks have you noticed i keep repeating',
           ask=ASK + r'|point out|are|have|share|describe|did', omit=r'do i|have i|so i can review them|stand out to you|in my everyday computer use', notice=r'noticed|notice|spotted|seen|observed|identified|picked up|keep repeating|repeatedly|again and again|repeat|repeating|repeated|routinely|regularly|keep doing|recurring|repeatedly doing|repetition|recurring|often|frequently|returning to|reappearing|patterns|keep coming back to|revisit|tend to do|repeated activities|commonly|keep doing|come up again and again|keep coming back to',
           ignore=SHOW + " tasks repeated keep repeating routine routines patterns actions often doing regularly things most "
                         "during day think work jobs been activities returning daily workflow reappearing repetition coming "
                         "back follow pc perform same done kept those always lately over again seem you've what which about "
                         "certain them many times week task activity tend pattern these commonly particular"),
    Choice('inbox', dict(do='inbox', act='missed'), 'read my windows notifications', 'show the recent Windows alerts',
           'read the notifications', ask=ASK + r'|recite|say|go through|go over|speak', messages=r'notifications|alerts|notices|notification history|notification center',
           ignore=SHOW + ' recent recently latest new unread missed desktop aloud loud computer pc received gotten lately '
                         'came about arrived feed through over most'),
    Choice('unhurried', dict(do='patience'), 'give me more time to speak', 'allow me extra time to finish talking', 'please wait longer before answering', 'keep listening while i finish talking', 'let me keep speaking a little longer', 'i need extra time to finish my thought', 'keep listening i am still speaking', 'i need a few more seconds to finish', 'extend the listening time', 'give me time to finish talking', 'let me keep speaking',
           ask=r'give|allow|let me have|leave|provide|extend|wait|pause|increase|give|let|keep|need|be|' + WANT, more=r'more|extra|longer|additional|patient',
           duration=r'time|seconds|room|window', voice=r'speak|speaking|talk|talking|sentence|speech|finish my sentence|finish my sentences|listening|listen|thought|say|words',
           ignore=HERE + " finish little bit before you respond need complete saying few window room words allowance waiting "
                         "listening what keep during answering answer yet while because i'll continue thought say still "
                         "listen end going enough moment pause extra so wait without patient speak hearing speaking needed "
                         "process out",
           omit=r"i(?:'m| am) not done yet|slow down and|and let me|so i can|to get my words out|i haven't finished|i(?:'m| am) not finished|i(?:'m| am) still going|don't interrupt me|can you not interrupt me"),
)
WEB = (
    Choice('reader', dict(do='page', ask='summarize this page', about='sum'), 'summarize this page', 'give me a summary of this article',
           brief=r'summari[sz]e|summary|recap|outline|sum up|gist|overview|rundown|digest|main points|key points|highlights|short version|main ideas|brief|overview|key takeaways',
           subject=r'page|webpage|article|website|site', omit=FRONT + '|' + WHAT,
           ignore=PAGE + ' give tell read show get short quick brief contents content about looking covers reading text '
                         'briefly viewing showing ideas page appear shown write provide overall'),
    Choice('listen', dict(do='listen', act='read'), 'read this page', 'read this article aloud',
           read=r'read|speak|recite|narrate|voice|say', subject=r"(?:page|webpage|article|screen|text)(?:'s)?", omit=FRONT + r"|what(?: is|'s) on|from the top",
           ignore=PAGE + ' aloud loud out whole full entire text contents content shown through says window reading viewing '
                         'front'),
    Choice('surf', dict(do='web', act='zoom', to='in'), 'zoom in', 'zoom in on this page', 'make this webpage bigger',
           zoom=r'zoom(?= .+ in$)|zoom in|enlarge|bigger|larger|magnify|zoom into|zooming in|magnify|raise the zoom|increase (?:the )?zoom',
           ignore=PAGE + " make little bit more slightly tab's zooming showing content looking closer viewing level page so "
                         "text",
           reject=r'^(?:bigger|larger|enlarge)$'),
    Choice('formcheck', dict(do='formcheck', act='first', loose=True), 'go to the first missing field',
           omit=r'and(?= report| tell)|and tell me what it is', go=r'report|find|go|show|locate|jump|take|point|bring|move|highlight|focus|check|search|spot|identify|scan|look for|where|where\'s|which|tell|name|report',
           first=r'first|earliest|1st', missing=r"missing|unfilled|empty|blank|incomplete|unanswered|uncompleted|not completed|still need to fill in|without data|skipped|not filled in|hasn't been filled in",
           field=r'field(?:\'s)?|box|input|entry',
           ignore=PAGE + ' page form required left unanswered out still address report through yet need fill complete '
                         'location is data has tell there one'),
    Choice('checkout', dict(do='checkout', act='check'), 'check my cart', 'review the shopping basket',
           omit=r"before i (?:submit|place) (?:the |my )?order|so i can (?:check|confirm|see|review) (?:the )?(?:contents|items)|so i know what i'm buying", check=r'check|review|go over|look over|inspect|verify|double check|read|see|confirm|look at|list|take a look|is|tell|' + ASK, cart=r'cart|basket',
           ignore=PAGE + ' shopping contents items checkout order before checking out everything off all are payment paying '
                         'prior added through is waiting correct step going online products moment'),
    Choice('webstate', dict(do='page state', ask='down'), 'is this site down', 'check this website is down',
           site=r"(?:site|website|webpage|page|domain|url)(?:'s)?", down=r'down|offline|unavailable|unreachable|not responding|not working|not loading|not available|dead|inaccessible|availability|available|online|status|working|loading|accessible|up and running|up|not accessible',
           ask=r'is|check|tell|see|find out|confirm|verify|look|status',
           ignore=HERE + ' web still server service moment domain correctly properly everyone else other users running before '
                         'continue'),
    Choice('tabkeeper', dict(do='tabs', act='count'), 'how many tabs are open', 'count the open tabs',
           ask=r'count|how many|number|total', tabs=r'tabs|tab(?= count)', omit=r"i'd like to know|what's|quick question|find out|check|what is|what are|let me know|can you tell me",
           ignore=PAGE + ' do tell give show get out all there running are is moment report figure sitting curious going '
                         'quickly window what total'),
    Choice('headings', dict(do='headings', kind='heading', act='list', aloud=True, more=True), 'list the headings',
           ask=ASK, omit=r'and list them', heading=r'headings|(?<=section )heading|(?<=each )heading|(?<=every )heading',
           ignore=PAGE + ' page all each every out aloud loud available there are names as section them titles does contain '
                         'article has name which labels appears text'),
)
BY_OWNER = {c.key: c for c in GENERAL + WEB}
