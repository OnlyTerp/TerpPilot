import Foundation
import Testing
@testable import TerpCore

private let spaces = ["Desktop", "Brave Browser & Safari", "Code", "Notes", "Calendar", "Brave Browser"]

extension Desk: SpaceSwitching {
    func switchSpace(_ request: NamedSpace) throws {
        guard let i = request.index(in: spaces, current: 1) else { throw Trouble("No unique tile") }
        did.append("space " + spaces[i])
    }
}

struct NamedSpaceTests {
    private let open: Set<String> = ["brave browser", "safari", "code", "notes", "calendar", "home", "slack"]
    private func parse(_ goal: String) -> NamedSpace? { NamedSpace.request(goal, running: open.contains) }
    private func ordinary() -> Desk {
        let d = Desk(Fake([])); d.running = open; d.apps.formUnion(open.union(["brave"])); return d
    }

    @Test func exactSpaceBeatsSplitView() throws {
        for goal in ["Go to the Brave Browser Space", "Switch to the Brave desktop",
                     "Switch to the desktop labeled Brave Browser", "Switch screens to Brave",
                     "Go to the desktop called Brave Browser, not Brave Browser and Safari",
                     "Go to the screen that is called Brave Browser, not the one with Safari"] {
            let request = try #require(parse(goal))
            #expect(request.index(in: spaces, current: 1) == 5)
            #expect(request.index(in: spaces.reversed(), current: nil) == 0)
            #expect(request.index(in: Array(spaces.dropLast()), current: nil) == nil)
            #expect(request.index(in: spaces + ["Brave Browser"], current: nil) == nil)
        }
    }

    @Test func otherRequiresIdentifiableCurrentSpace() throws {
        let request = try #require(parse("Go to the other Brave Browser Space"))
        #expect(request.index(in: spaces, current: 1) == 5)
        #expect(request.index(in: spaces, current: 5) == 1)
        #expect(request.index(in: spaces, current: 2) == nil)
        #expect(request.index(in: spaces, current: nil) == nil)
        #expect(request.index(in: spaces + ["Brave Browser"], current: 1) == nil)
    }

    @Test func routeBeforeSplittingAndFileSearch() async {
        for (goal, target) in [("Go to the other Brave Browser Space", spaces[5]),
                               ("Switch to the Brave Browser & Safari Space", spaces[1]),
                               ("Go to the desktop labeled Brave Browser, not Brave Browser and Safari", spaces[5]),
                               ("Go to the screen named Calendar", spaces[4])] {
            let desk = ordinary()
            let (p, model) = pilot(desk, [])
            let preview = await p.run(goal, quick: true, direct: true)
            #expect(preview == nil && desk.did.isEmpty)
            let outcome = await p.run(goal, direct: true)
            #expect(outcome?.status == .done)
            #expect(desk.did == ["space " + target])
            #expect(model.asked.isEmpty)
        }
    }

    @Test func noFallbackOrIndirectExecution() async {
        for (goal, direct, guest) in [("Do not go to the desktop labeled Brave Browser and Safari", true, false),
                                       ("Go to the desktop called Desktop 9", true, false),
                                       ("Switch to the Space named Code", false, false),
                                       ("Switch to the Space named Code", true, true)] {
            let desk = ordinary()
            let (p, model) = pilot(desk, [])
            let result = await p.run(goal, guest: guest, direct: direct)
            #expect(result?.status == .ask || result?.status == .fail)
            #expect(desk.did.isEmpty && model.asked.isEmpty)
        }
    }

    @Test func normalCommandsUnaffected() {
        for goal in ["Open Brave Browser", "Go to my Desktop", "Search my desktop for Brave Browser",
                     "Go to the other tab", "Switch to the other window", "Switch to full screen",
                     "Show me how to switch to the Brave Browser Space", "Go to the next tab"] {
            #expect(parse(goal) == nil)
        }
        #expect(NamedSpace.request("Go to the Brave Browser Space", running: { _ in false }) == nil)
    }

    // Most people have Brave in an ordinary desktop: no tile bears its name.
    @Test func anAppByItsNameIsStillTheApp() async {
        for goal in ["Switch to Brave", "Go to Brave Browser", "Take me to Brave", "Switch to Notes"] {
            let desk = ordinary()
            let (p, _) = pilot(desk, [])
            let outcome = await p.run(goal, direct: true)
            #expect(outcome?.status == .done && desk.did.count == 1 && desk.did.first?.hasPrefix("open ") == true, "\(goal): \(desk.did)")
        }
        for goal in ["Go to Brave and Safari", "Go to the other Brave Browser", "Go to Brave, not Safari", "Don't go to Brave"] {
            #expect(parse(goal) == nil, "\(goal)")
        }
    }

    @Test func spacesAndScreensInsideAnAppStayWithIt() {
        for goal in ["Go to the space called Marketing", "Go to the screen called Settings", "Go to the home screen",
                     "Switch to my home desktop", "Go to the desktop", "Go to the desktop folder called Notes",
                     "Open the Work folder", "Switch to my notes", "Don't go to the space called Marketing"] {
            #expect(parse(goal) == nil, "\(goal)")
        }
        #expect(parse("Go to the space called Desktop 2") == NamedSpace(name: "desktop 2", other: false))
        #expect(parse("Go to the Mission Control space called Budget") == NamedSpace(name: "budget", other: false))
    }

    @Test func permissionIsRequiredBeforeInspectingTheDesktop() {
        var checked = false
        #expect(throws: Trouble.self) {
            try MissionControl.select(NamedSpace(name: "notes", other: false), permitted: false) { checked = true }
        }
        #expect(!checked)
    }

    @Test func localizedDescriptionsCannotOverrideATitleOrBreakATie() throws {
        let request = try #require(parse("Go to the Brave Browser Space"))
        for description in ["Zum Vollbild Brave Browser wechseln", "Quitter vers Brave Browser en plein écran",
                            "Salir a pantalla completa Brave Browser", "Passa a Brave Browser a tutto schermo",
                            "全画面の Brave Browser に移動"] {
            let exact = MissionControl.label(title: "Brave Browser", description: description)
            #expect(request.index(in: ["Desktop", exact], current: 0) == 1)
            #expect(request.index(in: [exact, exact], current: nil) == nil)
            let translated = MissionControl.label(title: nil, description: description)
            #expect(request.index(in: ["Desktop", translated], current: 0) == nil)
        }
    }

    @Test func visibleFramesAndLabels() {
        let display = CGRect(x: 0, y: 0, width: 1400, height: 900)
        let left = MissionControl.Window(name: "Brave Browser", frame: CGRect(x: 0, y: 0, width: 695, height: 900))
        let right = MissionControl.Window(name: "Safari", frame: CGRect(x: 705, y: 0, width: 695, height: 900))
        #expect(MissionControl.layout([right, left], on: display) == "brave browser and safari")
        #expect(MissionControl.layout([left], on: display) == nil)
        #expect(MissionControl.layout([.init(name: "Brave Browser", frame: display)], on: display) == "brave browser")
        #expect(MissionControl.label(title: nil, description: "Exit to full screen Brave Browser") == spaces[5])
        #expect(MissionControl.label(title: spaces[1], description: nil) == spaces[1])
    }
}
