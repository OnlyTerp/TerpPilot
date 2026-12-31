"""Notes of a call: "take notes on this call", and then "what did they just say", "what did we decide", "who promised what", "recap the call".

It begins only when he says so, and the bar shows it all the time; one click there ends it. What the PC plays (listen.py) and his own microphone are turned into words on this PC.
No sound is kept, and the words stay on this PC: in data/addons-data/callnotes, for as long as the call logs. Only when he asks for the call written up by his model, or for a mail of it, do they go there.
What the others say is never an order. Who took on what, and who is who, is found out by minutes.py; voiceprint.py tells the voices apart.
While he is muted in the call, or talks to TerpPilot, his words are not part of the call and are left out.
"""
import collections
import datetime as dt
import difflib
import json
import os
import re
import subprocess
import sys
import threading
import time
from urllib.parse import quote

import numpy as np

import ears
import hearsay
import listen
import mailweb
import minutes
import page
import parts
import pc
import reflex
import silent
import tongue
import voiceprint
import undo
import words
from pc import Declined, Trouble
from privacy import Sure

GAP, OVER, LONGEST = 7, 24, 14              # frames of 32 ms: so long a pause parts two pieces of a voice, and ends what somebody says; and seconds after which it is read in any case
OTHER = .25                                 # two pieces next to each other that are less alike than this are certainly two people: then the first one is read at once
QUIET, MOST = 20 * 60, 4 * 3600             # it ends by itself after so much silence, and after so long in any case
GONE = 12                                   # and this long after the call is over
KEEPS = 60                                  # seconds between two saves while it runs
LATELY = 15 * 60                            # so long "that" and "my tasks" mean the call that was talked about
JUST_NOW = 2 * 60                           # and so long "that" is what he was told of it
AHEAD = 10 * 60                             # a reminder comes so long before the next call

CALL = r"(?:(?:zoom|teams|meet|google meet|discord|slack|video|sales|client|customer|team|whole|entire|last|latest) )*(?:call|meeting|huddle|one on one|stand ?up|sync|conversation|thing|chat)"
SURE_CALL = re.compile(r"\b(?:call|meeting|huddle|one on one|stand ?up)\b")          # a "thing" and a "chat" are a call only while one is talked about
THE = rf"(?:the|this|that|my|our|today's) {CALL}"
INCALL = rf"(?: (?:so far|today|now|again|then|in the end|(?:in|on|during|from|of|for|after) (?:{THE}|there|this|it|here)))*"
ON = re.compile(rf"(?:(?:i want you to |i need you to |let's |let us )?(?:(?:take|start taking|begin taking|keep|make|write|start|begin|do|get) (?:(?:some|the|me|meeting|call|good|quick) )*(?:notes|minutes|note taking)|(?:write|note|get) (?:down )?(?:what (?:they're|they are|everyone's|everybody's|we're|people are|is being|he's|she's) (?:saying|said)|everything (?:they|we|people|everyone|everybody) (?:say|says)|all (?:of )?this|what (?:they|we) say)(?: down)?|(?:transcribe|take down|record))"
                rf"(?: (?:on|of|for|during|in|from) (?:{THE}|this|this one|them|it|me|now(?: on)?|here(?: on)?|the start)| {THE}| here)*(?: (?:for me|now|from now on|from here(?: on)?|while (?:i|we) talk))*|(?:turn|switch) (?:the )?notes on|(?:turn|switch) on (?:the )?notes|(?:start|begin) (?:the )?(?:notes thing|writing (?:it|this|that|everything) down)|(?:notes|minutes) on)")
