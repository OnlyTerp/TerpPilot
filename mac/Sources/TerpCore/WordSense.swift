import Foundation

/// A proposal for one closed choice, never a parser for names, payloads or permissions.
/// Keep the signature semantics of wordsense.py: order can vary, but every remaining
/// word matters. Match only the parts owned by the current command handler.
struct WordSense: Sendable {
    private let key: String, ignore: Set<String>, labels: [String]
    private let reject: Rule?, phrases: Rule
    private var signatures = Set<Set<String>>()
    private static let tokens = Rule(#"[\w']+"#)
    static func phrase(_ goal: String) -> String {
        guard !goal.isEmpty, goal.count <= 280 else { return "" }
        let lower = goal.lowercased().replacingOccurrences(of: "’", with: "'")
        guard !literal.has(lower) else { return "" }
        let text = tokens.all(reason.replace(lower, "")).compactMap { $0[0] }.joined(separator: " ")
        return suffix.replace(prefix.replace(text, ""), "")
    }
    init(_ key: String, _ examples: [String], ignore: String = "", omit: String = "", reject: String = "", groups: [(String, String)]) {
        self.key = key
        self.ignore = Set(ignore.split(separator: " ").map(String.init))
        self.reject = reject.isEmpty ? nil : Rule(reject)
        let parts = omit.isEmpty ? groups : [("skip", omit)] + groups
        labels = parts.map { "$" + $0.0 }
        phrases = Rule(#"(?<![\w'])(?:"# + parts.map { "(" + $0.1 + ")" }.joined(separator: "|") + #")(?![\w'])"#)
        for sample in examples {
            let terms = signature(Self.phrase(sample))
            precondition(!terms.isEmpty, "No distinguishing words in \(sample)")
            signatures.insert(terms)
        }
    }
    private func signature(_ text: String) -> Set<String> {
        guard !text.isEmpty, reject?.has(text) != true else { return [] }
        var terms = Set<String>(), start = text.startIndex
        func add(_ words: Substring) {
            for word in words.split(separator: " ") where !ignore.contains(String(word)) { terms.insert(String(word)) }
        }
        for match in phrases.all(text) {
            add(text[start..<match.range.lowerBound])
            if let i = match.groups.dropFirst().firstIndex(where: { $0 != nil }), labels[i - 1] != "$skip" { terms.insert(labels[i - 1]) }
            start = match.range.upperBound
        }
        add(text[start...]); return terms
    }
    static func match(_ goal: String, _ parts: [WordSense]) -> String? {
        let text = phrase(goal)
        guard !text.isEmpty else { return nil }
        var found: String?
        for part in parts where part.signatures.contains(part.signature(text)) {
            if let found, found != part.key { return nil }
            found = part.key
        }
        return found
    }
}
