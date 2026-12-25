import Foundation
import Testing
@testable import TerpCore

@Suite struct HandsPaneTests {
    @Test func theNameFollowsTheSystem() {
        #expect(HandsPane.name(split: false) == "Accessibility")
        #expect(HandsPane.name(split: true) == "System & App Protection Override")
        #expect(HandsPane.turnOn("TerpPilot", bundled: true, HandsPane.name(split: true)) == "Turn on TerpPilot in System Settings › Privacy & Security › System & App Protection Override.")
    }
    @Test func aSourceBuildNamesTheTerminal() {
        let t = HandsPane.help("TerpPilot", bundled: false, on: false, "Accessibility")
        #expect(t.contains("terminal") && !t.contains("Turn on TerpPilot"))
    }
    @Test func onceAllowedThereIsNothingToTurnOn() {
        for bundled in [true, false] { #expect(!HandsPane.help("TerpPilot", bundled: bundled, on: true, "Accessibility").lowercased().contains("turn")) }
    }
    @Test func theHintCoversBothCases() {
        let t = HandsPane.hint("TerpPilot")
        #expect(t.contains("not in the list, add it with +") && t.contains("remove it first"))
    }
}