SURELY = re.compile(rf"\b(?:{CALL}|minutes|they|they're|everyone's|everybody's|everyone|we|we're)\b|\b(?:for|on|in) this(?: one)?$")
IS = re.compile(r"(?:are you|you) (?:still )?(?:taking (?:the )?notes|taking minutes|writing (?:this|it|all this) down|noting (?:this|it) down|getting (?:this|all this|all of this))|(?:is|are) (?:the )?(?:notes?|note taking|transcript|transcription)(?: still)? (?:on|running|going)")
OFF = re.compile(rf"(?:stop|end|finish|quit|kill|cut) (?:taking |writing |making |with )?(?:the |those |these |call |meeting )*(?:notes?|minutes|note taking|transcript|transcribing|transcription|writing (?:this|it|everything) down)(?: (?:on|of|for) {THE})?(?: now| there| here)?|(?:no more|enough|that's (?:it|all|enough) (?:for|with) the) notes|(?:turn|switch) (?:the )?(?:notes|note taking|transcript) off|(?:turn|switch) off (?:the )?(?:notes|note taking|transcript)|notes off|(?:you can )?stop (?:taking notes|writing|noting)(?: now)?")
PAUSE = re.compile(r"(?:pause|hold) (?:the |taking )?(?:notes|note taking|transcript)|(?:don't|do not|stop) (?:write|writing|note|noting) (?:this|that|it)(?: part| bit)? down|(?:this|that)(?: part| bit)? is off the record|(?:this is |we're |go )?off the record(?: now)?|leave (?:this|that)(?: part| bit)? out of the notes")
RESUME = re.compile(r"(?:resume|continue|go on with|carry on with|unpause|restart) (?:the )?(?:notes|note taking|transcript)|(?:we're |go )?back on the record(?: now)?|(?:you can )?(?:write|note) (?:this |it )?down again|take notes again")
WHOM = r"(?P<who>he|she|they|you|we|i|the (?:other )?(?:guy|woman|man|lady|girl|person|boss|client|customer|group|team|others)|that (?:guy|woman|man|person)|someone|somebody|[a-z][\w'-]+)"
LATE = r"(?:just now|right now|there|again|just|(?:in )?the last (?:few |couple of |thirty |ten |twenty )?(?:seconds?|bit|minute))"
JUST = re.compile(rf"(?:what(?:'d| did) {WHOM}(?: just)? say(?: {LATE})*|what (?:was|is) (?:that|it)(?: last (?:bit|part|thing))?(?: (?:again|they said|he said|she said|just now))*|what (?:they|he|she) (?:just )?said|what(?:'s| was| is) the last (?:thing|bit|part|sentence)(?: (?:they|he|she|somebody) said)?|what (?:got|was|has been) (?:just )?said(?: {LATE}| in {LATE})*|(?:repeat|replay|say) (?:that|(?:the |that )?last (?:bit|part|sentence|thing)|what (?:they|he|she) (?:just )?said)(?: again)?|(?:tell|give|read) me (?:that|the last (?:bit|part|sentence|thing))(?: again)?|come again)")
LOST = re.compile(r"(?:(?:sorry|wait|oh|i) )*(?:missed (?:it|that|the (?:last (?:bit|part)|end))|didn't (?:catch|get|hear) (?:it|that|any of that|the last (?:bit|part)|him|her|them)|wasn't listening|zoned out|spaced out|got distracted)(?: (?:sorry|there|for a (?:second|moment|sec)))*")
ABOUT = re.compile(rf"what(?:'d| did| was| has| have| did we| came)?(?: {WHOM})?(?: just)? (?:say|said|saying|tell|mention(?:ed)?|think|thought|want|agree|agreed|decide|decided|land|landed|settle|settled|end up|come up|came up|up)(?: us)?(?: with| on| been)? (?:about|on|for|regarding|with)(?: with)? (?P<what>.{{3,60}}?){INCALL}|(?:did|has) (?:anyone|anybody|someone|he|she|they|we) (?:say|said|mention|mentioned|talk|talked|bring up)(?: (?:anything|something))?(?: about)? (?P<what2>.{{3,60}}?){INCALL}|(?:is there |was there )?(?:anything|something) (?:on|about|said about) (?P<what4>.{{3,40}}?){INCALL}|what (?:was|is|were) (?:the|that|our) (?P<what3>(?:\w+ ){{0,3}}?(?:number|price|date|deadline|amount|budget|name|figure|day|time))(?: again)?(?: (?:they|he|she|we) (?:said|mentioned|agreed on))?")
DECIDED = re.compile(rf"(?:what(?:'s| is| has| was| were| did| have)?(?: we| they| been| the| the (?:group|team|others))?(?: just| all| actually| finally)* (?:decide|decided|agree|agreed|agree on|agreed on|agree to|settle on|settled on|land on|landed on|decisions?|outcome|(?:final|big) (?:call|decision|word)|bottom line|conclusion)|(?:(?:read|tell|give|show)(?: me)?|gimme) (?:the|our) (?:decisions?|outcome)|where did (?:we|they) (?:end up|land)|did (?:we|they) (?:actually |even )?(?:decide|agree)(?: on)?(?: (?:anything|something))?(?: or .*)?)(?: on (?:this|that))?{INCALL}")
ACTIONS = r"(?:action items?|action points?|next steps|to-?dos?|to dos?|follow[- ]?ups?|promises|commitments)"
DID_WHAT = r"(?:promised|promise|doing|does|said (?:they|he|she)(?:'d| would) do|took(?: on)?|has to do|agreed to do|on the hook for|committed to|signed up for|owns|supposed to do|on)"
TASKS = re.compile(rf"(?:(?:list|tell me|read me|give me|show me) )?who(?:'s| is| was)? {DID_WHAT} what(?: (?:now|again|by when|until when))*{INCALL}|who (?:has|have) to do what(?: by when)?{INCALL}|(?:which people|who) (?:got|has|have|took) (?:the )?(?:tasks|{ACTIONS}){INCALL}|(?:what(?:'s| is| are| were)|read me|tell me|give me|show me|list) (?:all )?(?:the|our) (?:{ACTIONS}|tasks){INCALL}|what (?:does everyone|does everybody|do we all) have to do{INCALL}")
OWN = re.compile(rf"(?:tell me |remind me )?what (?:did i|have i|do i|am i|i)(?: just| actually| even)* (?:promised?|sign(?:ed)? up for|commit(?:ted)? to|agreed? to(?: do)?|say i(?:'d| would) do|said i(?:'d| would) do|have to do|need to do|gotta do|got to do|owe (?:them|people|everyone|the others)|doing|on the hook for|supposed to (?:do|be doing)|take on|taken on|took on|get myself into)(?: (?:next|by when|after (?:this|the call|that))|{INCALL[4:-2]})*|what(?:'s| is) (?:on me|on my plate|my part|my job|mine)(?: (?:now|here|again))*{INCALL}|(?:what(?:'s| is| are| were)|read me|tell me|give me|list) (?:my (?:{ACTIONS}|(?:tasks|stuff|things) (?:from|of|in|for) {THE}|part)|mine)(?: again)?{INCALL}|my (?:part|{ACTIONS}|(?:tasks|stuff) (?:from|of|in|for) {THE})")
HIS = re.compile(rf"(?:tell me )?what(?:'s| (?:did|does|is|has))? (?P<who>[a-z][\w'-]+)(?: just)? (?:promised?|say (?:he|she|they)(?:'d| would|'ll| will| was going to) do|have to do|need to do|take on|taken on|took on|owe (?:me|us)|doing|on the hook for|sign(?:ed)? up for|commit(?:ted)? to|agreed? to(?: do)?|supposed to do)(?: (?:by when)|{INCALL[4:-2]})*|did (?P<who2>[a-z][\w'-]+) (?:promise|sign up for|commit to|take on|agree to) (?:anything|something){INCALL}|(?:what(?:'s| is| was) )?(?P<who3>[a-z][\w-]+)'s (?:part|{ACTIONS}|tasks|job)(?: again)?{INCALL}")
JOB = r"(?:doing|do|sending|send|taking(?: care of)?|take(?: care of)?|handling|handle|writing|write|making|make|fixing|fix|calling|call|checking|check|responsible for|working on|booking|book|paying|pay|picking up|bringing|bring|on the hook for)"
WHO_DOES = re.compile(rf"who(?:(?:'s| is| was| said (?:he|she|they)(?:'d| would|'ll| will))(?: going to| gonna)? {JOB}| (?:promised|offered|agreed|wanted|has) to(?: {JOB})?| took(?: on)?) (?P<what>.{{3,50}})")
BY_WHEN = re.compile(r"(?:(?:and )?(?:by )?when(?:'s| is| was| do i need) (?:that|it|this)(?: one)?(?: due| for| supposed to be done)?(?: again)?|by when(?: again)?|until when|what(?:'s| is| was) the (?:deadline|due date)(?: (?:for|on|of) (?:that|it|this))?|when(?:'s| is| was) (?:the |my )?(?P<what>.{3,40}) due)")
WHO = re.compile(r"who(?:'s| is| was)(?: that)? (?:talking|speaking|that|this)(?: (?:right now|now|just now|again))?|who(?: just)? said that|who was that(?: talking| speaking)?")
VOICED = r"(?:one|person|guy|woman|man|voice|speaker)"
NAMED = r"(?P<name>(?-i:[A-Z\u00c0-\u00de])[\w'-]+)"
CALLED = re.compile(rf"(?i)(?:(?:that|this)(?:'s| is| was)|(?:the|that) (?:last )?{VOICED}(?: (?:that|who)(?:'s| is| was)?)?(?: just)?(?: (?:talking|talked|speaking|spoke|now|just now|right now|said that))*(?:'s| is| was)|(?:voice|speaker) (?P<n>\d+) is)(?: just| actually)? {NAMED}(?:,? not (?:(?P<other>(?-i:[A-Z\u00c0-\u00de])[\w'-]+)|(?:me|him|her|the) ?(?:[a-z]+ ?){0,3}))?(?:,? (?:talking|speaking|by the way|just now|now|actually|who (?:spoke|was talking|said that)))*|(?:tag|name|call|save|remember) (?:that|this|the last) (?:person|guy|woman|man|voice|speaker) (?:as |is )?(?P<name2>(?-i:[A-Z\u00c0-\u00de])[\w'-]+)|(?:(?:note|remember|keep in mind) that )?(?P<name3>(?-i:[A-Z\u00c0-\u00de])[\w'-]+) (?:was|is) (?:the one|who was)(?: (?:who )?(?:was )?(?:talking|speaking|talked|spoke))(?: (?:just now|now|there))?")
WHOLE = r"(?:recap|summary|rundown|overview|(?:short|quick) version|gist|highlights|key points|main points|tl ?dr)"
RECAP = re.compile(rf"(?:(?:can i (?:get|have)|give me|gimme|i need|let me have|read me|tell me|show me|do|make|just)(?: me)? )?(?:a |the |an )?(?:quick |short |brief )?{WHOLE}(?: (?:of|on|from|for) (?:{THE}|the notes|what we said|this|it))|(?:recap|sum up|summari[sz]e|sum|run (?:(?:me|us) )?through|walk me through|go over) (?:{THE}|the notes|what (?:we|they) (?:said|talked about))(?: up)?(?: (?:for me|so far|quickly|real quick|again))*|(?:give me |quick )?(?:a )?(?:quick )?recap(?: so far| please)?|what (?:did we (?:talk|speak) about|was {THE} about|happened (?:in|on) {THE}|came out of {THE})(?: so far| today)?|how far (?:are|have) (?:we|they)(?: got(?:ten)?)?")
AWAY = r"(?:while i was (?:away|gone|out|in the bathroom|on the phone|making coffee|muted)|(?:while|when|since) i (?:stepped (?:out|away)|was (?:away|gone|out)|left|went (?:out|away)))"
MISSED = re.compile(rf"(?:what(?:'d| did| have) i miss(?:ed)?|what (?:happened|went down)|(?:did )?(?:anything|something) (?:big |important |new )?(?:happen|come up)(?:ed)?|catch me up|bring me up to speed|fill me in)(?: (?:just now|(?:in|on) {THE}|so far))*(?: (?:in|for|{AWAY}|i was (?:away|gone|out)|i stepped (?:out|away))(?: for)?)*(?: (?:the last |about |like )*(?P<span>.+?(?:minutes?|seconds?)))?|i was (?:away|gone|out)(?: for)?(?: (?P<span2>.+?(?:minutes?|seconds?)))? what did i miss")
MODELS = r"(?:my (?:own )?(?:ai )?(?:model|brain|ai|llm)|your (?:model|brain|ai)|the (?:model|ai|brain|big model|llm)|claude|chat ?gpt|gpt|gemini)"
WRITES = r"(?:write[- ]?up|write|draft|sum up|summari[sz]e|recap|go over|handle|do|make|polish|clean up)"
MODEL = re.compile(rf"(?:have|let|ask|get|make|tell) {MODELS} (?:to )?{WRITES}(?: up)? (?:(?:a |the )?(?:proper |full |call |meeting )*(?:write[- ]?up|summary|recap)(?: (?:of|on|from|for) (?:{THE}|it))?|{THE}|the notes|it|this|that)(?: up)?|(?:write up|sum up|summari[sz]e|recap|polish|clean up) (?:{THE}|the notes|it|that|this)(?: up)? (?:with|using|by) {MODELS}|(?:send|give|hand|pass|run) (?:{THE}|this|that|it|the notes) (?:over )?(?:to|through|by) {MODELS}(?: (?:and|to) (?:have it |let it |get it )?{WRITES}(?: (?:it|this|that|{THE}|(?:a|the) (?:summary|recap|write[- ]?up)))?(?: up)?)|(?:do |write )?(?:a |the )?(?:proper|full|better|longer) (?:recap|summary|write[- ]?up)(?: (?:of|on) (?:{THE}|it|that))?(?: (?:with|by) {MODELS})?|with {MODELS}(?: then)?")
ONTO = r"(?:to|on|onto|in|into) (?:my|the)(?: to[ -]?dos?| task| tasks)?(?: list| to[ -]?dos?| tasks)"
MY = r"(?:my (?:tasks|to-?dos|to dos|action items?|part|promises|next steps|stuff|things|bits)|mine|what i (?:promised|have to do|said i'd do|signed up for|took on))"
LIST = re.compile(rf"(?:put|dump|add|stick|save|write|throw|get|copy|move)(?: down)? (?P<what>(?:all )?(?:of )?(?:{MY}|those|them|these|that|it|this|(?:the |my )(?:tasks|action items|next steps))(?: (?:from|of|in) {THE})?) {ONTO}(?: (?:please|too|as well))*|(?:make|write|give me) (?:me )?a list (?:of|with) (?P<what2>{MY})(?: (?:from|of|in) {THE})?")
ONLY = re.compile(r"(?:(?:no|nope|not (?:that|that one|all|all of them|those)|wait|just|only|sorry|i mean|i meant)[ ,]+)+(?P<what>(?:the )?.{3,40}?)(?: (?:one|thing|task|bit))?")
ALL = r"(?:them|everyone|everybody|the team|the group|all|the others|the client|the customer)"
MAIL = re.compile(rf"(?:draft|write|write up|make|prepare|start|do|compose|put together|whip up)(?: up)?(?: me| us)? (?:a|an|the|that|my) (?:(?:quick|short|call|meeting|mail|email|e-?mail) )*(?:follow[- ]?up|recap|summary|minutes)(?:[- ](?:mail|email|e-?mail|message|note))?(?: draft)?(?: (?:to|for) (?:{ALL}|[a-z][\w'-]+))?(?: (?:about|of|on|from|for|with) (?:{THE}|it|this|that|what we .{{4,30}}))?(?P<no>,? (?:but )?(?:don't|do not) send (?:it|that|anything)(?: yet)?)?(?: for (?:now|me))?|"
                  rf"(?:draft|write|prepare|start)(?: up)? (?:(?:{ALL}|(?!me\b|my\b|a\b|the\b)[a-z][\w'-]+) )?(?:a|an) (?:quick |short )?(?:mail|email|e-?mail)(?: to (?:{ALL}|[a-z][\w'-]+))? (?:with|about|of|on) (?:what (?:we|everyone|everybody) (?:just )?(?:agreed|decided|said|talked about|promised)(?: on)?|the (?:tasks|decisions|action items|next steps|notes)(?: from {THE})?|{THE}|who does what)(?: and (?:but )?(?:don't|do not) send (?:it|that)(?: yet)?| (?:but )?(?:don't|do not) send (?:it|that|anything)(?: yet)?)?")
