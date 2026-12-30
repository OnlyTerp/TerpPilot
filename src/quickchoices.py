"""Closed add-on choices. The example goes to that owner only, under the original request.

No file names, field values, web targets, names of people, or consent are
interpolated. The returned step (possibly a bound subclass) must match too.
"""
import re

from wordsense import Brief, Meaning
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
           ask=ASK, ignore=SHOW + ' installed enabled ready use access got to perform online'),
    Choice('workers', dict(do='work', act='status'), 'check on my workers', 'what are the background agents doing',
           ask=ASK + r'|is|are', team=r'workers|background workers|background agents|swarm',
           ignore=SHOW + ' up to doing status activity progress running active currently working still busy anything operating background'),
    Choice('captions', dict(do='captions', act='bigger'), 'make the captions bigger', 'increase caption size',
           bigger=BIGGER + r'|turn up', captions=r'captions?|captioning|subtitles?', ignore=SIZE + ' live on screen words'),
    Choice('fixit', dict(do='fix', what='sound'), 'i have no sound', 'troubleshoot the missing audio',
           problem=r"no|missing|not working|stopped working|broken|doesn't work|won't work|not playing|can't hear|cannot hear|not getting any",
           audio=r'audio|sound', omit=r'all of a sudden|coming (?:out )?of|all at once',
           ignore=HERE + ' troubleshoot fix diagnose check why is pc computer laptop windows output there system any speakers'),
    Choice('space', dict(do='space', act='full'), 'what is taking up my disk space', 'show me what uses the most disk space',
           ask=ASK, used=r'uses?|using|eating|consuming|takes?|taking|hogging|filling|fills|occupying',
           disk=r'disk|storage|drive|ssd|hard drive', ignore=HERE + ' space most all so much pc computer laptop whatever is'),
    Choice('across', dict(do='lift'), 'copy this table', 'copy the table in this picture to my clipboard',
           copy=r'copy|copied|grab|extract|lift|put', omit=r'(?:take|select)(?= .+ and copy)|and(?= copy)|i see|get(?= .+ copied)',
           ignore=HERE + ' clipboard image photo picture screenshot visible shown displayed onto screen into'),
    Choice('redpen', dict(do='check', loose=True, more=True), 'check this for mistakes', 'look for errors in my writing',
           'proofread this text', check=r'check|scan|review|look for|point out|find|spot|identify|flag',
           mistakes=r'mistakes?|errors?|typos?|grammar|spelling', omit=r'what i (?:wrote|typed)',
           ignore=HERE + ' writing text written document paragraph draft sentence message any grammatical letter note cover screen',
           reject=r'^(?!.*\b(?:proofread|text|writing|spelling|grammar|written|document|paragraph|draft|sentence|message|grammatical|mistakes?|typos?|wrote|typed)\b)'),
    Choice('hello', dict(do='hello', act='ideas'), 'what can you do', 'list your capabilities', 'give me some examples of things you can do',
           ask=ASK, ability=r"capabilities|abilities|things you can do|can you do|can you help with|can you handle|you(?:'re able to| can) do|i can ask you",
           ignore=HERE + ' some examples things your assistant available kinds sorts type types all quick rundown list'),
    Choice('narrate', dict(do='narrate', act='again', aloud=True), 'say that again', 'repeat your last answer', 'repeat what you just said',
           repeat=r'repeat|say|read|speak|restate|replay', prior=r'again|once more|one more time|last|most recent|previous|what you (?:just )?said',
           omit=r'i missed (?:that|it)|i (?:didn\'t hear|missed) you|i wasn\'t listening|(?:can|could) you',
           ignore=HERE + ' your answer reply response message sentence spoken aloud out loud back thing you said',
           reject=r'\bmy (?:last|most recent|previous) '),
    Choice('meter', dict(do='meter', act='cost'), 'how much did the last task cost', 'tell me the price of my previous request',
           ask=ASK, prior=r'last|previous|most recent', target=r'task|request|job|query|command',
           cost=r'cost|price|charge|spend|spent|costly', ignore=HERE + ' how much what was did you we total money ai model usage'),
    Choice('barsize', dict(do='barsize', size='bigger', more=True), 'make the bar bigger', 'enlarge the TerpPilot bar',
           bigger=BIGGER, bar=r"bar(?:'s)?|toolbar", omit=r"terp ?pilot(?:'s)?|your|than it is",
           ignore=SIZE + ' control assistant voice resize set be screen',
           reject=r'^(?!.*\b(?:terp ?pilot|your|assistant|voice)\b)(?!make the bar bigger$)'),
    Choice('ease', dict(do='ease', what='magnifier', to='on', more=True), 'turn on the magnifier', 'launch Windows Magnifier',
           open=OPEN + r'|turn on|switch on|enable|fire up|(?:turn|switch)(?= .+ on$)|turned on',
           ignore=HERE + ' windows screen tool app desktop pc computer settings'),
    Choice('notices', dict(do='notice', act='list'), 'what have you noticed', 'what tasks have you noticed i keep repeating',
           ask=ASK + r'|point out', notice=r'noticed|notice|spotted|seen|observed|identified|picked up|keep repeating|repeatedly|again and again|repeat',
           ignore=SHOW + ' tasks repeated keep repeating routine routines patterns actions often doing regularly things most during day'),
    Choice('inbox', dict(do='inbox', act='missed'), 'read my windows notifications', 'show the recent Windows alerts',
           'read the notifications', ask=ASK, messages=r'notifications|alerts',
           ignore=SHOW + ' recent recently latest new unread missed desktop aloud loud computer pc received gotten lately came'),
    Choice('unhurried', dict(do='patience'), 'give me more time to speak', 'allow me extra time to finish talking',
           ask=r'give|allow|let me have|leave|provide|' + WANT, more=r'more|extra|longer|additional',
           voice=r'speak|speaking|talk|talking|finish my sentence|finish my sentences', ignore=HERE + ' finish little bit before you respond',
           omit=r"don't interrupt me|can you not interrupt me"),
)
WEB = (
    Choice('reader', dict(do='page', ask='summarize this page', about='sum'), 'summarize this page', 'give me a summary of this article',
           brief=r'summari[sz]e|summary|recap|outline|sum up|gist|overview|rundown|digest|main points|key points|highlights|short version|main ideas',
           subject=r'page|webpage|article|website', omit=FRONT + '|' + WHAT, ignore=PAGE + ' give tell read show get short quick brief contents content about'),
    Choice('listen', dict(do='listen', act='read'), 'read this page', 'read this article aloud',
           read=r'read|speak|recite|narrate|voice|say', subject=r"(?:page|webpage|article)(?:'s)?", omit=FRONT,
           ignore=PAGE + ' aloud loud out whole full entire text contents content'),
    Choice('surf', dict(do='web', act='zoom', to='in'), 'zoom in', 'zoom in on this page', 'make this webpage bigger',
           zoom=r'zoom in|enlarge|bigger|larger|increase (?:the )?zoom', ignore=PAGE + " make little bit more slightly tab's",
           reject=r'^(?:bigger|larger|enlarge)$'),
    Choice('formcheck', dict(do='formcheck', act='first', loose=True), 'go to the first missing field',
           go=r'find|go|show|locate|jump|take|point|bring|move|highlight|focus|check|search|spot',
           first=r'first|earliest|1st', missing=r"missing|unfilled|empty|blank|incomplete|skipped|not filled in|hasn't been filled in",
           field=r'field|box|input|entry', ignore=PAGE + ' page form required left unanswered out'),
    Choice('checkout', dict(do='checkout', act='check'), 'check my cart', 'review the shopping basket',
           check=r'check|review|go over|look over|inspect|verify|double check|' + ASK, cart=r'cart|basket',
           ignore=PAGE + ' shopping contents items checkout order before checking out everything off all are'),
    Choice('webstate', dict(do='page state', ask='down'), 'is this site down', 'check this website is down',
           site=r"(?:site|website|webpage|page)(?:'s)?", down=r'down|offline|unavailable|unreachable|not responding',
           ask=r'is|check|tell|see|find out', ignore=HERE + ' web still server service'),
    Choice('tabkeeper', dict(do='tabs', act='count'), 'how many tabs are open', 'count the open tabs',
           ask=r'count|how many|number|total', tabs=r'tabs|tab(?= count)', omit=r"i'd like to know|what's|quick question",
           ignore=PAGE + ' have got do tell give show get out all there running are is moment report'),
    Choice('headings', dict(do='headings', kind='heading', act='list', aloud=True, more=True), 'list the headings',
           ask=ASK, ignore=PAGE + ' page all each every out aloud loud available there are names as section'),
)
BY_OWNER = {c.key: c for c in GENERAL + WEB}


