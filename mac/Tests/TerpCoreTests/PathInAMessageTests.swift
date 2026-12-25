import Foundation
import Testing
@testable import TerpCore

@Suite struct PathInAMessage {
    private func box(_ name: String, _ value: String) -> Fake {
        let s = Fake([Row(id: 1, kind: .field, label: name, value: value), Row(id: 2, kind: .button, label: "Cancel"), Row(id: 3, kind: .button, label: "Save")])
        s.dialog = ["Edit Message"]; s.at = 1; s.app = "Telegram"; return s
    }
    @Test func aPathInAMessageBoxIsAskedAbout() {
        for m in ["~/Downloads is full, clean it up", "/tmp/notes are up", "/tmp"] {
            #expect(Gate.risk(Step(["do": "key", "keys": "return"]), box("Message", m), typed: nil, spoken: "fix my last message") != nil)
        }
    }
    @Test func aTildeBeforeWordsIsNoPath() {
        #expect(!Gate.isPath("~ hi all")); #expect(!Gate.isPath("~hi all")); #expect(Gate.isPath("~")); #expect(Gate.isPath("~/Desktop/a.txt"))
        #expect(Gate.risk(Step(["do": "key", "keys": "return"]), box("Name", "~ hi all"), typed: nil, spoken: "rename it") != nil)
    }
    @Test func aPathInAFileBoxStillGoesThrough() {
        #expect(Gate.risk(Step(["do": "key", "keys": "return"]), box("Name", "~/Desktop/a.txt"), typed: nil, spoken: "save it") == nil)
    }
}