NEXT = r"(?:(?:the|my|our|that) )?next (?:zoom |teams |video )?(?:call|meeting|one|stand ?up|sync|time)(?: (?:starts|begins|with (?:them|him|her)))?"
SOON = rf"(?:right |just |shortly )?(?:before|at the start of|when i(?:'m| am) in|for|in|ahead of) {NEXT}|(?:right |just )?before (?:we|i) (?:meet|talk|speak)(?: (?:to|with) (?:them|him|her))?(?: again| next)?"
BEFORE = re.compile(rf"(?:remind me|ping me|nudge me|poke me|tell me|let me know)(?: again)?(?: (?:of|about|to))?(?: (?P<what>.{{2,80}}?))? (?:{SOON})|(?:{SOON}) remind me(?: again)? (?:of |about |to )?(?P<what2>.{{2,80}})|(?:bring|flag|make sure i see|show me|keep) (?P<what3>that|this|it)(?: up| for me| again)* (?:{SOON})")
OPEN = re.compile(rf"(?:open|show(?: me)?|pull up|let me (?:see|read)) (?:the |my )?(?:(?:call|meeting) (?:notes|minutes|transcript)|(?:notes|minutes|transcript) (?:of|from|for|on) {THE}|transcript)")
DELETE = re.compile(rf"(?:delete|erase|throw away|get rid of|trash|remove|forget) (?:the |my |all )*(?:(?:call|meeting) (?:notes|transcript)|(?:notes|minutes|transcript) (?:of|from|for|on) (?:{THE}|today|it))")
STILL = re.compile(rf"(?:what(?:'s| is| was)|(?:are|were) there(?: any)?|any)(?: still)? (?:open(?: questions?)?|unanswered(?: questions?)?|left open|not (?:decided|settled)(?: yet)?|unresolved)(?: still)?{INCALL}")
BACK = re.compile(rf" (?:last time|in (?:the|our) (?:last|previous) {CALL}|in the {CALL} before|(?:in|on|from) yesterday's {CALL}|yesterday)$")
# What people say around it: "stop the notes, we're basically done", "ok put me on mute, quick"
AROUND = re.compile(r"(?i)(?:(?:ok(?:ay)?|so|hey|hi|uh+|um+|er|well|and|oh|yo|alright|right|quick(?:ly)?|wait|please|sorry|thanks|thank you|yeah|yep|yes|no|now|cool|great|just|then|go(?: ahead)?|actually|real quick|for now|got it|anyway|also|dude|man|bro)\b[\s,.!?]*)+|"
                    r"(?:(?:and|because|cause|since|so|ok|okay|yeah|well|oh|sorry) )*(?:(?:go )?back to normal|i(?:'m|'ve|'ll|'d)?|we(?:'re|'ve|'ll)?|my|it(?:'s)?|there(?:'s)?|nobody|too much|the call(?:'s)?|this call(?:'s)?|someone(?:'s)?|somebody(?:'s)?|he(?:'s)?|she(?:'s)?|they(?:'re)?|just|only|like|but|be honest|real(?:ly)?|quick|for (?:a|now|me)|not (?:sending|send|sent|yet)|(?:please )?(?:don't|do not) (?:send|forget|let me forget)|remember that|heads up|just so you know|the important|bottom line|you know|in there|or something|that(?:'s)? (?:enough|it|all)\b|did (?:they|we)\b|what is it|what was it|i think|do you|be |before (?:i|we|they|it)|did (?:he|she|anyone|anybody|someone|somebody)|by when|bullet points|use the notes|(?:i )?dropped|capture this|be honest|someone|somebody|my \w+ (?:is|are)|the (?:full|usual|short|dog|kids?|baby)|short|anything big|short summary|for the record)\b[^,.!?]*")

# Behind an order these take it back or put it off: "leave the call, no wait", "unmute me, but only when she asks", "end it, he said"
BACKS = re.compile(r"(?i)\b(?:no|nope|nah|not|never|\w+n't|do not|cannot|wait|only|later|until|till|when|if|unless|before|after|once|kidding|joking|wish|said|(?<!to )says?|told|asked|asks|maybe|might|instead|actually|first|(?<!jump )in|at|could|would|should|(?<!\bi )wants?|think|hope|tomorrow|tonight|forget|cancel|stop|undo|hold)\b")
TAKEN = re.compile(r"(?i)\b(?:no|nope|nah|not yet|never ?mind|wait|(?:just )?(?:kidding|joking)|forget it|cancel|undo|hold (?:on|off)|scratch that|maybe|instead|said|told)\b")          # and these also something that does no harm
UNSENT = re.compile(r"(?i)(?:(?:and|but|please) )*(?:(?:don't|do not) (?:send|forget|let me forget)|not (?:sending|send))\b(?: (?:it|that|this|anything|them))?(?: (?:yet|please|now))*")

# What is said of a call and of a hundred other things as well. Then the planner decides, which knows that there are notes, see around()
LOOSE = dict(
    decided=re.compile(r"\b(?:word|bottom line|conclusion|outcome|big|final)\b"), own=re.compile(r"\b(?:doing|plate|job|mine|part|on me|supposed|stuff|things)\b"), open=re.compile(r"\b(?:open|left)\b(?! questions?)"), recap=re.compile(r"\b(?:of|on|from|for) (?:this|it)\b"),
    missed=re.compile(r"(?:what happened|(?:did )?(?:anything|something) .*|fill me in)"))
UP = re.compile(r"\b(?:write[- ]?up|(?:write|sum) (?:it|this|that) up|sum up|summari[sz]e|recap|summary|notes)\b")
POST = re.compile(r"\b(?:follow[- ]?up|minutes|notes|recap (?:mail|email|message)|summary (?:mail|email|message)|agreed|decided|promised|talked about|we said|tasks|decisions|action items|next steps|who does what)\b")


HARMLESS = {"on", "mail", "just", "decided", "tasks", "due", "about", "recap", "open", "who"}
NAMELY = re.compile(r"\b(?:notes?|minutes|transcri\w+|writ(?:e|ing) (?:\w+ )?down|record\w*)\b", re.I)
ORDERS = dict(on=NAMELY, model=re.compile(rf"(?i)\b{MODELS}\b|\bwrite[- ]?up\b"), mail=re.compile(r"(?i)\b(?:e?-?mail|follow[- ]?up|message)\b"), list=re.compile(r"(?i)\blist\b|\bto-?dos?\b"))
THEM = {"he", "she", "they", "you", "we", "someone", "somebody"}
NOBODY = THEM | {"i", "me", "my", "it", "that", "this", "the", "everyone", "everybody", "who", "what", "client", "customer", "page", "video", "article", "codex", "claude", "hermes", "terp", "weather"}

VOICE = lambda n: f"voice {n}" if n > 0 else "somebody"


class Mic(listen.Tap):
    """His microphone, the one that Windows gives to call programs. It is open only while the notes run."""

    def __init__(self):
        import comtypes
        from ctypes import POINTER, cast
        from pycaw.api.audioclient import IAudioClient
        from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
        from pycaw.constants import CLSID_MMDeviceEnumerator
        comtypes.CoInitializeEx(0)
        device = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, comtypes.CLSCTX_INPROC_SERVER).GetDefaultAudioEndpoint(1, 2)
        self.begin(cast(device.Activate(IAudioClient._iid_, comtypes.CLSCTX_ALL, None), POINTER(IAudioClient)), 0)


class Track:
    """One side of the call: from sound to what is said without a long pause, and in it the pieces between the short ones, each with its place among the voices. hears(frame): is that a voice."""

    def __init__(self, hears, place=None):
        self.hears, self.place, self.rest, self.at = hears, place, np.zeros(0, np.float32), None
        self.front, self.bit, self.quiet, self.loud = collections.deque(maxlen=9), [], 0, 0.0
        self.turn, self.bits, self.since, self.end, self.out = [], [], 0.0, 0.0, []

    def feed(self, x, now):
        """now: when the last of it was heard. Gives [(since, until, sound, [(where a piece begins in it, how long its voice is, place)])] of what is complete."""
        self.rest = np.concatenate((self.rest, x))
        first = now - len(self.rest) / ears.RATE
        n = len(self.rest) // ears.FRAME
        for i in range(n):
            self.frame(self.rest[i * ears.FRAME:(i + 1) * ears.FRAME], first + i * ears.FRAME / ears.RATE)
        self.rest = self.rest[n * ears.FRAME:]
        out, self.out = self.out, []
        return out

    def frame(self, x, at):
        top = float(np.abs(x).max())
        self.loud = max(top, .997 * self.loud)
        voice = top > listen.SILENT and self.hears(x * (.5 / self.loud)) > .45
        if not self.bit:
            self.front.append(x)
            if voice:
                self.bit, self.begun, self.quiet = list(self.front), at - (len(self.front) - 1) * ears.FRAME / ears.RATE, 0
                self.front.clear()
            elif self.turn and at - self.end > OVER * ears.FRAME / ears.RATE:
                self.close()
            return
        self.bit.append(x)
        self.quiet = 0 if voice else self.quiet + 1
        if self.quiet >= GAP or len(self.bit) * ears.FRAME > LONGEST * ears.RATE:
            self.piece(at)

    def piece(self, at):
        sound, self.bit = np.concatenate(self.bit), []
        voiced = sound[:len(sound) - max(0, self.quiet - 2) * ears.FRAME]
        self.front.extend(np.split(sound[-3 * ears.FRAME:], 3) if self.quiet >= 3 else [])
        place = self.place(voiced) if self.place else None
        before = next((p for _, _, p in reversed(self.bits) if p is not None), None)
        long = sum(map(len, self.turn))
        if self.turn and (place is not None and before is not None and float(place @ before) < OTHER or long + len(voiced) > LONGEST * ears.RATE):
            self.close()
            long = 0
        if not self.turn:
            self.since = self.begun
        self.bits.append((long / ears.RATE, len(voiced) / ears.RATE, place))
        self.turn.append(sound if self.quiet else voiced)
        self.end, self.quiet = at, 0

    def close(self):
        if self.bit:
            self.piece(self.begun + len(self.bit) * ears.FRAME / ears.RATE)
        if self.turn:
            self.out.append((self.since, self.end, np.concatenate(self.turn), self.bits))
        self.turn, self.bits = [], []


def alike(a, b):
    """How much of the shorter one is in the other, word by word."""
    a, b = words.clean(a), words.clean(b)
    if not a or not b:
        return 0.0
    same = sum(m.size for m in difflib.SequenceMatcher(None, a, b, False).get_matching_blocks())
    return same / min(len(a), len(b))


