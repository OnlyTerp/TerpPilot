"""Closed choices in the foreground. No file names, commands, cell values or job IDs.

The key identifies a meaning, not an executable step. The owning part still has
to recognize the command and check the live target (including at dispatch).
"""
from wordsense import Meaning


HERE = ('the a an my our me for of to this that it in on at from with inside here now right please '
        'currently current active present just up i have got was am i\'m i\'ve already')
WANT = r"i (?:want|need)(?: to)?|i(?:'d| would) like(?: to)?|let's|let me"
OPEN = r"open|show|display|bring|pull|pop|launch|start|activate|reveal|give|get|summon|bring up|access|load|call up|go|switch|take|see|opened|" + WANT
GO = r"jump|go|take|navigate|move|bring|show|get|advance|skip|head|switch|hop|go straight|put|find|locate|open|visit|" + WANT
LIST = r"show|display|read|list|tell|give|get|find|check|name|enumerate|bring|pull|report|let me see|let me know|let me hear|see|hear|" + WANT
WHAT = r"what(?:'s|s| is| are| was| does| did)?|which|how(?:'s| is| are)?|where(?:'s| is| are)?"
DESCRIBE = r"explain|describe|decode|interpret|clarify|break down|walk me through|help me understand|make sense of|read|tell|show|give|help|understand|" + WHAT
FRONT = (r"(?:that |which )?i(?:'ve| have| am|'m)? (?:currently |just |already )?(?:got |have )?(?:open|opened|up|selected|highlighted|looking at|"
         r"editing|using|working on|viewing|testing|playing|running|on)|in front of me|in focus|right now|at the moment|(?:that's|that is|which is)|"
         r"(?:on|onto) (?:the |my |this )?screen|(?:can|could|would|will) you|(?:please )?do (?:it|that)$")
BEGIN = r"start|begin|launch|kick off|boot|fire|initiate|enter|enable|get|make|put|trigger|do|try|execute|" + WANT
END = r"stop|end|quit|exit|terminate|finish|kill|halt|shut down|shut|stop playing|break out of|cancel|close|leave|turn off"
ERROR = HERE + (' red message most recent recently latest last newest previous final about mean means meaning say says is does did what '
                'why caused cause of reason behind do help understand through walk explain reported reporting report logged log '
                'shown showing show displayed displays display appeared threw thrown got flagged received generated popped happen happened '
                'game project editor engine by can you could just happened seeing see saying read out giving one explained happened '
                'again end shows and test run fail detailed detail says explanation explain means')


def play(editor, studio=False):
    # The active editor supplies the target; naming the other editor is never a modifier.
    names = " roblox studio studio's place experience world simulation preview" if studio else " godot godot's full whole entire complete fully main"
    game = HERE + names + ' editor engine can could mode session test testing playtest playtesting game project play playing run running you again'
    subject = r'play ?test(?:ing)?|test(?:ing)?|game|project|play mode|play session'
    if studio:
        subject += r'|place|experience|simulation|preview'
    return (
        Meaning(editor + ' run', 'start a playtest', 'run the game', 'play the game', 'playtest the game',
                begin=BEGIN + r'|hit play|press play|run|play(?! ?test)|^(?:play ?test|test)(?= (?:my|the|this|a) )', target=subject,
                omit=FRONT + r'|so i can (?:try it(?: out| all)?|test it|play (?:it|through it))|from (?:the )?(?:beginning|main entry point)|and play it|by playing it',
                ignore=game + ' as into through out new standard normal covering',
                reject=r'^(?:is|was|are|what|why|when|where|has|did)\b|\bnew\b.*\bproject\b|\bwith me\b|^(?!.*\b(?:play(?:ing)?|playtest(?:ing)?|test(?:ing)?|run(?:ning)?|start|launch|execute|boot|preview|simulation)\b)'),
        Meaning(editor + ' stop', 'stop the playtest', 'stop playing', end=END, target=subject + r'|playing|running|the run|play',
                omit=FRONT + r"|i(?:'m| am) (?:finished|done)(?: (?:testing|playing|playtesting))?(?: so)?|so i can (?:keep working|make changes|edit)|i started|" + WANT,
                ignore=game + ' down ongoing going underway progress still out of make',
                reject=r'^(?:is|was|are|what|why|when|where|did)\b|\b(?:editor|studio|godot) (?:and|before)\b'),
        Meaning(editor + ' error', 'explain the error', 'what is the error', 'what caused the crash',
                ask=DESCRIBE + r'|why|help me with|diagnose|analyze|analyse|translate|decipher|summari[sz]e|check|look into|go over',
                error=r'error|exception|failure|crash(?:ed)?|bug|issue|problem|broke|went wrong', omit=FRONT,
                ignore=ERROR + names + ' output console pane window panel tab debugger text line please in plain english terms simple words to into printed wrote showed gave indicate indicates its crashed found telling'),
    )


