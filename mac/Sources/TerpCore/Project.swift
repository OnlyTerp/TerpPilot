import Foundation

/// No text from a window, user or model becomes an argument or a shell program.
/// Unlike `run`, these are direct requests with a directory and a fixed argv.
protocol ProjectRunning: AnyObject {
    func runProject(_ command: Project.Command, in directory: URL) throws -> String
}

enum Project {
    enum Command: String {
        case status = "git status --short --branch", branch = "git branch --show-current"
        case changes = "git diff --stat", ahead = "git log --oneline @{upstream}..HEAD", push = "git push"
        case node = "npm test", swift = "swift test", rust = "cargo test", go = "go test ./...", make = "make test"
        var arguments: [String] { rawValue.split(separator: " ").map(String.init) }
    }
    enum Job { case read(Command), tests(Command?, push: Bool) }
    private static let scope = "the a my this that here for me please now right in on of from inside within current currently local active open front foreground focused working directory folder project project's repo repo's repository repository's terminal terminal's window shell tab session workspace our codebase"
    static let namesTerminal = Rule(#"\b(?:terminal|shell)\b"#, .caseInsensitive)
    private static let location = #"(?:that |which )?(?:i'm|i am|we're|we are|terminal(?: window| tab| session)? is|terminal's|shell is) (?:currently |now )?(?:working |sitting |running |open )?in|(?:that |which )?(?:is )?(?:currently )?open in|in front of me|(?:where )?(?:terminal(?: window| tab| session)?|shell) is (?:currently |now )?(?:pointed(?: at)?|sitting|using)"#
    private static let report = #"(?:and )?(?:tell|show|give|read|report|let) (?:me )?(?:know )?(?:what (?:it says|comes back|you see|you find|happens)|(?:the )?(?:results?|output|outcome)|how (?:it|they) (?:went|go|did)|(?:if|whether) (?:it|they) (?:passes|pass|passed|succeeded))$|(?:i have|i've got) open|that(?:'s| is) open"#
    private static let verbs = #"run|execute|check|check on|show|tell|give|read|display|print|get|fetch the status of|pull up|what's|what is|let me see|find out|do|perform|kick off|start|launch|try|fire up"#
    private static let status = WordSense("status", ["run git status", "git status", "show me the status of this repo"],
        ignore: scope + " git quick summary report", omit: location + "|" + report + #"|local only$|(?:and )?(?:let me know|tell me|show me) (?:what(?:'s| has) changed|whether (?:it's|it is) clean)$"#,
        groups: [("ask", verbs), ("status", "git status|status")])
    private static let tests = WordSense("tests", ["run the tests", "execute the test suite", "test this project", "kick off all the tests"],
        ignore: scope + " full all whole entire automated unit suite set", omit: location + "|" + report,
        groups: [("run", "run|execute|do|start|launch|kick off|fire up|perform|try|trigger|go through|put through"), ("test", "tests|test suite|test|testing")])
    private static let onBranch = Rule(#"(?:(?:can|could) you )?(?:tell me |show me )?(?:which|what)(?:'s| is)?(?: the)?(?: current)?(?: git)? branch(?: name)?(?: (?:am i|i'm|i am|are we|we're|we are) on)?(?: (?:right now|now|currently|here|at the moment))*"#)
    private static let push = Rule(#" (?:and |and then |then )(?:git )?push(?: (?:it|the branch|my changes|this branch))?(?: (?:only )?if (?:they|the tests|everything|it|all tests) (?:all )?(?:pass|passes|succeed|succeeds|are green))?$"#)
    private static let gitScope = Rule(#"\b(?:git|repo|repository)\b"#)
    private static let hasTests = Rule(#"\btests\b|\btest (?:suite|this|the|my|our|project|repo|workspace)\b"#)
    private static let namedTest = Rule(#"\b(npm|swift|cargo|make) tests?\b"#)
    // Only this complete polite opening is unconditional. Keep any further
    // "if" for WordSense to reject, and don't extend this to publication.
    private static let politeRun = Rule(#"^i(?:'d| would) appreciate it if you (?:ran|run|could run|would run) "#)
    static func job(_ goal: String) -> Job? {
        let plain = goal.lowercased().replacingOccurrences(of: "’", with: "'")
        let text = Reflexes.withoutTrailingCourtesy(Words.joined(plain))
        guard !plain.contains(where: { "\"“”‘`;|&/\\$".contains($0) }), !text.isEmpty else { return nil }
        if hasTests.has(text) || namedTest.has(text) {
            let before = push.replace(text, "")
            let requested = namedTest.all(before)
            guard requested.count <= 1 else { return nil }
            let request = before == text ? politeRun.replace(before, "run ") : before
            if WordSense.match(namedTest.replace(request, "tests"), [tests]) != nil {
                let tool = requested.first?[1].flatMap { Command(rawValue: $0 + " test") }
                return .tests(tool, push: before != text)
            }
        }
        if gitScope.has(text), text.contains("status"), WordSense.match(goal, [status]) != nil { return .read(.status) }
        if onBranch.full(text) != nil { return .read(.branch) }
        switch WordSense.phrase(goal) {
        case "which branch am i on", "what branch am i on", "show the current branch", "show my git branch": return .read(.branch)
        case "do i have anything not pushed", "do i have anything unpushed", "show unpushed commits": return .read(.ahead)
        case "show my changes", "show me my changes", "git diff stat", "show git diff stat": return .read(.changes)
        default: return nil
        }
    }
    /// A planner's generic shell runs in the home folder, never the folder
    /// shown by Finder or Terminal. Do not silently substitute that target.
    private static let relative = Rule(#"\b(?:here|terminal|finder|this|current|local|repo|repository|folder|directory|project|workspace)\b"#)
    static func requiresFolder(_ goal: String) -> Bool {
        let text = Words.joined(goal)
        return relative.has(text) && (hasTests.has(text) || namedTest.has(text) || gitScope.has(text) && text.contains("status"))
    }
    static func runner(in dir: URL, named: Command?) -> Command? {
        let markers: [(String, Command)] = [("package.json", .node), ("Package.swift", .swift), ("Cargo.toml", .rust), ("go.mod", .go), ("Makefile", .make)]
        var found: Command?
        for (file, command) in markers where (named == nil || named == command) && FileManager.default.fileExists(atPath: dir.appendingPathComponent(file).path) {
            guard found == nil else { return nil }
            found = command
        }
        return found
    }
    static let examples = [status, tests]

    struct Folder: Equatable {
        let url: URL
        let device, inode: UInt64
    }
    static func directory(_ s: Screen) -> Folder? {
        guard !s.isClosed, let url = s.projectDirectory, url.isFileURL, url.user == nil, url.password == nil,
              ["", "localhost", ProcessInfo.processInfo.hostName.lowercased()].contains(url.host?.lowercased() ?? "") else { return nil }
        let local = url.standardizedFileURL.resolvingSymlinksInPath(), files = FileManager.default
        guard local.path != "/", local.path != files.homeDirectoryForCurrentUser.path,
              !local.path.unicodeScalars.contains(where: { [.control, .format, .lineSeparator, .paragraphSeparator].contains($0.properties.generalCategory) }),
              let attributes = try? files.attributesOfItem(atPath: local.path), attributes[.type] as? FileAttributeType == .typeDirectory,
              let device = attributes[.systemNumber] as? NSNumber, let inode = attributes[.systemFileNumber] as? NSNumber else { return nil }
        return Folder(url: local, device: device.uint64Value, inode: inode.uint64Value)
    }
}