class Take:
    """One call: what was said, line by line, and what is known about who said it."""

    def __init__(self, app="", at=None, hears=None, place=None):
        self.at, self.app, self.until, self.raw, self.given, self.mine, self.shown = at or time.time(), app, None, [], {}, "", []         # given: {a moment: the name of who spoke then}; shown: whom the call program shows
        self.place, self.written, self.lock = place, None, threading.RLock()
        self.sides = {n: Track(hears() if hears else lambda x: 1.0, place if n == "pc" else None) for n in ("pc", "mic")}
        self.known = None                       # (how many lines, what came of them): worked out once

    # ---- hearing
    def feed(self, side, x, now, read):
        """Sound of one side. read(sound) gives its words, each with when it was said: [(second, word)]."""
        for got in self.sides[side].feed(x, now):
            self.heard(side, *got, read)

    def over(self, read):
        """What is being said right now counts as it is."""
        for side, track in self.sides.items():
            track.close()
            done, track.out = track.out, []
            for got in done:
                self.heard(side, *got, read)

    def heard(self, side, since, until, sound, bits, read):
        """One line for each piece between two pauses: two people can talk without a longer one between them."""
        said = read(sound)
        if not said:
            return
        if side == "mic":
            return self.put([dict(at=since, end=until, v=0, text=" ".join(w for _, w in said))])
        rows = [[] for _ in bits]
        for at, word in said:
            rows[max((n for n, b in enumerate(bits) if b[0] <= at + .05), default=0)].append(word)
        self.put([dict(at=since + a, end=min(until, since + a + long), v=-1, text=" ".join(some), place=place, long=long) for (a, long, place), some in zip(bits, rows) if some])

    def put(self, rows):
        with self.lock:
            self.raw += rows
            self.raw.sort(key=lambda x: x["at"])
            self.known = None

    # ---- what is known
    def sort(self):
        """Whose voice each piece is, from all that has been said by now."""
        with self.lock:
            some = [x for x in self.raw if x.get("long")]
            if some and self.place:
                for x, v in zip(some, voiceprint.tell_apart([x["place"] for x in some], [x["long"] for x in some], max(0, len(self.shown) - 1))):
                    x["v"] = v

    def lines(self):
        """In the order in which it was said. What his microphone took up from the loudspeaker is there once only, and one voice after itself is one line."""
        self.sort()
        with self.lock:
            raw, out = [{k: v for k, v in x.items() if k != "place"} for x in self.raw], []
        others = [x for x in raw if x["v"]]
        for x in raw:
            if not x["v"] and len(words.clean(x["text"])) > 1 and alike(x["text"], " ".join(y["text"] for y in others if abs(y["at"] - x["at"]) < 6 + x["end"] - x["at"])) > .8:
                continue
            out.append(x)
        # a word or two that are too short to tell are most likely of whoever goes on without a pause
        for a, b, c in zip([None, *out], out, [*out[1:], None]):
            if b["v"] < 0 and self.place:
                near = ([(b["at"] - a["end"], a["v"])] if a and a["v"] > 0 else []) + ([(c["at"] - b["end"], c["v"])] if c and c["v"] > 0 else [])
                if len(near) == 2 and near[0][1] == near[1][1] and max(near)[0] < .7 or len(near) == 1 and near[0][0] < .3 and not minutes.pieces(b["text"])[-1].endswith((".", "?", "!")):
                    b["v"] = near[0][1]
        joined = []
        for x in out:
            last = joined[-1] if joined else None
            if last and last["v"] == x["v"] and (x["v"] >= 0 or not self.place and x["at"] - last["end"] < .4) and x["at"] - last["end"] < 1.6 and len(last["text"]) < 500:
                last.update(end=x["end"], text=last["text"] + " " + x["text"])
            else:
                joined.append(x)
        return joined

    def look(self):
        """(lines, names, what came of it), as far as it is known now."""
        with self.lock:
            if self.known and self.known[0] == len(self.raw):
                return self.known[1]
            many = len(self.raw)
        lines = self.lines()
        given = {}
        for at, name in self.given.items():     # he named whoever spoke at that moment
            if x := next((x for x in lines if x["v"] and x["at"] - .1 <= at <= x["end"] + .1), None):
                if x["v"] < 0:                  # too short to be known again, but he said who it was
                    x["v"] = max((y["v"] for y in lines), default=0) + 1
                given[x["v"]] = name
        names = minutes.who_is(lines, given, self.mine, [x.split()[0] for x in self.shown])
        got = lines, names, minutes.book(lines, names)
        with self.lock:
            if many == len(self.raw):
                self.known = many, got
        return got

    def whose(self, v, names):
        return "You" if v == 0 else names.get(v) or VOICE(v)

    def kept(self):
        """For the file: the lines as they are read, because how the voices sounded is not written down."""
        lines = self.lines()
        with self.lock:
            return dict(at=self.at, until=self.until, app=self.app, mine=self.mine, shown=self.shown, given=[[k, x] for k, x in self.given.items()], lines=[{k: v for k, v in x.items() if k in ("at", "end", "v", "text")} for x in lines],
                        written=self.written if self.written and self.written["many"] == len(self.raw) else None)

    @staticmethod
    def of(d):
        t = Take(str(d.get("app") or ""), float(d["at"]))
        t.raw = [dict(at=float(x["at"]), end=float(x["end"]), v=int(x["v"]), text=str(x["text"])) for x in d["lines"]]
        t.shown = [str(x) for x in d.get("shown") or []]
        t.until, t.mine, t.given, t.written = d.get("until"), str(d.get("mine") or ""), {float(k): str(x) for k, x in d.get("given") or []}, d.get("written")
        if t.written:
            t.written["many"] = len(t.raw)
        return t


