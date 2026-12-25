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
        #expect(t.contains("Press +") && t.contains("Choose Apps") && t.contains("remove it first"))
    }
    @Test func aSourceBuildNamesTheTerminal() {
        let t = HandsPane.help("TerpPilot", bundled: false, .none, "Accessibility")
        #expect(t.contains("terminal") && !t.contains("Turn on TerpPilot"))
    }
    @Test func onceAllowedThereIsNothingToTurnOn() {
        for bundled in [true, false] { #expect(!HandsPane.help("TerpPilot", bundled: bundled, .all, "Accessibility").lowercased().contains("turn")) }
    }
    @Test func theHintCoversBothCases() {
        let t = HandsPane.hint("TerpPilot", "Accessibility")
        #expect(t.contains("not in the list, add it with +") && t.contains("remove it first"))
    }
}
