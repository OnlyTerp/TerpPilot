import Foundation

/// A short, complete instruction for one foreground application. Never invent
/// a key chord, run a shell command or switch to another app to make it fit.
enum FrontCommand {
    case menu(App, String, String)
    case playback(String, String)

    enum App: String {
        case terminal = "Terminal", code = "Visual Studio Code", godot = "Godot"
        case xcode = "Xcode", blender = "Blender", pages = "Pages", keynote = "Keynote"
        var bundleID: String {
            switch self {
            case .terminal: return "com.apple.Terminal"
            case .code: return "com.microsoft.VSCode"
            case .godot: return "org.godotengine.godot"
            case .xcode: return "com.apple.dt.Xcode"
            case .blender: return "org.blenderfoundation.blender"
            case .pages: return "com.apple.iWork.Pages"
            case .keynote: return "com.apple.iWork.Keynote"
            }
        }
        func matches(_ bundle: String) -> Bool {
            bundle == bundleID || self == .code && bundle == "com.microsoft.VSCodeInsiders"
        }
    }

    private static let opening = #"(?:(?:open(?: up)?|make|start|create|give|launch|bring up|fire up|pull up|add|spawn|pop open|spin up|get|show) (?:me )?)?(?:(?:a|an|the|another|one more|one|brand|fresh|clean|new) )*"#
    private static let front = #"(?:(?:this|the|my|current|currently|active|existing|open|same|right|front|frontmost|foreground|focused|selected) )*"#
    private static let terminalName = #"(?:(?:apple|apple's|mac|macos) )?terminal(?: app)?"#
    private static let terminal = Rule(#"(?:(?:in |using |inside |on |within |for |to )?\#(front)\#(terminalName)(?: window)? )?\#(opening)(?:\#(terminalName) )?(tab|window)(?: (?:right )?here)?(?: (?:in|inside|within|to|on|for) \#(front)\#(terminalName)(?: window)?| in (?:this|the current|the same|this same|the existing) window)?"#)
    private static let integrated = Rule(#"\#(opening)(?:(?:integrated|built in|embedded|vs code|new|fresh) )*terminal(?: (?:tab|session|panel|instance|pane))?(?: (?:right )?here)?(?: (?:in|inside|for|within) \#(front)(?:project|workspace|window|editor|code editor))?"#)
    private static let palette = Rule(#"(?:(?:open|bring up|show|launch) )?(?:the )?command palette"#)
    private static let definition = Rule(#"(?:go|jump|take me) to (?:the |its )?definition|(?:jump|go) to where (?:this|the) (?:function|symbol) is defined"#)
    private static let run = Rule(#"(?:start(?: up| running| playing)?|run|launch|play|test|execute|fire up|kick off|playtest|boot up|start up|go ahead and run)(?: (?:the|my|this|our|whole|entire|current|active|open|full|main|godot|loaded|selected|complete|currently|already|opened))* (game project|project|game|scene|it)(?: (?:here|again|in full|from (?:the |its )?(?:main scene|start|beginning)))?"#)
    private static let location = #"(?:on|in) \#(front)(?:web |browser |web browser )?(?:page|tab|window|website|site|browser|webpage)(?: in front| in the foreground)?"#
    private static let video = Rule(#"(?:\#(location) )?(pause|play|resume|mute|unmute) (?:(?:the )?playback (?:of|on|for) )?(?:(?:the|my|this|that|current|currently playing|active|open|playing|browser|web|page|online|youtube|embedded|foreground|html5|tab|right now|visible) )*video(?: (?:playback|player))?(?: (?:that's |that is |which is |i'm |i am )?(?:currently )?(?:playing|watching|running))?(?: (?:right )?here| \#(location))?"#)
    private static let codeName = Rule(#"^(?:(?:in|inside|using|within|on) )?\#(front)(?:vs ?code|visual studio code)(?: editor| window| app)? | (?:in|inside|on|within|for) \#(front)(?:vs ?code|visual studio code)(?: editor| window| app)?$"#)
    private static let godotName = Rule(#"^(?:(?:in|inside|using|with|from) )?\#(front)godot(?: editor)? | (?:in|with|using|on|from) \#(front)godot(?: editor)?$"#)
    private static let context = Rule(#"(?:(?:with|while|now that|since|when|i'm in|i have|i've got) )?\#(front)((?:apple |apple's )?terminal|vs ?code|visual studio code|godot)(?: app| window| editor)?(?:'s| is| app is| being)? (?:already |currently |now )?(?:focused|in focus|active|frontmost|in front(?: of me)?|up|open|in the foreground|on screen|selected|in the front|has focus|the active window|the frontmost app|the frontmost window|in use) (.+)"#)
    private static let negative = Rule(#"\b(?:no|not|never|don't|dont|cancel|instead|unless)\b"#)
    // A qualification may narrow one action. It must consume the entire
    // contrast, agree with the positive object, and authorize no second step.
    private static let tabOnly = Rule(#" (?:just (?:a|the) tab )?(?:not|no|rather than|instead of|without|don't (?:open|make|create)|do not (?:open|make|create)|i don't want) (?:(?:opening|making|creating) )?(?:(?:a|another|any|new|separate|whole|brand|second|different|extra|other) )*(?:terminal )?window$"#)
    private static let projectOnly = Rule(#" (?:all of it )?(?:not|rather than|instead of)(?: just| only| merely| simply)?(?: running| playing| launching| starting)? (?:(?:the|a|this|one|current|active|open|single|selected|individual|that|my|just|only|running|playing) )*scene(?: (?:i've got|i have|that's|that is|that i have|i currently have) open| (?:i'm|i am) (?:editing|in|working on))?$"#)
    private static let editorOnly = Rule(#" (?:the )?(?:integrated|built in) one$"#)
    private static let here = Rule(#" (?:in there|in here|in it|inside it|within it|in this app|in this editor window|in the editor window|in the same window|in this window|right here|right in here)$"#)
    private static let hitPlay = Rule(#"^(?:hit|press|click) (?:the )?play(?: button)? (?:for|on|to run) "#)
    private static let playing = Rule(#" (?:running|playing)$"#)
    private static let temporaryStop = Rule(#"stop (.+) for (?:a|one) (?:sec|second|moment)"#)
    private static let videoHere = Rule(#"(?: here)? \#(location)(?: (?:i'm|i am|we're) (?:currently |now )?(?:on|watching|viewing|in))?$"#)
    private static let alreadyFront = Rule(#" ((?:\#(terminalName)|vs ?code|visual studio code|godot)(?: window| editor| app)?) (?:(?:that|which) is|that's|it's|that i have|i have|i've got) (?:already |currently |still |now )?(?:open|active|up|in front|in focus|focused|frontmost|in the foreground|on screen)(?: right now)?$"#)
    private static let frontLead = Rule(#"^(?:i'm (?:already )?in|i have|i've got|i am in|with|since|while|now that|in|on|using) \#(front)((?:apple |apple's )?terminal|vs ?code|visual studio code|godot)(?: app| window| editor)? (?:please |can you |could you |would you )?"#)
    private static let videoPlayback = Rule(#"(pause|play|resume|mute|unmute) (?:(?:the|this|current|web|browser|online|active|foreground|that) )*(?:playback (?:of|on|for) (?:the |this )?)?video(?: playback)?(?: (?:that's|which is|that is|i'm|i am|currently|now|playing|watching|running|right|here))*"#)
    private static let localSuffix = Rule(#" (?:right )?(?:now|please|for me|here|in here|in there|there|in this one|in it|in the same one|in this window|in this editor|in the current window|in the active window)$"#)
    // A trailing reference can qualify an otherwise complete command. Only
    // descriptions of the existing foreground are removable, never an app
    // name, a second action, a condition, a different target or a negation.
    private static let frontState = #"(?:already |currently |still |right now )?(?:in front(?: of me)?|up|open|active|focused|in focus|frontmost|on (?:my |the )?screen|in the foreground)(?: in front| right now| now)?"#
    private static let suffix = Rule(#" (?:(?:it's |it is |that's |i mean )?(?:the |this |my )(?:frontmost |active |current |focused )?(?:one|app|window|editor|project|tab) (?:(?:that's|that is|which is|is) )?\#(frontState)|the (?:frontmost|currently active|active|focused) one|(?:that |which )?(?:i'm|i am) (?:in|using|looking at|working in|editing)|(?:that's|which is|that is) \#(frontState))$"#)
    private static let frontPrefix = Rule(#"^((?:in|with|inside|using|from) \#(front)(?:\#(terminalName)|vs ?code|visual studio code|godot)(?: window| editor| app)?) (?:(?:that |which )?(?:i have|i've got|that's|that is|which is) \#(frontState)|(?:i'm|i am) (?:using|looking at|in)) "#)
    private static func local(_ text: String) -> String {
        Reflexes.withoutTrailingCourtesy(suffix.replace(Reflexes.withoutTrailingCourtesy(text), ""))
    }
    // A modifier must describe this foreground, not another window or app.
    private static let reference = #"in front of me|in (?:the )?foreground|on (?:the |my )?screen|(?:that |which )?(?:i'm|i am|we're) (?:currently )?(?:working in|looking at|using|in|watching|editing|on)|(?:that |which )?(?:i've got|i have) (?:currently )?(?:open|selected)|(?:that's|that is|which is|it's|is) (?:already |currently )?(?:in front|active|showing|open(?: and visible)?|playing)"#
    private static let contextWords = "i'd like i want need me for to please a an my the this that in inside on from into within with of here right now same very already open active current currently existing front frontmost focused foreground selected one app window"
    private static let newTab = WordSense("tab", ["open a new shell tab", "give me another Terminal tab", "add a tab", "new tab", "pop a tab open"],
        ignore: contextWords + " terminal apple mac macos shell up",
        omit: reference + #"|(?:a )?(?:new |separate )?window (?:isn't|is not) (?:needed|necessary)$|skip (?:the )?new window$"#,
        groups: [("make", "make|create|start|pop|add|give|get|bring|spawn|launch|spin"), ("new", "new|fresh|brand new|another|one more|extra|additional")])
    private static let newTerminal = WordSense("terminal", ["open a new integrated terminal", "give me another terminal", "launch an integrated terminal"],
        ignore: contextWords + " workspace project editor pane panel tab instance session up integrated built embedded",
        omit: reference + "|visual studio code|vs ?code",
        groups: [("make", "make|create|start|pop|add|give|get|bring|spawn|launch|spin|fire"), ("new", "new|fresh|brand new|another|one more|extra|additional")])
    private static let playProject = WordSense("project", ["playtest the whole project", "run the game", "I want the project running", "hit play for the complete project"],
        ignore: contextWords + " full entire whole complete game main loaded godot editor our up",
        omit: reference, groups: [("run", "run|running|launch|playtest|play test|test|play|start|boot|execute|fire|kick off"), ("project", "project|game")])
    private static let resume = WordSense("resume", ["resume the video", "get the video playing again", "start the video back up", "continue video playback"],
        ignore: "the my this that me for now right please a of to on in current playing again back up playback",
        groups: [("resume", "continue|resume|play|unpause|un pause|start|get playing")])
    static let examples = [newTab, newTerminal, playProject, resume]
    private static let competingPlayer = Rule(#"\b(?:song|music|track|other|another)\b"#)
    static func addsTerminalTab(_ step: Step) -> Bool {
        switch step.act {
        case "menu": return step.strings("path").starts(with: ["Shell", "New Tab"])
        case "pc": return step.string("act") == "new tab"
        case "key": return Chord(step.string("keys") ?? "") == Chord([.cmd], "t")
        default: return false
        }
    }
    private static let scopedPlayer = Rule(#"\b(?:video|player|browser|tab|page|site|safari|youtube|clip)\b"#)
    static func wouldToggleOtherAudio(_ step: Step, _ goal: String, _ screen: Screen?) -> Bool {
        guard step.act == "pc", let action = step.string("act"), ["pause", "play", "previous", "next"].contains(action),
              screen?.isBrowser == true else { return false }
        return scopedPlayer.has(Words.joined(goal))
    }
    private static let playerLocation = Rule(#"(?<!\w)(?:\#(reference)|here|online|web|playing|watching|active|open|foreground|frontmost|front|browser|tab|page|currently|visible|player|embedded|that's|that is|which is)(?!\w)"#)
    private static let build = Rule(#"(?:(?:in|using) \#(front)xcode(?: window)? )?(?:build|product build)(?: (?:the |my |this |current |open |active )*(?:project|scheme|workspace))?(?: (?:in|with|using|for) \#(front)xcode(?: window)?)?(?: (?:with|via|using) product (?:then )?build)?"#)
    private static let render = Rule(#"(?:(?:in|using) \#(front)blender(?: window)? )?(?:render (?:a |an |one |the |current |single |still )*(?:frame|image|still)|(?:use |choose )?render image)(?: (?:in|with|using) \#(front)blender(?: window)?)?(?: (?:with|through|via|using) (?:render (?:then )?)?render image)?"#)
    private static let find = Rule(#"(?:(?:in|using) \#(front)pages(?: document| doc)? )?(?:open|show|pull up|bring up|activate) (?:the )?find(?: bar| tool| panel| dialog| window)?(?: (?:in|for|on) \#(front)pages(?: document| doc)?)?(?: (?:no search term(?: yet)?|leave (?:the )?search blank|nothing typed in))?"#)
    private static let slideshow = Rule(#"(?:(?:in|using) \#(front)keynote )?(?:play|start|show|launch) (?:the |my |this |current |keynote )*(?:slide ?show|presentation)(?: in \#(front)keynote)?(?: (?:starting )?(?:at|from|on) (?:the |this |my )?(?:current slide|slide i'm on|slide i am on|selected slide))?"#)

    static func heard(_ text: String, _ front: Screen?) -> FrontCommand? {
        let spoken = local(Words.joined(text))
        if let front, !front.isBrowser, !spoken.hasPrefix("no "), !text.contains(where: { "\"“”‘`".contains($0) }) {
            let command = local(Reflexes.civil(text))
            if App.pages.matches(front.bundle), find.full(command) != nil { return .menu(.pages, "Edit", "Find") }
            if App.keynote.matches(front.bundle), slideshow.full(command) != nil { return .menu(.keynote, "Play", "Play Slideshow") }
            if App.xcode.matches(front.bundle), build.full(command) != nil { return .menu(.xcode, "Product", "Build") }
            if App.blender.matches(front.bundle), render.full(command) != nil { return .menu(.blender, "Render", "Render Image") }
        }
        guard !text.contains(where: { "\"“”‘`".contains($0) }),
              !negative.has(spoken) || !negative.has(projectOnly.replace(tabOnly.replace(spoken, ""), "")) else { return nil }
        let whole = frontPrefix.replace(alreadyFront.replace(local(Reflexes.civil(text)), " $1"), "$1 ")
        let scope = context.full(whole), lead = scope == nil ? frontLead.find(whole) : nil
        let bundle = front?.bundle ?? ""
        let app: App?
        switch scope?[1] ?? lead?[1] {
        case "terminal", "apple terminal", "apple's terminal": app = .terminal
        case "vs code", "vscode", "visual studio code": app = .code
        case "godot": app = .godot
        default: app = nil
        }
        let said = (scope?[2]).map(Reflexes.civil) ?? (lead == nil ? whole : Reflexes.civil(frontLead.replace(whole, "")))
        if app == nil, front?.isBrowser == true, said.contains("video") {
            let request = (temporaryStop.full(said)?[1]).map { "pause " + $0 } ?? said
            let local = videoHere.replace(Self.local(request), "").replacingOccurrences(of: "whatever video", with: "the video")
                .replacingOccurrences(of: "video is playing", with: "video playing")
            if !competingPlayer.has(request) {
                let words = playerLocation.replace(WordSense.phrase(request), " ")
                switch WordSense.match(words, [.pause, resume]) {
                case "pause": return .playback("Pause", "Play")
                case "resume": return .playback("Play", "Pause")
                default: break
                }
            }
            if let action = (video.full(local) ?? videoPlayback.full(local))?[1] {
                switch action {
                case "mute": return .playback("Mute", "Unmute")
                case "unmute": return .playback("Unmute", "Mute")
                case "pause": return .playback("Pause", "Play")
                default: return .playback("Play", "Pause")
                }
            }
        }
        if app == .code || app == nil && (codeName.has(said) || App.code.matches(bundle)) {
            let local = Reflexes.withoutTrailingCourtesy(editorOnly.replace(said, ""))
            let command = here.replace(Reflexes.withoutTrailingCourtesy(codeName.replace(local, "")), "")
            if app != nil || !["terminal", "open terminal", "launch terminal", "start terminal"].contains(said),
               integrated.full(command) != nil { return .menu(.code, "Terminal", "New Terminal") }
            if App.code.matches(bundle), (local.contains("integrated") || local.contains("code") || local.contains("new") || local.contains("fresh")),
               WordSense.match(local, [newTerminal]) != nil { return .menu(.code, "Terminal", "New Terminal") }
            if palette.full(command) != nil { return .menu(.code, "View", "Command Palette") }
            if definition.full(command) != nil { return .menu(.code, "Go", "Go to Definition") }
        }
        if app == .terminal || app == nil && (App.terminal.matches(bundle) || said.contains("terminal ") || said.hasSuffix(" terminal")) {
            let positive = tabOnly.replace(said, "")
            let command = here.replace(localSuffix.replace(local(positive), ""), "")
            if App.terminal.matches(bundle), WordSense.match(positive, [newTab]) != nil { return .menu(.terminal, "Shell", "New Tab") }
            if let noun = terminal.full(command)?[1], command != noun, positive == said || noun == "tab" {
                return .menu(.terminal, "Shell", noun == "tab" ? "New Tab" : "New Window")
            }
        }
        if app == .godot || app == nil && (said.contains("godot") || App.godot.matches(bundle)) {
            let positive = projectOnly.replace(said, "")
            let local = localSuffix.replace(godotName.replace(Self.local(positive), ""), "")
            let command = hitPlay.replace(playing.replace(local, ""), "play ")
            if App.godot.matches(bundle), WordSense.match(positive, [playProject]) != nil { return .menu(.godot, "Run", "Run Project") }
            if let noun = run.full(command)?[1], positive == said || noun == "project" || noun == "game" || noun == "game project" {
                return .menu(.godot, "Run", noun == "scene" ? "Run Current Scene" : "Run Project")
            }
        }
        return nil
    }

    // The planner may describe a known operation as a menu path, shortcut,
    // or generic PC command. Use the same full AX read and one-shot proof as
    // the local route. Never turn an unknown menu into a guessed shortcut.
    private static let compound = Rule(#"\b(?:and|then|after|before|if|unless|until|twice|again|repeat|another window|other window)\b"#)
    static func proposed(_ step: Step, for goal: String, on screen: Screen) -> FrontCommand? {
        guard !screen.isBrowser, ["menu", "pc", "key"].contains(step.act),
              !goal.contains(where: { "\"“”‘`".contains($0) }) else { return nil }
        let words = Words.joined(Reflexes.revised(goal) ?? goal)
        guard !negative.has(words), !compound.has(words) else { return nil }
        let nouns = Set(words.split(separator: " "))
        if App.terminal.matches(screen.bundle), nouns.contains("tab"), addsTerminalTab(step) {
            return .menu(.terminal, "Shell", "New Tab")
        }
        guard step.act == "menu" else { return nil }
        let path = step.strings("path")
        switch screen.bundle {
        case App.xcode.bundleID where path == ["Product", "Build"] && nouns.contains("build"):
            return .menu(.xcode, "Product", "Build")
        case App.blender.bundleID where path == ["Render", "Render Image"] && nouns.contains("render") && !nouns.contains("animation"):
            return .menu(.blender, "Render", "Render Image")
        case App.pages.bundleID where path == ["Edit", "Find", "Find…"] && nouns.contains("find"):
            return .menu(.pages, "Edit", "Find")
        case App.keynote.bundleID where path == ["Play", "Play Slideshow"] && !nouns.isDisjoint(with: ["slideshow", "presentation"]):
            return .menu(.keynote, "Play", "Play Slideshow")
        default: return nil
        }
    }

    var item: String {
        switch self {
        case .menu(_, _, let name), .playback(let name, _): return name
        }
    }

    /// Look for a unique control in either state, including players that
    /// advertise their single-key shortcut. Two players are ambiguous.
    private func player(_ s: Screen) throws -> (row: Row, requested: Bool) {
        guard case .playback(let action, let other) = self, s.isBrowser, !s.partial,
              !s.url.isEmpty, s.currentPage == s.url else { throw Trouble("I couldn't verify a complete page and its video controls") }
        let key = action == "Mute" || action == "Unmute" ? "m" : "k"
        func labels(_ title: String) -> Set<String> {
            let word = title.lowercased()
            return [word, word + " (\(key))", word + " video", word + " video (\(key))"]
        }
        let wanted = labels(action), opposite = labels(other)
        let buttons = s.rows.filter { $0.web && $0.kind == .button && (wanted.contains($0.label.flat.lowercased()) || opposite.contains($0.label.flat.lowercased())) }
        guard buttons.count == 1, let button = buttons.first, button.enabled else {
            throw Trouble("I couldn't identify just one available \(action) or \(other) button. I left the media key alone")
        }
        return (button, wanted.contains(button.label.flat.lowercased()))
    }

    /// nil means the player already offers the opposite action.
    func target(_ s: Screen) throws -> Step? {
        switch self {
        case .playback:
            let control = try player(s)
            return control.requested ? Step(["do": "click", "id": control.row.id]) : nil
        case .menu(let app, let menu, let item):
            guard app.matches(s.bundle), !s.isBrowser else { throw Trouble("Bring the \(app.rawValue) window you want to the front first") }
            let parent = app == .pages ? [menu, "Find"] : [menu]
            let paths = s.menuCommands().filter {
                $0.dropLast().elementsEqual(parent) && $0.last?.trimmingCharacters(in: CharacterSet(charactersIn: "….")) == item
            }
            if paths.count == 1 { return Step(["do": "menu", "path": paths[0]]) }
            // Terminal opens a list of profiles there. The one with the usual shortcut is the user's own.
            if paths.isEmpty, app == .terminal, let own = s.command(Chord([.cmd], item == "New Tab" ? "t" : "n")), own.count == 3, own.starts(with: [menu, item]) {
                return Step(["do": "menu", "path": own])
            }
            if paths.isEmpty, app == .godot, !s.partial {
                let key = item == "Run Project" ? "F5" : "F6"
                let buttons = s.rows.filter { !$0.web && $0.kind == .button && ($0.label == item || $0.label == "\(item) (\(key))") }
                if buttons.count == 1, buttons[0].enabled { return Step(["do": "click", "id": buttons[0].id]) }
            }
            throw Trouble("I couldn't identify a unique \(item) command in \(app.rawValue). Check Accessibility and the app's menus")
        }
    }

    /// Evidence must describe the requested change, not merely a different
    /// title, a repaint, or the absence of an error from AXPress.
    func proof(_ s: Screen, id: Int?) -> (() -> String?)? {
        switch self {
        case .playback(let action, let other):
            return {
                guard let control = try? self.player(s), control.row.id == id, !control.requested else { return nil }
                return "The player changed from \(action) to \(other)."
            }
        case .menu(.terminal, _, "New Tab"):
            let original = Set(s.tabs.map(\.id))
            // A window with one tab shows no tabs at all.
            guard !s.partial else { return nil }
            return {
                let now = s.tabs
                guard !s.partial, now.count == max(1, original.count) + 1, original.isSubset(of: now.map(\.id)),
                      now.filter({ $0.selected == true }).count == 1,
                      now.contains(where: { $0.selected == true && !original.contains($0.id) }) else { return nil }
                return "A new Terminal tab is selected."
            }
        case .menu(.godot, _, _):
            func running() -> Bool {
                s.rows.contains { $0.kind == .button && !$0.web && $0.enabled && ["Stop Running Project", "Stop Running Project (F8)"].contains($0.label) }
            }
            guard !s.partial, !running() else { return nil }
            return { !s.partial && running() ? "Godot now shows Stop Running Project." : nil }
        case .menu(.pages, _, _):
            let before = s.focused()?.id
            guard !s.partial else { return nil }
            return {
                guard !s.partial, let box = s.focused(), box.id != before, box.enabled, !box.web,
                      box.kind == .field, ["find", "find text"].contains(Words.joined(box.name)) else { return nil }
                return "Find has focus in Pages."
            }
        case .menu(let app, _, _) where app == .keynote || app == .blender || app == .xcode:
            let label = app == .keynote ? "Exit Slideshow" : app == .xcode ? "Build Succeeded" : "Render Result"
            func visible() -> Bool {
                s.rows.contains { !$0.web && $0.enabled && $0.kind == (app == .keynote ? .button : .text) && $0.label == label }
            }
            guard !s.partial, !visible() else { return nil }
            return { !s.partial && visible() ? "\(app.rawValue) now shows \(label)." : nil }
        case .menu(.code, _, "New Terminal"):
            let before = Set(s.rows.map(\.id))
            guard !s.partial else { return nil }
            return {
                guard !s.partial, let box = s.focused(), box.kind.holdsText, !before.contains(box.id),
                      ["terminal", "terminal input"].contains(Words.joined(box.label)) else { return nil }
                return "A new terminal input has focus in VS Code."
            }
        default: return nil
        }
    }
}