def pull(host, window):
    """Is a pull request on GitHub in front, with the add-on here that can read what it changes?"""
    return bool(hasattr(window, 'tap') and "hub" in getattr(host, 'addons', {}) and PULL.match(str(getattr(window, 'url', '') or '')))


PULL = re.compile(r'https://github\.com/[^/]+/[^/]+/pull/\d+')
CODE = re.compile(r'(?i)(?:code(?: - insiders)?|cursor|windsurf|vscodium|windowsterminal|cmd|pwsh|powershell)(?:\.exe)?')
# He wants to be taken somewhere, and the file is opened there. A question about the change opens nothing.
GOES = re.compile(r"\b(?:take|get|bring|lead|fly|drop|land|put|move|send|point|zoom|guide|direct|pull|walk) (?:me|us)\b(?! (?:up|through|a|an|some)\b)"
                  r"|\b(?:jump|hop|skip|scroll|go|head|navigate|fly|zoom|cut) (?:right |straight |directly |over |down |me )*(?:to|into|at)\b"
                  r"|\b(?:show|open|find|locate|pinpoint|highlight|spot|where(?:'s)?)\b.{0,60}?\b(?:bit|part|spot|place|line|section|piece|chunk|area|hunk)s?\b"
                  r"|\b(?:show|open|find)\b.{0,30}?\b(?:risk|danger|sketch|dodg|scar|iff|fish|shad|worr|unsafe|suspicious)\w* (?:code|change|edit|stuff|thing|function|file)s?\b", re.S)