class Callnotes:
    DO, PAGE, WHOLE = {"callnotes"}, {"callnotes", "draw bar"}, True           # WHOLE: with the commas, to tell what he wants from what he says around it
    PROMPT = '{"do":"callnotes","act":"on"}  notes of his call, only if he asks; or pause, resume, off, just, decided, tasks, recap'

    def __init__(self, host):
        self.host, self.home, self.lock = host, host.data / "addons-data" / "callnotes", threading.RLock()
        self.take, self.last, self.used, self.shut = None, None, 0.0, threading.Event()          # take: the call that is being written down; last: the one talked about; used: when that was
        self.told_of, self.paused, self.spoken = [], False, collections.deque(maxlen=12)          # told_of: the tasks he heard last; spoken: what he and TerpPilot said to each other
        self.mic, self.part, self.waits = "", None, None
        self.thread = self.getting = None
        threading.Thread(target=self.tidy, daemon=True).start()

    on = property(lambda self: self.take is not None)

    # ---- his words ------------------------------------------------------------
    def quick(self, text, window):
        if len(text) > 200:
            return None
        said = str(getattr(self.host, "asked", "") or "").replace("\u2019", "'") or text
        for t in (some := said_plainly(text)) + [x for x in said_plainly(text, True) if x not in some]:
            if (step := self.meant(t)) and (t in some or step["act"] in HARMLESS):
                if step.get("about"):
                    step["about"] = re.sub(r"^(?:on|of|about) ", "", first(step["about"], said))
                return step
        return self.twice(text)

    def twice(self, text):
        """The same thing asked in two ways: "what do I have to do after this, be honest, what's on me"."""
        steps = [self.meant(TRAIL.sub("", LEAD.sub("", bare(x)))) for x in CLAUSES.split(text) if x and not AROUND.fullmatch(x.strip())]
        if len(steps) > 1 and all(steps) and len({x["act"] for x in steps}) == 1 and steps[0]["act"] in HARMLESS and not TAKEN.search(text):
            return max(steps, key=len)

    def meant(self, t):
        go = lambda act, **more: Sure(do="callnotes", act=act, **{k: v for k, v in more.items() if v})
        if self.on:
            if OFF.fullmatch(t):
                return go("off")
            if PAUSE.fullmatch(t):
                return go("pause")
            if RESUME.fullmatch(t) and self.paused:
                return go("resume")
        if IS.fullmatch(t):
            return go("is")
        if ON.fullmatch(t) and (SURELY.search(t) or self.on or self.in_call()):
            return go("on")
        if (m := BEFORE.fullmatch(t)) and (self.near() or re.search(NEXT, t) and not re.fullmatch(r"(?:of |about )?(?:that|this|it)", m["what"] or m["what2"] or m["what3"] or "that")):
            return go("before", about=m["what"] or m["what2"] or m["what3"] or "that")
        back = bool(BACK.search(t))
        t = BACK.sub("", t)
        if self.on and LOST.fullmatch(t):
            return go("just")
        if not back and not self.there():
            return go("none") if not self.saved() and re.search(rf"\b(?:{CALL})\b", t) and any(r.fullmatch(t) for r in (DECIDED, TASKS, OWN, RECAP, OPEN, MODEL)) else None
        about_call, near = bool(SURE_CALL.search(t)) or back, self.near()
        lately = near and bool(self.told_of) and time.monotonic() - self.used < JUST_NOW          # "that" is what he was told a moment ago
        sure = lambda which: (near or about_call) and (about_call or lately or not LOOSE[which].search(t))
        since = dict(back=True) if back else {}
        if (m := MODEL.fullmatch(t)) and (about_call or (lately or self.on) and UP.search(t)):          # what was said goes to that model, so nothing else may pass for it
            return go("model", **since)
        if (m := MAIL.fullmatch(t)) and (about_call or near) and POST.search(t):
            return go("mail", **since)
        if (m := LIST.fullmatch(t)) and (about_call or lately or near and re.search(MY, m["what"] or m["what2"]) and not LOOSE["own"].search(m["what"] or m["what2"]) and self.mine()):
            whole = re.search(MY, m["what"] or m["what2"])
            return go("list", which="mine" if whole else "told")
        if near and self.told_of and (m := ONLY.fullmatch(t)) and re.match(r"(?:no|nope|not|wait|just|only)", t) and self.fits(m["what"]):
            return go("list", which="only", about=m["what"])
        if DECIDED.fullmatch(t) and sure("decided"):
            return go("decided", **since)
        if OWN.fullmatch(t) and sure("own"):
            return go("tasks", who="me", **since)
        if TASKS.fullmatch(t) and (near or about_call):
            return go("tasks", **since)
        if (m := HIS.fullmatch(t)) and (who := self.name(m["who"] or m["who2"] or m["who3"])):
            return go("tasks", who=who, **since)
        if near and (m := WHO_DOES.fullmatch(t)) and self.fits(m["what"], True):
            return go("tasks", about=m["what"], **since)
        if near and (m := BY_WHEN.fullmatch(t)) and (lately or m["what"] and self.fits(m["what"], True)):
            return go("due", about=m["what"])
        if STILL.fullmatch(t) and sure("open"):
            return go("open", **since)
        if self.on and (m := MISSED.fullmatch(t)) and (about_call or m["span"] or re.search(AWAY, t) or not LOOSE["missed"].fullmatch(t)):
            return go("recap", span=m["span"] or m["span2"] or "")
        if RECAP.fullmatch(t) and sure("recap"):
            return go("recap", **since)
        if OPEN.fullmatch(t) and (near or about_call):
            return go("file", **since)
        if DELETE.fullmatch(t) and (near or about_call):
            return go("delete", **since)
        if (m := CALLED.fullmatch(self.asked(t))) and near and (self.on or m["n"]) and (who := m["name"] or m["name2"] or m["name3"]).casefold() not in minutes.NOT_NAMES | NOBODY:
            return go("name", who=who, n=m["n"], other=m["other"])
        if near and (m := ABOUT.fullmatch(t)):
            who, what = m["who"], m["what"] or m["what2"] or m["what3"] or m["what4"]
            if (not who or who in THEM or who == "i" or self.name(who) or who.startswith(("the ", "that "))) and not re.fullmatch(r"(?:it|that|this|the page|this page|here|there).*", what) and (re.search(r"\b(?:say|said|mention\w*|agreed?|decided?|settled?|landed)\b", t) or m["what3"] and lately or self.came_up(what)):
                return go("about", about=what, who="me" if who == "i" else self.name(who) if who else "")
        if self.on:
            if WHO.fullmatch(t):
                return go("who")
            if JUST.fullmatch(t) and not re.fullmatch(r"(?:what (?:is|was) (?:that|it)|(?:what|repeat|give me|tell me) .*\bi said\b.*|what did (?:i|you) .*|repeat that|tell me (?:that|it)|give me (?:that|it))", t):
                m = JUST.fullmatch(t)
                if not m["who"] or m["who"] in THEM or m["who"].startswith(("the ", "that ")) or self.name(m["who"]):
                    return go("just", who=self.name(m["who"]) if m["who"] else "")
        return None

    def asked(self, t):
        """The same words with their capitals: a name is one of those."""
        said = str(getattr(self.host, "asked", "") or "").replace("\u2019", "'")
        m = re.search(r"\W+".join(map(re.escape, re.findall(r"[\w'-]+", t))), said, re.I)
        return re.sub(r"\s+", " ", m[0]) if m else t

    def in_call(self):
        busy = getattr(self.host.addons.get("meetings"), "busy", None)
        return bool(busy and (at := busy()) and at[0] == "call")

    def there(self):
        return self.take or self.last or self.saved()

    def near(self):
        """Is the call what he most likely talks about: it is being written down, or was talked about a moment ago."""
        return bool(self.take or self.last and time.monotonic() - self.used < LATELY)

    def name(self, said):
        """The name of somebody in the call who is called that, or nothing."""
        t = self.take or self.last or None
        if not t or not said or said.casefold() in NOBODY:
            return ""
        said = said.casefold().removesuffix("'s")
        return next((n for n in self.people(t) if n.casefold() == said), "")

    @staticmethod
    def people(t):
        lines, names, got = t.look()
        return list(dict.fromkeys([*names.values(), *(x["who"] for x in got["tasks"] if x["who"]), *(x["who"] for x in got["waiting"] if x["who"])]))

    def mine(self, t=None):
        t = t or self.take or self.last
        if not t:
            return []
        lines, names, got = t.look()
        return [x for x in self.tasks(t) if minutes.mine(x, names)]

    @staticmethod
    def tasks(t):
        """His model's list, if he had it written up since the last line, else the one from here."""
        return t.written["tasks"] if t.written and t.written.get("many") == len(t.raw) else t.look()[2]["tasks"]

    def came_up(self, what):
        """Did anybody in the call speak of it?"""
        t, want = self.take or self.last, minutes.stems(what)
        return bool(t and want and any(want & minutes.stems(x["text"]) for x in list(t.raw)))

    def fits(self, said, any_=False):
        t = self.take or self.last
        want = minutes.stems(re.sub(r"^(?:the|my|just|only) | (?:one|thing|task|bit)$", "", said))
        some = self.tasks(t) if any_ and t else self.told_of
        scored = [(len(want & minutes.stems(x["what"] + " " + (x.get("about") or ""))), n) for n, x in enumerate(some)]
        best = max((s for s, _ in scored), default=0)
        return [some[n] for s, n in scored if s == best] if best else []

    # ---- doing it -------------------------------------------------------------
    def serve(self, step, window=None):
        if getattr(self.host.terppilot, "guest", None):
            raise Trouble("his calls are not for other programs")
        self.host.private()                     # what was said in a call stands in no log
        act, sure = str(step.get("act") or "on"), isinstance(step, Sure)
        do = dict(on=self.begin, off=self.finish, pause=self.hold, resume=self.go_on, just=self.just, decided=self.decided, tasks=self.who_does, due=self.due, about=self.about, recap=self.recap, open=self.unanswered,
                  who=self.speaker, name=self.call_him, list=self.onto, mail=self.mail, before=self.before, model=self.by_model, file=self.file, delete=self.delete)
        do["is"] = self.state
        if act == "none":
            return "I took no notes of that call. Say \u201ctake notes on this call\u201d at the start of the next one."
        if act not in do:
            raise Trouble(f"there is no {act!r} for call notes; there is {', '.join(do)}")
        if not sure and not getattr(step, "agreed", False) and act in ORDERS and not ORDERS[act].search(self.host.order or "") and not self.host.approve(dict(on="Take notes on this call", model="Send the words of the call to your model", mail="Open a mail with the notes of the call", list="Put tasks from the call on your list")[act]):
            raise Declined("he said no, so nothing was done")
        out = do[act](step)
        if act not in ("on", "off", "is"):
            self.used = time.monotonic()
        return out

    def which(self, step):
        """The call it is about: the one that runs, the one talked about, or the last one that was kept."""
        if step.get("back"):
            now = self.take
            t = next((t for t in map(self.read, self.saved()[::-1]) if t and (not now or t.at < now.at - 1)), None)
            if not t:
                raise Trouble("I have no notes of a call before this one")
        else:
            t = self.take or self.last or next(filter(None, map(self.read, self.saved()[::-1])), None)
        if not t:
            raise Trouble("I have no notes of a call. Say \u201ctake notes on this call\u201d first")
        if t is self.take:
            self.catch_up()
        self.last, self.used = t, time.monotonic()
        return t

    def catch_up(self):
        """He asks now: what was said up to this moment is read first, for two seconds at most."""
        if self.thread and self.thread.is_alive() and threading.current_thread() is not self.thread:
            self.flushed.clear()
            self.flush.set()
            self.flushed.wait(4)

    # ---- it runs
    def begin(self, step):
        if self.on:
            if self.paused:
                return self.go_on(step)
            return "I am already taking notes."
        part = self.host.addons.get("listen")
        if not part:
            raise Trouble("the part that hears what this PC plays, Reading out loud, is switched off in the settings")
        hears = self.host.s.ears
        if not hears.up.wait(20) or not ears.own(hears.model):
            raise Trouble("my own ears are off or could not start, and they write the notes")
        busy = getattr(self.host.addons.get("meetings"), "busy", None)
        at = busy() if busy else None
        app = at[1] if at and at[0] == "call" else ""
        place = voiceprint.model()
        with self.lock:
            t = Take(app, hears=lambda: ears.voices() or (lambda x: 1.0 if float(np.abs(x).max()) > .03 else 0.0), place=place)
            try:
                t.mine = hearsay.Hearsay.name(self)
            except Trouble:
                pass
            self.take, self.paused, self.told_of, self.mic, self.part = t, False, [], "", part
            self.flush, self.flushed = threading.Event(), threading.Event()
            part.failed = None
        end = time.monotonic() + 8
        while not part.flows and not part.failed and self.take is t and time.monotonic() < end:
            time.sleep(.02)
        if self.take is not t or not part.flows:
            self.close_take(t)
            raise Trouble("stopped" if self.take is not t and part.flows else "Windows does not let me have this PC's sound right now")
        self.thread = threading.Thread(target=self.follow, args=(t, part), daemon=True, name="callnotes")
        self.thread.start()
        self.show()
        said = "I'm taking notes" + (f" of your {app} call" if app else ", of what this PC plays. I see no call yet") + ". The words stay on this PC, and no sound is kept. Please tell the others."
        if silent.on:
            said += " Silent is on, so I hear only the others, not you."
        if not place and not self.getting:
            self.offer()
        return said

    def offer(self):
        """The small file that tells voices apart. It asks, once in the life of the program, and goes on without it."""
        def ask():
            time.sleep(1.5)
            if self.host.approve("Fetch what tells voices apart", "28 MB from huggingface.co, once. Without it my notes do not say who of the others said what"):
                try:
                    done = subprocess.run([sys.executable.replace("pythonw.exe", "python.exe"), voiceprint.__file__], capture_output=True, timeout=600, creationflags=0x08000000, env={**{k: v for k, v in os.environ.items() if k != "HF_HUB_OFFLINE"}, "HF_HUB_DISABLE_TELEMETRY": "1"})
                except (OSError, subprocess.SubprocessError):
                    done = None
                place = voiceprint.model() if done and not done.returncode else None
                if t := self.take:
                    t.place = t.sides["pc"].place = place
                self.host.push(t="note", text="I can tell the voices apart from now on" if place else "That file did not arrive, so I cannot tell the voices apart")
        self.getting = threading.Thread(target=ask, daemon=True)
        self.getting.start()

    def follow(self, t, part):
        """Beside everything else. What he says to TerpPilot always goes first."""
        ring, generation = part.ring, part.generation
        at, mic, tried, saved, looked, gone, seen, tiles = ring.n, None, 0.0, time.monotonic(), time.monotonic(), None, bool(t.app), 0.0
        why = ""
        try:
            while self.take is t and not self.shut.is_set():
                time.sleep(.05)
                now = time.monotonic()
                if silent.on and mic:
                    mic = mic.close()
                if not mic and not silent.on and now - tried > 10:
                    tried = now
                    try:
                        mic, self.mic = self.open_mic(), ""
                    except Exception as e:
                        self.mic = "I cannot open your microphone, so only the others are in the notes"
                        self.host.log("note", text=f"callnotes: {type(e).__name__}")
                if generation != part.generation:           # he had it forget the last minutes
                    generation, at = part.generation, 0
                x, n = ring.since(at)
                x, at = (x, n) if n >= at else (np.zeros(0, np.float32), n)
                his = mic.drain() if mic else np.zeros(0, np.float32)
                if self.paused:
                    x, his = x[:0], his[:0]
                stamp = time.time()
                for side, sound in (("pc", x), ("mic", his)):
                    if len(sound) or side == "pc" and self.flush.is_set():
                        t.feed(side, sound, stamp, self.reader(side))
                    elif t.sides[side].turn or t.sides[side].bit:       # a player that stopped sends nothing at all
                        t.feed(side, np.zeros(ears.FRAME, np.float32), stamp, self.reader(side))
                if self.flush.is_set():
                    self.flush.clear()
                    t.over(self.reader("pc"))
                    self.flushed.set()
                if now - saved > KEEPS:
                    saved = now
                    self.save(t)
                if now > tiles:                 # who is in it, by the names on the tiles. More may come in later
                    tiles = now + (60 if t.shown else 15)
                    self.who_is_there(t)
                if now - looked > 4:
                    looked = now
                    if on := self.in_call():
                        t.app, seen, gone = t.app or self.host.addons["meetings"].busy()[1], True, None
                    elif seen:
                        gone = gone or now
                    if gone and now - gone > GONE:
                        why = "The call is over"
                    elif time.time() - t.at > MOST:
                        why = "Four hours are over"
                    elif now - max(ring.loud, now - (time.time() - t.at)) > QUIET and (not t.raw or time.time() - t.raw[-1]["end"] > QUIET):
                        why = "Nobody has said anything for 20 minutes"
                    elif part.failed and not part.flows and not on:
                        why = "Windows does not give me this PC's sound any more"
                    if why:
                        break
        except Exception as e:                  # he must not go on believing that it writes
            self.host.log("note", text=f"callnotes: {e!r}"[:200])
            why = "Something broke on my side"
        finally:
            if mic:
                mic.close()
        if why and self.take is t:
            self.host.say(f"{why}, so I stopped taking notes. {self.close_take(t)}")

    def who_is_there(self, t):
        try:
            some = self.host.addons["meetings"].people()
        except Exception:                       # a call program that says nothing about them
            return
        if new := [x for x in some if x not in t.shown]:
            with t.lock:
                t.shown, t.known = t.shown + new, None

    def open_mic(self):
        return Drained(Mic())

    def reader(self, side):
        """The words of some sound, with when each was said. His own are looked at once more: what he said to TerpPilot, or while he was muted in the call, is not part of the call."""
        def read(sound):
            hears, until = self.host.s.ears, time.monotonic() + 3
            while hears.talking and time.monotonic() < until:
                time.sleep(.02)
            model, top = ears.own(hears.model), float(np.abs(sound).max()) if len(sound) else 0.0
            if not model or top <= listen.SILENT or len(sound) < ears.RATE // 4:
                return []
            said = heard(model, np.concatenate((sound * (.7 / top), np.zeros(ears.RATE // 5, np.float32))), self.known_names())
            if said and side == "mic" and (self.to_me(" ".join(w for _, w in said)) or self.muted()):
                return []
            return said
        return read

    def known_names(self):
        """Whom the ears may expect: those the call shows, those he named and those who were called by name."""
        t = self.take
        if not t:
            return []
        with t.lock:
            found = t.known[1][1].values() if t.known else ()
            return list(dict.fromkeys([*(x.split()[0] for x in t.shown), *t.given.values(), *([t.mine] if t.mine else []), *found]))[:14]

    def to_me(self, text):
        """Did he say that to TerpPilot, or did TerpPilot say it?"""
        if re.match(r"(?i)\W*(?:hey|hi|ok|okay)?\W*(?:terp|terppilot|terp pilot)\b", text):
            return True
        said = [getattr(self.host.s, "active", None) or "", *self.spoken, *(x.partition(": ")[2] for x in self.host.talk()[-4:])]
        return any(x and alike(text, x) > .75 for x in said)

    def muted(self):
        """What the call itself says. Unknown counts as not muted: he is told what was written down."""
        part, now = self.host.addons.get("meetings"), time.monotonic()
        if not part:
            return False
        if now - getattr(self, "asked_at", -9) > 1.5:
            self.asked_at, self.is_muted = now, False
            try:
                rows = [c.row("mic") for c in part.calls()]
                self.is_muted = bool(rows) and all(r and r[0] is False for r in rows)
            except Exception:
                pass
        return self.is_muted

    def finish(self, step=None):
        t = self.take
        if not t:
            return "I am not taking notes."
        self.catch_up()
        return "I stopped taking notes. " + self.close_take(t)

    def close_take(self, t):
        """It ends here. Gives what there is of it, in a sentence."""
        with self.lock:
            if self.take is not t:
                return ""
            self.take, self.paused = None, False
        t.until = time.time()
        if (part := self.host.addons.get("listen")) and not part.wanted():
            part.forget()
        self.show()
        if not t.raw:
            self.last = None if self.last is t else self.last
            return "I heard nobody speak, so there are none."
        self.save(t)
        self.last, self.used = t, time.monotonic()
        lines, names, got = t.look()
        n, mine, d = len(got["tasks"]), len(self.mine(t)), len(got["decided"])
        many = lambda k, one: f"{'no' if not k else 'one' if k == 1 else k} {one}{'s' * (k != 1)}"
        return f"I have {many(n, 'task')}{f', {mine} of them yours' if mine and n > 1 else ', yours' if mine else ''}, and {many(d, 'decision')}. Say \u201crecap the call\u201d to hear them."

    def hold(self, step):
        self.paused = True
        self.show()
        return "I stopped writing. Say \u201cback on the record\u201d to go on."

    def go_on(self, step):
        self.paused = False
        self.show()
        return "I'm taking notes again."

    def state(self, step):
        if not self.on:
            return "No, I am not taking notes."
        t = self.take
        return f"{'The notes are paused' if self.paused else 'Yes'}, since {time.strftime('%H:%M', time.localtime(t.at))}, {len(t.lines())} lines so far." + (f" {self.mic}." if self.mic else "") + ("" if t.place else " I cannot tell the voices of the others apart.")

    def show(self):
        t = self.take
        self.host.push(t="callnotes", text="" if not t else "Notes paused" if self.paused else "Taking notes of this call")

    def clicked(self, d):
        if d["t"] == "draw bar":
            return self.on and self.show()
        if d.get("do") == "stop" and self.on:
            self.host.push(t="note", text=self.finish())

    # ---- what he asks -------------------------------------------------------------
    def just(self, step):
        t = self.which(step)
        lines, names, _ = t.look()
        who = step.get("who")
        rows = [x for x in lines if x["v"] and (not who or names.get(x["v"]) == who)]
        if not rows:
            return f"I have heard nothing from {who} yet." if who else "I have heard nobody else yet."
        out, room = [], 60
        for x in reversed(rows[-4:]):           # the last one who spoke, and the one before if that was only a word or two
            if out and (room < 25 or rows[-1]["at"] - x["at"] > 30):
                break
            out.insert(0, x)
            room -= len(words.clean(x["text"]))
        return " ".join(f'{t.whose(x["v"], names).capitalize() if not names.get(x["v"]) else names[x["v"]]} said: \u201c{self.short(x["text"])}\u201d' for x in out)

    @staticmethod
    def short(text, most=360):
        rows = listen.sentences(text)
        while len(rows) > 1 and len(" ".join(rows)) > most:
            rows.pop(0)
        return " ".join(rows)[-most:]

    def told(self, step):
        return dict(on="Taking notes of this call", off="Stopped the notes", list="Put on your list", mail="Opened the draft", name="Noted the name", delete="Deleted the notes").get(step.get("act"), "Looked at the notes of the call")

    def said(self, t, some, whole=True):
        """Tasks for the ear. The ones he heard last are what "that" means."""
        lines, names, _ = t.look()
        self.told_of = some
        lost = sorted({x["v"] for x in some if not x["who"] and (x.get("v") or 0) > 0})
        rows = [re.sub(r"^Somebody, I could not tell who", VOICE(x["v"] or -1).capitalize(), minutes.task(x, names, dt.datetime.fromtimestamp(t.at), whole)) for x in some]
        more = f" Nobody called voice {lost[0]} by name. When it speaks, tell me \u201cthat was Kate\u201d." if lost and whole else ""
        return ". ".join(rows) + "." + more

    def who_does(self, step):
        t, who = self.which(step), str(step.get("who") or "")
        lines, names, got = t.look()
        all_ = self.tasks(t)
        if step.get("about"):
            some = self.fits(step["about"], True)
            return self.said(t, some) if some else f"Nobody took on {step['about']}, as far as I heard."
        if who.casefold() in ("me", "mine", "i"):
            some = self.mine(t)
            return self.said(t, some) if some else "You took nothing on in that call, as far as I heard."
        if who:
            who = self.name(who) or who
            some = [x for x in all_ if x["who"].casefold() == who.casefold()]
            return self.said(t, some) if some else f"I did not hear {who} take anything on."
        waiting = [f"{x['who'] or 'Somebody'} was asked to {x['what']}, and {'said no' if x['no'] else 'I heard no yes'}." for x in got["waiting"]]
        return " ".join(([self.said(t, all_)] if all_ else ["Nobody took anything on, as far as I heard."]) + waiting)

    def due(self, step):
        t = self.which(step)
        some = self.fits(step["about"], True) if step.get("about") else self.told_of[-1:] if len(self.told_of) == 1 else self.told_of
        now = dt.datetime.fromtimestamp(t.at)
        if not some:
            return "I do not know which one you mean."
        return " ".join(f"{x['what'][:1].upper() + x['what'][1:]}: {minutes.dated(x['due'], now) if x['due'] else 'no day was said'}." for x in some)

    def decided(self, step):
        t = self.which(step)
        some = t.written["decided"] if t.written and t.written.get("many") == len(t.raw) else t.look()[2]["decided"]
        self.told_of = []
        if not some:
            return "I heard no decision" + (" so far." if t is self.take else ". Ask \u201cwhat did they say about\u201d and the thing, and I read it to you.")
        return (f"Decided on {time.strftime('%B %d', time.localtime(t.at)).replace(' 0', ' ')}: " if step.get("back") else "Decided: ") + ". ".join(x["what"].rstrip(".") for x in some) + "."

    def unanswered(self, step):
        t = self.which(step)
        got = t.look()[2]
        rows = [x["what"] for x in got["open"]] + [f"{x['who'] or 'Somebody'} was asked to {x['what']}, with no yes" for x in got["waiting"]]
        return "Still open: " + " ".join(x if x.endswith("?") else x + "." for x in rows) if rows else "I heard no question that stayed open."

    def about(self, step):
        """What was said about it, word for word. The last lines with the most of his words in them."""
        t, what, who = self.which(step), str(step.get("about") or ""), step.get("who")
        lines, names, got = t.look()
        want = minutes.stems(re.sub(r"\b(?:again|just now|earlier|today|date|day|number)\b", "", what)) or minutes.stems(what)
        # what was decided, or taken on, says it best
        rows = [(len(want & minutes.stems(x["text"])), n) for n, x in enumerate(lines) if not who or (x["v"] == 0 if who == "me" else names.get(x["v"]) == who)]
        best = max((k for k, _ in rows), default=0)
        if not best or best < min(2, len(want)) and len(want) > 2:
            return f"I found nothing about {what} in the notes."
        hits = [n for k, n in rows if k == best][-3:]
        firm = [n for x in got["tasks"] + got["decided"] for n in x["lines"] if n in [n for k, n in rows if k]]
        if firm and firm[-1] not in hits:
            hits = sorted({*hits[-2:], firm[-1]})
        out = []
        for n in hits:
            x = lines[n]
            some = [s for s in listen.sentences(x["text"]) if want & minutes.stems(s)] or [x["text"]]
            out.append(f'{names.get(x["v"]) or ("You" if not x["v"] else VOICE(x["v"]).capitalize())} said: \u201c{self.short(" ".join(some), 260)}\u201d')
        return " ".join(out)

    def recap(self, step):
        t = self.which(step)
        lines, names, got = t.look()
        since = when_ago(step.get("span"))
        if since:                               # "what did I miss, I was away for five minutes"
            at = time.time() - since
            late = [n for n, x in enumerate(lines) if x["end"] >= at]
            if not late:
                return "Nobody said anything in that time."
            few = lambda some, key="lines": [x for x in some if (max(x["lines"]) if key == "lines" else x["line"]) >= late[0]]
            got = dict(tasks=few(got["tasks"]), decided=few(got["decided"]), open=few(got["open"], "line"), waiting=few(got["waiting"], "line"))
            if not any(got.values()):
                return "Nothing was decided and nobody took anything on. " + self.just(dict(step))
            return self.whole(t, got)
        if t.written and t.written.get("many") == len(t.raw):
            return self.whole(t, t.written)
        if not (got["tasks"] or got["decided"] or got["open"]):
            return f"{len(lines)} lines, and I heard no decision and no task in them. Ask what was said about something, or say \u201cwrite up the call with my model\u201d."
        to = parts.goes(parts.now()["brain"])
        return self.whole(t, got) + ("" if t is self.take else f" That was worked out on this PC. Say \u201cwrite it up with my model\u201d for a fuller one: then the words go to {to}." if to else "")

    def whole(self, t, got):
        out = [got["short"]] if got.get("short") else []
        if got["decided"]:
            out.append("Decided: " + ". ".join(x["what"].rstrip(".") for x in got["decided"]) + ".")
        if got["tasks"]:
            out.append("Who does what: " + self.said(t, got["tasks"], False))
        out += [f"{x['who'] or 'Somebody'} was asked to {x['what']}, and {'said no' if x['no'] else 'I heard no yes'}." for x in got.get("waiting", [])]
        if got["open"]:
            out.append("Still open: " + " ".join(x["what"] for x in got["open"][:3]))
        lines, names, _ = t.look()
        if lost := [v for v in sorted({x["v"] for x in lines}) if v > 0 and v not in names]:
            out.append(f"{'Voice ' + str(lost[0]) + ' was' if len(lost) == 1 else 'Some voices were'} never called by name. Say \u201cvoice {lost[0]} is Kate\u201d and I put it right.")
        return " ".join(out)

    def speaker(self, step):
        t = self.which(step)
        lines, names, _ = t.look()
        x = next((x for x in reversed(lines) if x["v"]), None)
        if not x:
            return "I have heard nobody else yet."
        if x["v"] < 0:
            return "I cannot tell. It was too short, or I cannot tell voices apart here."
        return f"{names[x['v']]}, I think." if x["v"] in names else f"That is voice {x['v']}. Nobody has called it by name yet. Tell me \u201cthat was Kate\u201d."

    def call_him(self, step):
        t = self.which(step)
        lines, names, _ = t.look()
        name, v = step["who"], int(step["n"]) if step.get("n") else 0
        if not v and step.get("other"):         # "that was Maya, not Kate"
            v = next((k for k, x in names.items() if k and x.casefold() == step["other"].casefold()), 0)
        x = next((x for x in reversed(lines) if x["v"]), None)
        v = v or (x["v"] if x else 0)
        if not v or v > max((x["v"] for x in lines), default=0):
            return "I cannot tell which voice you mean."
        heard = next((n for n in self.people(t) if n.casefold() == name.casefold()), None)
        with t.lock:
            spoke = {at for at in t.given for x in lines if x["v"] == v and x["at"] - .1 <= at <= x["end"] + .1}
            longest = x if v < 0 else max((x for x in lines if x["v"] == v), key=lambda x: x["end"] - x["at"])
            t.given = {**{k: x for k, x in t.given.items() if x.casefold() != name.casefold() and k not in spoke}, (longest["at"] + longest["end"]) / 2: heard or name}
            t.known = t.written = None
        self.save(t)
        return f"All right, that was {heard or name}. It was too short to know that voice again." if v < 0 else f"All right, that voice is {heard or name}, from the start of the notes."

    # ---- what becomes of it ----------------------------------------------------------
    def onto(self, step):
        """His own tasks go on his to-do list, with the day."""
        import lists
        t, which = self.which(step), step.get("which") or "mine"
        lines, names, _ = t.look()
        some = self.mine(t) if which == "mine" else self.fits(step["about"]) if which == "only" else self.told_of
        others = [x for x in some if not minutes.mine(x, names)]
        if not some:
            return "You took nothing on in that call, as far as I heard." if which == "mine" else "I do not know which one you mean."
        part = self.host.addons.get("lists")
        if not part:
            raise Trouble("the part with your lists is switched off in the settings")
        now = dt.datetime.fromtimestamp(t.at)
        item = lambda x: re.sub(r"\s+", " ", ("" if minutes.mine(x, names) else f"{x['who'] or 'somebody'}: ") + x["what"] + (f", {minutes.dated(x['due'], now)}" if x["due"] else ""))
        want = [item(x) for x in (some if which != "told" or others == some else [x for x in some if x not in others] or some)]
        if which == "only":                     # "no, just the invoice thing": the others that went on a moment ago come off again
            gone = [x for x in getattr(self, "put", []) if x not in want and x in part.items("to-do")]
            if gone:
                part.serve(lists.Sure(do="list", act="remove", list="to-do", items=gone))
        there = part.items("to-do")
        part.serve(lists.Sure(do="list", act="add", list="to-do", items=want))
        self.put = [x for x in want if x not in there]
        self.told_of = some
        return f"On your to-do list: {'; '.join(want)}." + (" Took the others off again." if which == "only" and gone else "")

    def letter(self, t):
        """(subject, text) of the follow-up mail: what was decided and who does what, nothing else."""
        lines, names, got = t.look()
        got = t.written if t.written and t.written.get("many") == len(t.raw) else got
        now, me = dt.datetime.fromtimestamp(t.at), names.get(0) or "Me"
        out = ["Hi all,", "", "here is what I noted from our call:"]
        if got["decided"]:
            out += ["", "Decided"] + [f"- {x['what'].rstrip('.')}" for x in got["decided"]]
        if got["tasks"]:
            out += ["", "Who does what"] + [f"- {me if minutes.mine(x, names) else x['who'] or '(who?)'}: {x['what']}" + (f", {minutes.dated(x['due'], now)}" if x["due"] else "") for x in got["tasks"]]
        if got["open"]:
            out += ["", "Still open"] + [f"- {x['what']}" for x in got["open"]]
        return f"Follow-up from our call on {now:%B} {now.day}", "\r\n".join(out + ["", "Did I miss or mix up anything?", "", "Best," if names.get(0) else "Best"] + ([names[0]] if names.get(0) else []))

    def mail(self, step):
        """A draft in his mail, never sent. The words go to that mail program or service, and nowhere else."""
        t = self.which(step)
        got = t.look()[2]
        if not (got["tasks"] or got["decided"] or t.written):
            return "I heard no decision and no task in that call, so there is nothing to write."
        subject, text = self.letter(t)
        if home := self.web_mail():
            google = mailweb.site(home)[0] == "google"
            url = home + (f"?view=cm&fs=1&su={quote(subject)}&body={quote(text)}" if google else f"deeplink/compose?subject={quote(subject)}&body={quote(text)}")
            where = ""
        else:
            url, where = f"mailto:?subject={quote(subject)}&body={quote(text)}", ""
            if len(url) > 2000:                 # Windows cuts longer ones off without a word
                self.host.system.clip.text(text)
                url, where = f"mailto:?subject={quote(subject)}", ", and their text is on your clipboard, because it was too long to hand over"
        there = self.showing(home) if home else None
        os.startfile(url)
        if home and not undo.until(lambda: self.showing(home) - there, 8, .1):
            return "I tried to open a new mail with your notes, and I could not see it. Nothing is sent."
        unsure = sum(not x["who"] for x in got["tasks"])
        return (f"I opened a new mail with your notes{where}. Look at it, it is not sent." if home else f"I asked your mail program to open a new mail with your notes{where}. Please check it, it is not sent.") + (f" {'One task has' if unsure == 1 else f'{unsure} tasks have'} no name, look for (who?)." if unsure else "")

    def showing(self, home):
        """The pages of his web mail where a new mail is written, by their address."""
        import native
        return {(h, title) for h, pid, title in native.titles() if self.host.desktop.allowed(pid) and (at := page.address(h) or "").startswith(home) and re.search(r"compose|[?&]view=cm", at)}

    def web_mail(self):
        """The address of his mailbox, if one is open in a browser."""
        try:
            for h, pid, title in list(self.windows()):
                if re.search(r"(?i)\b(?:gmail|outlook|mail)\b", title) and (home := mailweb.base(page.address(h) or "")):
                    return home
        except Exception as e:
            self.host.log("note", text=f"callnotes: {type(e).__name__}")
        return ""

    def windows(self):
        import native
        return ((h, pid, title) for h, pid, title in native.titles() if self.host.desktop.allowed(pid) and native.kind(h) in ("Chrome_WidgetWin_1", "MozillaWindowClass"))

    def before(self, step):
        """"Remind me of that before the next call": by his calendar ten minutes before, or else the moment the next call opens."""
        said = re.sub(r"^(?:of|about|to|that i(?: have to| need to)?) ", "", str(step.get("about") or "that"))
        t = self.take or self.last
        now = dt.datetime.fromtimestamp(t.at) if t else None
        if re.fullmatch(r"(?:that|this|it|them|those|these|all of (?:that|this))", said):
            if not self.told_of:
                return "Tell me what to remind you of, or ask about a task first."
            names = t.look()[1]
            what = "; ".join(minutes.task(x, names, now, False).removeprefix("You: ") for x in self.told_of)
        elif re.fullmatch(r"(?:my|the) (?:tasks|part|action items|to-?dos)|what i (?:promised|have to do)", said) and t:
            what = "; ".join(minutes.task(x, t.look()[1], now, False).removeprefix("You: ") for x in self.mine(t))
            if not what:
                return "You took nothing on in that call, as far as I heard."
        else:
            what = said
        hit = self.coming()
        if hit:
            at, name = hit
            left = max(1, at - time.time() - AHEAD)
            self.host.timers.add(left, f"Before {name[:40]}: {what}", "reminder")
            return f"I will remind you at {pc.clock(time.time() + left)}, before \u201c{name[:60]}\u201d: {what}."
        with self.lock:
            rows = self.later() + [dict(what=what, at=time.time())]
            pc.keep(self.home / "before.json", json.dumps(rows, ensure_ascii=False))
        self.await_call()
        return f"I do not know when your next call is, so I will tell you the moment it opens: {what}."

    def coming(self):
        """(when, what it is called) of the next thing on his calendar that others are in, or that is a call by its name."""
        part = self.host.addons.get("agenda")
        if not part or not part.feeds:
            return None
        part.fresh()
        now = part.here.wall(part.now())
        some = [e for e in part.on(now, now + dt.timedelta(30)) if not e.whole and not e.free and e.start > time.time() + 120]
        return (some[0].start, some[0].name or "your next meeting") if some else None

    def later(self):
        try:
            return [x for x in json.loads((self.home / "before.json").read_text("utf-8")) if isinstance(x, dict) and isinstance(x.get("what"), str)]
        except (OSError, ValueError, TypeError):
            return []

    def await_call(self):
        """Only while something waits for it: is he in a call? The one he is in now does not count."""
        with self.lock:
            if self.waits and self.waits.is_alive():
                return

            def watch():
                free = not self.in_call()
                while not self.shut.wait(5):
                    on = self.in_call()
                    free = free or not on
                    if free and on:
                        with self.lock:
                            rows = self.later()
                            (self.home / "before.json").unlink(missing_ok=True)
                        if rows:
                            pc.news(self.host, "You wanted to be reminded before this call: " + "; ".join(x["what"] for x in rows) + ".", "secret")
                        return
            self.waits = threading.Thread(target=watch, daemon=True, name="next call")
            self.waits.start()

    def by_model(self, step):
        """His own model reads the call, once and because he said so. What it writes is checked against the lines before he hears it."""
        t = self.which(step)
        lines, names, _ = t.look()
        if len(lines) < 3:
            return "There is too little in the notes to write up."
        to, many = parts.goes(parts.now()["brain"]), len(t.raw)
        try:
            answer = self.host.brain("read").ask(minutes.PROMPT + "\nThe call is above.", over="The call, line by line:\n\n" + minutes.shown(lines, names) + "\n\n")["text"]
        finally:
            threading.Thread(target=self.host.brain("read").close, daemon=True).start()          # the conversation with the words of the call in it ends here
        got = minutes.checked(answer, lines, names)
        if not got:
            raise Trouble("my model gave no answer I could check. The notes on this PC are still there: say \u201crecap the call\u201d")
        got, left = got
        with t.lock:
            t.written = dict(got, many=many)
        self.save(t)
        return (f"Written up by {to}. " if to else "") + self.whole(t, got) + (f" I left out {'one line' if left == 1 else f'{left} lines'} of it that the call does not say." if left else "")

    def file(self, step):
        """The notes as a text to read, in the editor for texts."""
        t = self.which(step)
        lines, names, got = t.look()
        clock = lambda x: time.strftime("%H:%M:%S", time.localtime(x["at"]))
        text = "\r\n".join([f"Call on {time.strftime('%Y-%m-%d %H:%M', time.localtime(t.at))}" + (f", {t.app}" if t.app else ""), "Written down by a machine on this PC. Names and words can be wrong.", "", self.whole(t, got).replace(". ", ".\r\n"), "", *(f"{clock(x)}  {t.whose(x['v'], names)}: {x['text']}" for x in lines), ""])
        at = self.home / (self.stem(t) + ".txt")
        pc.keep(at, text)
        os.startfile(at)
        return "The notes are open."

    def delete(self, step):
        t = self.which(step)
        if not self.host.approve(f"Delete the notes of the call on {time.strftime('%B %d at %H:%M', time.localtime(t.at)).replace(' 0', ' ')}", "The words, the tasks and the decisions. It cannot be undone"):
            raise Declined("he said no, so the notes are still there")
        if t is self.take:
            with self.lock:
                self.take = None
            self.show()
        self.drop(t)
        return "The notes of that call are deleted."

    def drop(self, t):
        t.raw, t.written, t.known = [], None, None
        for end in (".json", ".txt"):
            (self.home / (self.stem(t) + end)).unlink(missing_ok=True)
        if self.last is t:
            self.last, self.told_of = None, []

    # ---- kept on this PC -----------------------------------------------------------------
    @staticmethod
    def stem(t):
        return time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(t.at))

    def save(self, t):
        if not t.raw:
            return
        try:
            self.home.mkdir(parents=True, exist_ok=True)
            pc.keep(self.home / (self.stem(t) + ".json"), json.dumps(t.kept(), ensure_ascii=False))
        except (OSError, Trouble) as e:
            self.host.push(t="note", text=f"The notes could not be saved: {e}")

    def saved(self):
        try:
            return sorted(self.home.glob("20*.json"))
        except OSError:
            return []

    @staticmethod
    def read(path):
        try:
            return Take.of(json.loads(path.read_text("utf-8")))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    def tidy(self):
        """Notes go when the call logs go: after 30 days, or what he set."""
        try:
            days = json.loads((self.host.data / "settings.json").read_text("utf-8-sig")).get("keep", 30)
        except (OSError, ValueError, AttributeError):
            days = 30
        if isinstance(days, (int, float)) and days > 0:
            for p in [*self.saved(), *self.home.glob("20*.txt")]:
                try:
                    if p.stat().st_mtime < time.time() - 86400 * days:
                        p.unlink()
                except OSError:
                    pass
        if self.later():
            self.await_call()

    def lately(self, since):
        """He wants the last minutes forgotten. Gives the files that could not follow."""
        held = []
        for t in filter(None, [self.take, self.last if self.last is not self.take else None]):
            with t.lock:
                t.raw, t.known, t.written = [x for x in t.raw if x["end"] < since], None, None
        for p in self.saved():
            t = self.read(p)
            try:
                if t and any(x["end"] >= since for x in t.raw):
                    t.raw, t.written = [x for x in t.raw if x["end"] < since], None
                    self.save(t) if t.raw else p.unlink()
                    p.with_suffix(".txt").unlink(missing_ok=True)
            except OSError:
                held.append(p.name)
        self.told_of = []
        self.spoken.clear()
        return held

    def forget(self):
        """Everything he had here is deleted, the files by whoever asks for this."""
        t = self.take
        if t:
            t.raw = []
            self.close_take(t)
        self.last, self.told_of = None, []

    # ---- what every part has -----------------------------------------------------------
    def noted(self, goal, r):
        """What he said to TerpPilot is not part of the call, also when the microphone had it before this was known."""
        for text in (goal, r.get("say") if isinstance(r, dict) else ""):
            if text:
                self.spoken.append(str(text)[:300])
        if t := self.take:
            with t.lock:
                few = [x for x in t.raw if x["v"] or time.time() - x["end"] > 60 or alike(x["text"], goal or "") <= .75]
                if len(few) != len(t.raw):
                    t.raw, t.known = few, None
        if not any(s.get("do") in ("callnotes", "list", "undo") for s in (r.get("steps") or [] if isinstance(r, dict) else [])):
            self.told_of = []

    def around(self):
        if getattr(self.host.terppilot, "guest", None) or not self.near():
            return ""
        return ("You take notes of the call he is in, so a question about what people said, think or settled is about that call and not about the page. " if self.on else "You have notes of the call he was in. ") + 'For what was said, decided or promised there: {"do":"callnotes","act":"about","about":"the budget"} (one or two words of the subject), or act decided, tasks (who: a name or "me", also for what somebody promised), recap, just, list (his tasks onto his to-do list), mail (a draft, never sent), before (about: what to remind him of before the next call or meeting), model (his model writes it up), name (who: the voice that just spoke). Its answer is what he hears; you do not get the words of the call.'

    def busy(self):
        return False

    def stop(self):
        """He said stop: the notes have their own words and their own button."""

    def close(self):
        self.shut.set()
        if t := self.take:
            self.close_take(t)


def heard(model, sound, names=()):
    """[(second, word)], with an ear for these names. In the language he speaks, or whichever the model hears."""
    long = len(sound) / ears.RATE
    language = "en" if not getattr(model, "many", False) else tongue.code if tongue.pick != "any" else None
    for hint in ([f"A call with {minutes.listed(list(names))}."] if names else []) + [None]:          # with names in its ear it goes round in circles now and then. Then once more without
        said = [p for p in model.transcribe(sound, language=language, beam_size=1, word_timestamps=True, condition_on_previous_text=False, temperature=0, initial_prompt=hint, max_new_tokens=int(30 + 9 * long))[0]
                if p.no_speech_prob < .7 and p.compression_ratio < 2.4 and p.avg_logprob > -1.2]
        text = " ".join(p.text.strip() for p in said)
        if text and ears.unlooped(text, long) == text and ears.real(text) and not re.match(r"(?i)a call with\b", text):
            out = []
            for w in (w for p in said for w in p.words or []):
                if w.word[:1] == " " or not out:
                    out.append([.4 * w.start + .6 * w.end, w.word.strip()])         # a word often is said to begin in the pause before it
                else:                           # "ten", "-minute": one word in two parts
                    out[-1][1] += w.word
            fixed = words.names(" ".join(w for _, w in out)).split()          # his own list of words
            return [(a, w) for (a, _), w in zip(out, fixed)] if len(fixed) == len(out) else [(a, w) for a, w in out]
    return []


class Drained:
    """A microphone that is read beside everything else, so that no sound is lost while a sentence is turned into words."""

    def __init__(self, tap):
        self.tap, self.box, self.lock, self.going = tap, [], threading.Lock(), True
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            while self.going:
                x = self.tap.take()
                with self.lock:
                    self.box.append(x)
                    del self.box[:-6000]        # a minute at most
        except Exception:                       # it was unplugged
            self.going = False
        finally:
            try:
                self.tap.close()
            except Exception:
                pass

    def drain(self):
        if not self.going:
            raise OSError("the microphone went away")
        with self.lock:
            box, self.box = self.box, []
        return np.concatenate(box) if box else np.zeros(0, np.float32)

    def close(self):
        self.going = False


CLAUSES = re.compile(r"[,.;!?\u2026]+\s+|\s+-+\s+|\s*\u2014\s*|[.!?]+$")
LEAD = re.compile(r"^(?:(?:heads up|just so you know|for the record|note that|ok|okay|so|and|well|uh+|um+|just|now|wait|sorry|quick|hey|oh|yeah|yes|please|terp|terppilot|can you|could you|would you|will you|i want you to|i need you to|go ahead and) )+")
TRAIL = re.compile(r"(?: (?:real quick|quick|quickly|please|now|then|yeah|go|thanks|thank you|for me|to me|ok|okay|go ahead|a bit|again|right|will you|can you|you know))+$")


def bare(text):
    """Small letters and no signs, and all of his words."""
    return " ".join(re.sub(r"[^\w' ]", " ", text.replace("\u2019", "'").casefold()).split())


def first(what, text):
    """Of what he names, the words up to his next comma: "the budget, was it cut" is about the budget."""
    rows, some = [f" {bare(x)} " for x in re.split(r"[,.;!?\u2026]+(?:\s+|$)", text or "")], what.split()
    return next((" ".join(some[:n]) for n in range(len(some), 0, -1) if any(f" {' '.join(some[:n])} " in x for x in rows)), what)


def said_plainly(text, harmless=False):
    """What he may want, in plain words: all of it, and then each part of it that stands between commas, if the rest is only what people say around it. harmless: for what changes nothing if he meant it otherwise."""
    text, whole = text.replace("\u2019", "'").strip(), bare(text)
    out, rows = [whole], [x.strip() for x in CLAUSES.split(text) if x and x.strip()]
    if len(rows) > 1:
        some, lost = [LEAD.sub("", bare(x)) for x in rows], lambda x: LOST.fullmatch(x)
        around = [bool(AROUND.fullmatch(x) or UNSENT.fullmatch(x) or lost(y)) for x, y in zip(rows, some)]
        keeps = [bool(UNSENT.fullmatch(x) or lost(y) or not (TAKEN if harmless else BACKS).search(x)) for x, y in zip(rows, some)]
        out += [x for n, x in enumerate(some) if all(around[:n] + around[n + 1:]) and all(keeps[n + 1:])]
        if any(map(lost, some)) and all(a or JUST.fullmatch(x) for a, x in zip(around, some)):
            out.append("missed that")
        if m := re.fullmatch(r"(?i)(.+?),\s*((?:not|don't|do not|but|because|from)\b.*)", text):
            out.append(bare(m[1] + " " + m[2]))
    out += [x for y in out for x in (LEAD.sub("", y), TRAIL.sub("", y), TRAIL.sub("", LEAD.sub("", y)))] + [" ".join(reflex.plain(text).split())]
    return list(dict.fromkeys(x for x in out if x))


def when_ago(said):
    said = re.sub(r"^(?:the last|about|like|a good|for) ", "", str(said or "").strip())
    return reflex.seconds(said) if said else 0
