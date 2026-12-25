import Foundation
import Testing
@testable import TerpCore

// "Look at Chase again" is no word that anything else would ask about, and it opens what the user has shut.

@Suite struct OwnWindowTests {
    private func settings(_ bundle: String) -> Fake {
        let s = Fake([Row(id: 1, kind: .button, label: "Look at Chase again"), Row(id: 2, kind: .checkbox, label: "Pictures of windows", selected: false), Row(id: 3, kind: .popup, label: "Shortcut", value: "Option Space")])
        s.app = "TerpPilot"; s.bundle = bundle
        return s
    }
    private let steps: [Step] = [Step(["do": "click", "id": 1]), Step(["do": "click", "id": 2]), Step(["do": "set", "id": 2, "value": "true"]), Step(["do": "set", "id": 3, "value": "F5"]),
                                 Step(["do": "type", "text": "hello"]), Step(["do": "replace", "text": "hello"]), Step(["do": "key", "keys": "space"]), Step(["do": "key", "keys": "cmd+c"]), Step(["do": "menu", "path": ["File", "Close"]])]

    @Test(arguments: ["com.onlyterp.TerpPilot", "com.onlyterp.terppilot"]) func everythingThereNeedsAYes(_ bundle: String) {
        for step in steps { #expect(Gate.risk(step, settings(bundle), typed: nil) != nil, "\(step)") }
        #expect(Gate.risk(steps[0], settings(bundle), typed: nil)?.contains("Look at Chase again") == true)
        #expect(Gate.risk(steps[3], settings(bundle), typed: nil)?.contains("F5") == true)
    }
    @Test func lookingAroundThereDoesNot() {
        #expect(Gate.risk(Step(["do": "scroll", "where": "down"]), settings("com.onlyterp.TerpPilot"), typed: nil) == nil)
    }
    @Test(arguments: ["test.notes", "", "com.onlyterp.TerpPilotX"]) func otherAppsAreAsBefore(_ bundle: String) {
        for step in [steps[0], steps[1], steps[2], steps[3], steps[7]] { #expect(Gate.risk(step, settings(bundle), typed: nil) == nil, "\(step)") }
    }
}
