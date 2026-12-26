import Foundation
import Testing
@testable import TerpCore

@Suite struct HandsPaneTests {
    @Test func theNameFollowsTheSystem() {
        for v in [(26, 0), (26, 5)] { #expect(HandsPane.name(v.0, v.1) == "Accessibility") }
        for v in [(27, 0), (27, 2)] { #expect(HandsPane.name(v.0, v.1) == "Device Control and Data Access") }
        for v in [(27, 3), (27, 4), (28, 0)] { #expect(HandsPane.name(v.0, v.1) == "System & App Protection Override") }
        #expect(HandsPane.turnOn("TerpPilot", bundled: true, HandsPane.name(27, 2)) == "Turn on TerpPilot in System Settings › Privacy & Security › Device Control and Data Access.")
    }
    /// From 27.3 on there is nothing to turn on until the user has put the app into the list.
    @Test func theNewestPageSaysToAddIt() {
        let new = HandsPane.name(27, 3), t = HandsPane.hint("TerpPilot", new)
        #expect(HandsPane.turnOn("TerpPilot", bundled: true, new) == "Add TerpPilot with + in System Settings › Privacy & Security › System & App Protection Override.")
        #expect(t.contains("Press +") && t.contains("Choose Apps") && t.contains("Remove the old entry"))
        let next = HandsPane.Recovery(URL(fileURLWithPath: "/Applications/TerpPilot.app"), named: "TerpPilot", reach: .none, asked: false, pane: new)
        #expect(!next.prompt && next.hint == t)
    }
    @Test func aSourceBuildNamesTheTerminal() {
        let t = HandsPane.help("TerpPilot", bundled: false, .none, "Accessibility")
        #expect(t.contains("terminal") && !t.contains("Turn on TerpPilot"))
        let source = HandsPane.Recovery(URL(fileURLWithPath: "/build/debug"), named: "TerpPilot", reach: .none, asked: false, pane: "Accessibility")
        #expect(source.app == nil && source.hint == nil && !source.prompt)
    }
    @Test func onceAllowedThereIsNothingToTurnOn() {
        for bundled in [true, false] { #expect(!HandsPane.help("TerpPilot", bundled: bundled, .all, "Accessibility").lowercased().contains("turn")) }
    }
    @Test func theRunningCopyIsAvailableEvenBeforeAllow() throws {
        let copy = URL(fileURLWithPath: "/Other Folder/TerpPilot 2.app")
        for asked in [false, true] {
            let next = HandsPane.Recovery(copy, named: "TerpPilot", reach: .none, asked: asked, pane: HandsPane.name(26, 4))
            #expect(next.app == copy)
            #expect(next.prompt == !asked)
            let hint = try #require(next.hint)
            #expect(hint.contains("not in the list, add it with +"))
            #expect(hint.contains("Already on? Quit and reopen") && hint.contains("Remove the old entry (−), add this copy (+)"))
        }
    }
    @Test func chosenAppsDoNotGetStaleEntryAdvice() {
        let copy = URL(fileURLWithPath: "/Applications/TerpPilot.app")
        let some = HandsPane.Recovery(copy, named: "TerpPilot", reach: .some, asked: false)
        #expect(some.app == copy && some.hint == nil && !some.prompt)
        #expect(HandsPane.help("TerpPilot", bundled: true, .some).contains("Choose Apps"))
        let all = HandsPane.Recovery(copy, named: "TerpPilot", reach: .all, asked: true)
        #expect(all.app == nil && all.hint == nil && !all.prompt)
    }
}
