import Foundation
import Testing
@testable import TerpCore

@Suite struct OpenTargetRedTests {
    @Test func openAppAloneMustNotCountAsDoneForAFile() async {
        let finder = Fake([]); finder.app = "Finder"; finder.bundle = "com.apple.finder"; finder.title = "Office"
        let textEdit = Fake([Row(id: 1, kind: .area, label: "text", value: "eggs\nflour\nsugar")])
        textEdit.app = "TextEdit"; textEdit.bundle = "com.apple.TextEdit"; textEdit.title = "Untitled"
        let d = Desk(finder)
        d.possible = [finder, textEdit]
        let (p, _) = pilot(d, [#"{"do":"open","app":"TextEdit","say":"Opening draft.txt"}"#])
        let out = await p.run("Open draft.txt in whatever app normally opens it.")
        #expect(out?.status != .done, "False done: \(out?.say ?? "")")
    }
}
