import Foundation
import Testing
@testable import TerpCore

@Suite struct WordSenseTests {
    @Test func everyShippedExampleHasDistinguishingWords() {
        let parts = WordSense.shared + FrontCommand.examples + Project.examples + LayoutsKnack.sides + [BrowsingKnack.tabCount]
        for part in parts {
            for sample in part.invalidExamples { Issue.record("\(part.key): no distinguishing words in '\(sample)'") }
        }
    }

    @Test func incompleteExamplesNeverBecomeCommands() {
        let part = WordSense("heading", ["list the headings", "the", "how do I list headings", "stop"],
                             ignore: "the all", reject: "^stop$", groups: [("ask", "list|show")])
        #expect(part.invalidExamples == ["the", "how do I list headings", "stop"])
        for text in ["all", "the", "stop", "how do I list headings", "show headings and send", "show two headings"] {
            #expect(WordSense.match(text, [part]) == nil, "\(text)")
        }
        #expect(WordSense.match("show all the headings", [part]) == "heading")
        let other = WordSense("another", ["show headings"], groups: [])
        #expect(WordSense.match("show headings", [part, other]) == nil)
        #expect(WordSense.match("show headings", [other, part]) == nil)
        for bad in [WordSense("a", ["show headings"], reject: "(", groups: []),
                    WordSense("b", ["show headings"], groups: [("verb", "(show)")])] {
            #expect(bad.invalidExamples == ["show headings"])
            #expect(WordSense.match("show headings", [bad]) == nil)
        }
    }

    @Test func tabCountNotInstructionsOrAnExtraStep() {
        for text in ["how many tabs do I have open", "Hey TerpPilot, how many tabs do I have um open?"] {
            #expect(WordSense.match(text, [.tabkeeper]) == "tabkeeper")
            #expect(Knacks.asked(text)?["act"] == "count tabs")
        }
        for text in ["How do I count tabs?", "Do I count tabs?", "Count two tabs", "Count tabs and close them", "Count tabs in all windows"] {
            #expect(WordSense.match(text, [.tabkeeper, BrowsingKnack.tabCount]) == nil, "\(text)")
        }
    }

    // Also compare the Windows-only choices, without enabling those actions on macOS.
    // python3 Support/word_examples.py --check > /tmp/word-examples.json
    // WORD_EXAMPLES=/tmp/word-examples.json swift test --filter WordSenseTests
    private struct Part: Decodable {
        struct Check: Decodable { let sample, phrase: String; let terms: [String] }
        let key, ignore, omit, reject: String
        let groups: [[String]], checks: [Check]
    }
    @Test(.enabled(if: ProcessInfo.processInfo.environment["WORD_EXAMPLES"] != nil))
    func sameAsWindows() throws {
        let path = try #require(ProcessInfo.processInfo.environment["WORD_EXAMPLES"])
        let parts = try JSONDecoder().decode([Part].self, from: Data(contentsOf: URL(fileURLWithPath: path)))
        try #require(!parts.isEmpty)
        for part in parts {
            try #require(part.groups.allSatisfy { $0.count == 2 }, "\(part.key): expected group name and pattern")
            let choice = WordSense(part.key, part.checks.map(\.sample), ignore: part.ignore, omit: part.omit, reject: part.reject,
                                   groups: part.groups.map { ($0[0], $0[1]) })
            for check in part.checks {
                let phrase = WordSense.phrase(check.sample)
                #expect(phrase == check.phrase, "\(part.key): \(check.sample)")
                #expect(choice.signature(phrase) == Set(check.terms), "\(part.key): \(check.sample)")
                #expect(WordSense.match(check.sample, [choice]) == part.key, "\(check.sample)")
            }
        }
        print("Windows parity:", parts.count, "choices,", parts.reduce(0) { $0 + $1.checks.count }, "examples")
    }
}