def jumps(step, said):
    return "" if not step.get("jump") or GOES.search(said.casefold()) else "he asked what changed, and not to be taken there. Leave jump out, or end if he has heard it already"


CHANGES = 'change changed changes different edit edited modified touched new diff agent risk risky danger dangerous safe careful break merge ship problem worry look review explain summary uncommitted commit tree gnarly dodgy scary explode'


# What the brain is told of these owners, which have no standing words for it. Each step is one the owner takes as it stands,
# and none of them sends, deletes or starts anything.
BRIEFS = dict(
    hub=Brief('The pull request in front: reads what it changes, what is risky in it and how its tests stand.',
              (dict(do='hub', act='review'), 'What is this, what is new or different here, can it go in, would it break something'),
              (dict(do='hub', act='review', jump=True), 'Take me to the risky place, find me the bit to worry about'),
              fields='"n" only if he said a number. "Where is it" is jump as well. It reads the whole change itself, says it in three sentences and gives no order to merge: neither think, page nor scrolling is needed.',
              isnt='what is new in the repository (news), or the build (why, checks).', front=lambda host, window: pull(host, window) and 'now', words=CHANGES, holds=jumps),
    review=Brief('What was changed in the project of this editor or terminal and is not committed yet, read from Git.',
                 (dict(do='review', act='brief'), 'What did I or the agent touch here, sum up the edits, is it safe'),
                 (dict(do='review', act='brief', jump=True), 'Take me to the risky place in it, get me to the bit to worry about'),
                 fields='"Where is it" is jump as well. It says it in three sentences: change, where to look, tests. The window shows only the new text, so never answer from that. "what":"branch" or "commit" only if he said so.',
                 isnt='what the code does (page), or going through every change one by one (start).', front=lambda host, window: bool(CODE.fullmatch(str(getattr(window, 'app', '') or ''))), least=1, words=CHANGES, holds=jumps),
    hello=Brief('What this assistant itself can do.', (dict(do='hello', act='ideas'), 'What are you able to do, how do I use you'),
                isnt='what some other program or page can do.', words='capable features abilities commands ideas help'),
    narrate=Brief('Says its last answer once more.', (dict(do='narrate', act='again', aloud=True), 'Pardon, once more, I did not hear that'),
                  isnt='something from a video or a call.', words='repeat again pardon missed answer said'),
    meter=Brief('What its thinking has cost.', (dict(do='meter', act='cost'), 'How much was the last request'), (dict(do='meter', act='used'), 'How much have I used today'),
                isnt='prices on a page, or what other programs use.', words='cost price tokens usage spent budget credits bill request task'),
    barsize=Brief("The size of the assistant's own bar and text.", (dict(do='barsize', size='bigger'), 'Your text is too small'), (dict(do='barsize', size='smaller'), 'Make your bar smaller'),
                  isnt='the text on a page or in Windows.', words='bar bigger smaller larger tiny enlarge shrink size terppilot font'),
    webstate=Brief('Whether the page in front is broken or its site does not answer.', (dict(do='page state', ask='down'), 'Is this site dead, or is it me'),
                   isnt='what the page says.', front=lambda host, window: hasattr(window, 'tap'), words='offline broken loading load reach unreachable error website site page internet'),
    unhurried=Brief('How long the assistant waits before it answers.', (dict(do='patience', to='longer'), 'Give me more time, you cut me off'), (dict(do='patience', to='usual'), 'You can answer as fast as before'),
                    isnt='a timer or a wait in another program.', words='wait pause interrupt cutting patience slower speaking talking finish time longer'),
)
