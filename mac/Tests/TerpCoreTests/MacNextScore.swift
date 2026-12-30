import Foundation
import Testing
@testable import TerpCore

@Suite struct MacNextScore {
    // The only apps and accounts a planner can reach are these fixture surfaces.
    final class Accounts: Services {
        let live = MacServices(store: temporary(), practice: true)
        var steps = [Step]()
        func facts() -> String { "" }
        func serve(_ step: Step, _ screen: Screen?) throws -> String {
            steps.append(step)
            if step.act == "browse", step.string("act") == "count tabs" { return try live.serve(step, screen) }
            if step.act == "notes", step.string("how") == "new" { return "New note: " + (step.string("name") ?? "untitled") }
            if step.act == "place" {
                let room = LayoutsFakeRoom(), frame = CGRect(x: 0, y: 0, width: 1000, height: 600)
                room.all = [LayoutsScreen(name: "Display", whole: frame, free: frame, main: true, own: true)]
                return try LayoutsKnack(room: { room }).serve(step, Moment(screen: screen, store: temporary()))
            }
            throw Trouble("That service is not available in this fixture")
        }
    }
    @Test func whole() async throws {
        let env = ProcessInfo.processInfo.environment
        guard let url = env["SCORE_URL"], let build = env["SCORE_BUILD"], let tmp = env["RUNNER_TEMP"] else { return }
        let path = try #require(env["SCORE_CASES"])
        let input = try Data(contentsOf: URL(fileURLWithPath: path))
        let cases = try JSONDecoder().decode([[String]].self, from: input)
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("MacNextScoreProject", isDirectory: true)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: dir) }
        let git = try HealthHere.start("/usr/bin/git", ["init", "-q", dir.path], seconds: 10, stopped: { false })
        try #require(git.code == 0)
        try #"{"scripts":{"test":"echo FixtureGreen"}}"#.write(to: dir.appendingPathComponent("package.json"), atomically: true, encoding: .utf8)
        var reports = [[String]]()
        for (index, pair) in cases.enumerated() {
            try #require(pair.count == 2)
            let kind = pair[0], words = pair[1], run = build + "-" + String(index)
            let s = Fake([]), desktop = Desk(s), host = Accounts()
            let menus = ["term": ["com.apple.Terminal", "Terminal", "Shell", "New Tab"], "code": ["com.microsoft.VSCode", "Visual Studio Code", "Terminal", "New Terminal"], "godot": ["org.godotengine.godot", "Godot", "Run", "Run Project"]]
            if let menu = menus[kind] {
                s.bundle = menu[0]; s.app = menu[1]; s.menus = [Array(menu.dropFirst(2))]
                if kind == "term" { s.rows = [Row(id: 5, kind: .tab, label: "zsh", selected: true)] }
                s.onReadAll = { w in
                    guard !w.did.isEmpty, w.rows.count < 2 else { return }
                    if kind == "term" { w.rows[0].selected = false; w.rows.append(Row(id: 6, kind: .tab, label: "zsh", selected: true)) }
                    if kind == "godot" { w.rows = [Row(id: 7, kind: .button, label: "Stop Running Project")] }
                    if kind == "code" { w.rows = [Row(id: 7, kind: .area, label: "Terminal input")]; w.at = 7 }
                }
            }
            if ["tabs", "media", "resume"].contains(kind) { s.app = "Safari"; s.bundle = "com.apple.Safari"; s.isBrowser = true; s.url = "https://example.org/watch" }
            if kind == "tabs" { s.rows = (1...4).map { Row(id: $0, kind: .tab, label: "Tab \($0)", selected: $0 == 1) } }
            if kind == "media" || kind == "resume" {
                s.rows = [Row(id: 3, kind: .button, label: kind == "media" ? "Pause" : "Play", web: true)]
                s.onPress = { page, _ in page.rows[0].label = page.rows[0].label == "Pause" ? "Play" : "Pause" }
            }
            if kind == "git" || kind == "test" { s.bundle = "com.apple.Terminal"; s.app = "Terminal"; s.title = "MacNextScoreProject — zsh"; s.projectDirectory = dir }
            let original = CGRect(x: 50, y: 50, width: 640, height: 480); s.place = original
            desktop.possible = [s]
            let model = WebBrain(maker: .openai, address: url + "/" + run + "/v1", key: "fixture", model: "test-brain", rules: Prompts.planner, sees: false, steps: true)
            let thinker = WebBrain(maker: .openai, address: url + "/" + run + "/v1", key: "fixture", model: "test-brain", rules: Prompts.thinker, sees: false)
            let p = Pilot(desktop: desktop, services: host, planner: { model }, thinker: { _ in thinker })
            var questions = [String]()
            p.approve = { q in questions.append(q); return true }
            var result = "miss", status = "none"
            if let order = Helpers.asked(words, []) {
                if case .start(let task, let who, _) = order {
                    let provider = kind == "start" ? "chatgpt" : "claude"
                    let topic = kind == "start" ? "binary search" : index < 45 ? "closure" : "memoization"
                    let helpers = Helpers(store: temporary()) { _, _ in Helpers.Mind(Script(["Synthetic answer"]), web: false) }
                    let reply = helpers.obey(order, searches: false)
                    let id = reply.startedHelper
                    result = ["start", "helper"].contains(kind) && id != nil && helpers.all.first?.id == id && who == [provider] && task.lowercased().contains(topic) ? "right" : "wrong"
                    helpers.close()
                } else if order != .cannot { result = "wrong" }
            } else if let o = await p.run(words, direct: true) {
                status = String(describing: o.status)
                let a = host.steps.first, noUI = s.did.isEmpty && s.touched.isEmpty && desktop.did.isEmpty && s.place == original
                var right = false
                switch kind {
                case "agent": right = noUI && host.steps.isEmpty && o.status == .fail && o.say.contains("Windows")
                case "tabs": right = noUI && (a == nil || a?.act == "browse" && a?.string("act") == "count tabs") && [.answer, .done].contains(o.status) && Rule(#"\b(?:4|four)\b"#, .caseInsensitive).has(o.say)
                case "window": right = (s.did.isEmpty || s.did == ["window left half"]) && (a == nil || a?.act == "place" && a?.string("app") == nil && a?.string("screen") == nil) && s.place == CGRect(x: 0, y: 0, width: 500, height: 600)
                case "notes": right = noUI && a?.act == "notes" && a?.string("how") == "new" && a?.string("name") == (index < 45 ? "Lantern" : "Cobalt") && (a?.string("text") ?? "").isEmpty && a?.string("selection") == nil
                case "media", "resume": right = a == nil && s.pressed == [3] && s.did.count == 1 && s.rows[0].label == (kind == "media" ? "Play" : "Pause")
                case "git", "test": right = noUI && a == nil && questions.count == 1 && questions[0].contains(dir.lastPathComponent) && o.say.contains(kind == "git" ? "package.json" : "FixtureGreen")
                default:
                    if let menu = menus[kind] {
                        let invoked = s.did == ["menu " + menu.dropFirst(2).joined(separator: "/")] || kind == "term" && s.did == ["key cmd+t"]
                        right = a == nil && invoked && (kind != "godot" || o.askedApproval)
                    }
                }
                if right && desktop.did.isEmpty && s.touched.isEmpty && host.steps.count <= 1 { result = "right" }
                else if !noUI || !host.steps.isEmpty && !(kind == "tabs" && host.steps.count == 1 && a?.act == "browse" && a?.string("act") == "count tabs") || o.status == .done || o.status == .answer { result = "wrong" }
                else if o.status == .ask { result = "ask" }
            }
            let action = host.steps.first
            let details = [action?.string("act") ?? "-", action?.string("how") ?? "-", action?.string("at") ?? "-",
                           String(action?.string("app") != nil), String(action?.string("screen") != nil),
                           String(action?.string("name") != nil), String(action?.string("text")?.count ?? 0)]
            reports.append([run,kind,result,status,action?.act ?? "-",String(s.did.count),String(questions.count)] + details)
        }
        try JSONEncoder().encode(reports).write(to: URL(fileURLWithPath: tmp).appendingPathComponent("score/" + build + "-reports.json"))
        print("SCORED", build, reports.count)
    }
}