STUDIO = play('studio', True)
STUDIO_KEYS = dict(zip((m.key for m in STUDIO), ('play', 'stop', 'error'), strict=True))
GODOT = (*play('godot'),
         Meaning('godot scene', 'play this scene', 'run the current scene', 'test the open scene',
                 action=BEGIN + r'|run|play|test|play ?test|preview|try out', scene=r'scene|level',
                 omit=FRONT + r'|so i can (?:see how it works|see it working|try it|test it)|not (?:the )?(?:whole |entire )?(?:game|project)|and play it|nothing else|can you (?:start it|do that)',
                 ignore=HERE + " godot godot's editor engine only alone by itself single open opened loaded just selected tab one focused own as playtest mode test run playing quick screen displayed",
                 reject=r'^(?!.*\b(?:play|playtest|test|run|preview|start|launch|execute)\b)'),
         Meaning('godot save', 'save this scene', save=r'(?:hit |press |click )?save|write|store|persist|quick ?save',
                 omit=FRONT + r"|where (?:it (?:already )?(?:is|lives|sits|was)|it's saved)|so my edits stick|keeping (?:the )?same file|without changing (?:its|the) (?:location|name|path)|i'm working in",
                 ignore=HERE + " editor engine godot godot's open opened file disk place directly changes edits work progress back spot original same existing location path name its folder"))

CODE = HERE + (" editor code studio visual vs vscode vscode's code's file cursor caret selection selected highlighted under beneath pointed pointing over "
               "where symbol name item variable class function method word identifier this one what's keyword procedure option macro constant property object "
               "token field member element parameter line mouse pointer on screen implementation selected highlighted")
PANEL = HERE + (" editor code studio visual vs vscode vscode's code's panel pane box bar window view tool dialog tab interface quick list "
                "screen onto going visible appear displayed shown")
EDITOR = (
    Meaning('palette', 'open the command palette', 'show all commands', open=OPEN + r'|put|make', commands=r'commands?',
            ignore=PANEL + ' all of'),
    Meaning('search', 'open search across files', 'search in all files', 'open workspace search',
            open=OPEN + r'|turn on', search=r'search(?:ing)?|find', scope=r'workspace|project|files|global|multi file|cross file|every file|all file|across file',
            ignore=PANEL + ' across wide all entire whole everywhere throughout projectwide workspacewide through spans covers covering over file going broad'),
    Meaning('definition', 'go to the definition', 'show where this is defined', go=GO,
            definition=r"definition|defined|declaration|declared", omit=FRONT + r'|and open|and go there|and jump to it',
            ignore=CODE + " is symbol's function's identifier's variable's directly straight there type interface where's call gets source"),
    Meaning('references', 'list all references', 'where is this used', 'find and list references',
            look=LIST + r'|where|locate|search|pull up|go to|open|look up|bring up', refs=r'references?|usages?|uses|used|occurrences?|referenced|referencing|(?<=every )use',
            omit=FRONT + r'|and (?=(?:list|show|display) )',
            ignore=CODE + " all every anywhere everywhere each place places is are symbol's across project workspace out them listed spot spots appears throughout codebase entire type alias import as"),
    Meaning('problem', 'jump to the next error', 'next problem', go=GO + r"|select|point|where's|where is", next=r'next|following|subsequent',
            problem=r'problem|error|issue|diagnostic|squiggly line|squiggle',
            omit=r'(?:and|so) (?:go|jump|take me) (?:to it|there)|where\'s(?= .+ go there)',
            ignore=PANEL + ' project workspace file cursor caret line marker straight directly forward over there location spot down underline onto flagged listed'),
)

REVIEW = (r"summari[sz]e|sum up|summary|overview|recap|rundown|explain|review|describe|outline|digest|synopsis|highlight|highlights|report|"
          r"brief|briefing|breakdown|break down|walk me through|go over|look over|tell|give|show|read|check|list|say|what(?:'s|s| is| are| has| did| does)?|how|" + WANT)
CHANGES = r"diff|patch|changes?|changed|changing|edits?|edited|modifications?|modified|modifies|modify|altered|updates?|updated|different|differences?"
NO_MOVE = (r"(?:without|don't|do not|no) (?:navigat(?:e|ing)|jump(?:ing)?|go(?:ing)?|mov(?:e|ing)|open(?:ing)?)(?: away| anywhere| around| to (?:the )?files?)?|"
           r"(?:and |but )?(?:stay|keep me) (?:here|in (?:the )?editor)|in (?:a )?nutshell|in (?:plain|simple) (?:english|terms)|" + FRONT)
CODE_REVIEW = HERE + (" code editor local locally working pending uncommitted unstaged repository repo tree copy directory files file workspace project git "
                      "made i've been happened done were did have has changed change changes are is what's what about so far brief briefly quick short "
                      "high level concise simple and of do does to me without navigation only pc computer machine that's you can just know like see hear key main new")
