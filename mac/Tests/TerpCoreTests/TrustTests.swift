import ApplicationServices
import Foundation
import Testing
@testable import TerpCore

@Suite struct TrustTests {
    @Test func oneAppIsNotEveryApp() {
        #expect(Trust.reach(any: true, all: false) == .some)
        #expect(Trust.reach(any: true, all: true) == .all)
        #expect(Trust.reach(any: true, all: nil) == .all)             // a macOS that does not tell apps apart
        for all in [true, false, nil] { #expect(Trust.reach(any: false, all: all) == .none) }
    }
    /// Whatever this Mac allows, the two ways of asking agree, and an app without a name is no reason to say no.
    @Test func itAgreesWithMacOS() {
        #expect((Trust.reach == .none) == !AXIsProcessTrusted())
        #expect(Trust.covers("") == AXIsProcessTrusted())
        if Trust.reach != .some { #expect(Trust.covers("com.apple.finder") == AXIsProcessTrusted()) }
    }
    @Test func appleConstantsAreFoundByName() {
        #expect(Trust.constant("kAXTrustedCheckOptionPrompt") == kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String)
        #expect(Trust.constant("kAXTrustedCheckOptionOfNoMacos") == nil)
    }
    @Test func itSaysWhichAppAndWhere() {
        let some = Trust.why("Notes", any: true, HandsPane.name(27, 3)), none = Trust.why("Notes", any: false, HandsPane.name(26, 0))
        #expect(some.contains("some apps only") && some.contains("Notes is not one of them") && some.contains("System & App Protection Override"))
        #expect(none.contains("does not let Terp work in Notes yet") && none.contains("Privacy & Security, Accessibility"))
        #expect(Trust.why("", any: false).contains("other apps"))
        #expect(HandsPane.help("TerpPilot", bundled: true, .some, HandsPane.name(27, 3)).contains("some apps only"))
    }
}