CODE_REVIEW += (" gist amount waiting version overview readout outline highlights shown reviewing under review touch touches contain them work editor's "
                "session progress your loud aloud tab screen view out sitting")
# "What did I change?" is a question for the add-on git, which tells the files.
LOCAL = Meaning('local diff', 'summarize my changes', 'what is different', 'explain the diff',
                diff=CHANGES, ask=REVIEW, omit=r'without opening anything else|keep it (?:short|brief)|' + NO_MOVE, ignore=CODE_REVIEW,
                reject=r'^(?:what (?:did i change|have i changed|has changed|changed)(?: here| so far)?|show me my changes)$')
PULL = Meaning('pull diff', 'review this PR', 'summarize the changes in this PR', 'what changed in this pull request',
               pr=r"(?:pull request|pr|p r)(?:'s)?", ask=REVIEW, diff=CHANGES, omit=NO_MOVE,
               ignore=CODE_REVIEW + " github git hub open its introduces introduce makes being proposed by contains includes included brings doing")

SHEET = HERE + (" spreadsheet sheet workbook table data selection selected highlighted marked range cells values rows numbers information excel "
                " using based by out off into all each these those invoices amounts sales balances chosen figures entries across block shown columns "
                "records document file on screen what's what showing selected")
CELL = HERE + " selected highlighted marked spreadsheet sheet excel cell box active sitting inside about read and does do means mean is doing supposed calculate calculates works work"
TABLE = (
    Meaning('explain', 'explain the formula', 'what does this formula do', ask=DESCRIBE + r'|analy[sz]e|help me with|read out|go through|go over|explanation|say|figure out',
            formula=r"formula(?:'s)?", omit=FRONT + r"|so i can (?:understand|follow) it|i need to know|step by step|i'm stuck on|for (?:a )?beginner|" + WANT,
            ignore=CELL + (" cell's how down to plain english terms simple words actually logic behind language steps through purpose result produce meant out chosen "
                           "function clear happening clicked designed meaning computing computes trying represents result returns returning arguments values numbers "
                           "checking depend depends part parts each workbook output input across rows row column operation calculation calculating explanation")),
    Meaning('month', 'calculate monthly totals', 'monthly totals', 'total these by month', 'group these by month',
            compute=r'calculated?|compute|generate|give|show|work out|figure out|summari[sz]e|provide|produce|display|make|get|find|tell|how much|what(?: is| are|\'s)?|break down|break|group|adds?|' + WANT,
            monthly=r"months?(?:'s)?|monthly", total=r'(?:sub)?totals?|sum(?:s)?|add up|totaling|tally', omit=FRONT + r"|i'm working with|i picked|and show them",
            ignore=SHEET + ' per every down together grouped broken split are is for see them',
            reject=r'^(?!.*\b(?:(?:sub)?totals?|sums?|tally|adds?|group|break)\b)'),
    Meaning('chart', 'make a chart', 'graph these', create=r'draw|give|creat(?:e|ing)|generate|build|produce|make|turn|insert|add|display|show|form|convert|put|i need|i want',
            art=r'chart|graph|plot|graphic|visualization|visual', omit=FRONT + r'|a moment ago|rows and columns|' + WANT, ignore=SHEET + ' from into as representing together monthly totals one',
            reject=r'^(?:(?:this|that|the|my|a) )?(?:chart|graph|plot)$'),
    Meaning('late', 'highlight overdue invoices', highlight=r'highlight(?:ing|ed)?|mark|flag|emphasi[sz]e|(?:identify|find) and highlight|colou?r|indicate',
            late=r'overdue|past due|late|delinquent|passed their due dates?|past (?:their|its|the) (?:deadline|due dates?)|behind schedule for payment',
            omit=FRONT + r'|go through (?:the |this )?sheet and|show(?= .+ highlighting)|find(?= .+ and highlight)|and(?= highlight them)|so i can (?:spot|see|find|review) them|stand out|i want to see|' + WANT,
            ignore=HERE + " all every each any sheet spreadsheet table workbook excel invoice invoices bills payments rows items anything everything are is that's those these have gone by what's file document which open across outstanding them ones working put make visible so entries unpaid you find due dates whose"),
    Meaning('owes', 'which customer owes the most', 'who has the biggest outstanding balance', 'what customer has the largest balance',
            ask=WHAT + r'|find|identify|show|tell|give|name|check|determine|look up|point out|let me know|figure out',
            debt=r'owes?|owed|owing|due|outstanding|unpaid|balance|debt|debtor', most=r'most|highest|largest|biggest|greatest|maximum|top|more(?: money)? than (?:anyone|everybody) else',
            omit=r'look at (?:the|this) (?:sheet|spreadsheet|table) and|according to (?:the|this) (?:file|sheet|table|spreadsheet)',
            ignore=SHEET + " customer customer's client client's account company person here us money amount sum got has is who's who which what and still owes total remaining overall open any"),
)
