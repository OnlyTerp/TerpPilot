import Foundation

/// A proposal for one closed choice, never a parser for names, payloads or permissions.
/// Keep the signature semantics of wordsense.py: order can vary, but every remaining
/// word matters. Match only the parts owned by the current command handler.
struct WordSense: Sendable {
    let key: String
    private let ignore: Set<String>, labels: [String]
    private let reject: NSRegularExpression?, phrases: NSRegularExpression?
    private var signatures = Set<Set<String>>()
    private(set) var invalidExamples = [String]()
    private static let tokens = Rule(#"[\w']+"#)
    static func phrase(_ goal: String) -> String {
        guard !goal.isEmpty, goal.unicodeScalars.count <= 280 else { return "" }
        let lower = Words.mendNames(goal).folding(options: .caseInsensitive, locale: nil).replacingOccurrences(of: "’", with: "'")
        guard !literal.has(lower) else { return "" }
        let text = tokens.all(reason.replace(lower, "")).compactMap { $0[0] }.filter { !hesitates.contains($0) }.joined(separator: " ")
        return suffix.replace(prefix.replace(text, ""), "")
    }
    init(_ key: String, _ examples: [String], ignore: String = "", omit: String = "", reject: String = "", groups: [(String, String)]) {
        self.key = key
        self.ignore = Set(ignore.split(whereSeparator: \.isWhitespace).map(String.init))
        self.reject = reject.isEmpty ? nil : try? NSRegularExpression(pattern: reject)
        let parts = omit.isEmpty ? groups : [("skip", omit)] + groups
        labels = parts.map { "$" + $0.0 }
        let pattern = #"(?<![\w'])(?:"# + parts.map { "(" + $0.1 + ")" }.joined(separator: "|") + #")(?![\w'])"#
        phrases = parts.isEmpty ? nil : try? NSRegularExpression(pattern: pattern)
        // A bad pattern must not disable an exclusion or shift the capture labels.
        guard reject.isEmpty || self.reject != nil, parts.isEmpty || phrases?.numberOfCaptureGroups == parts.count else {
            invalidExamples = examples
            return
        }
        for sample in examples {
            let terms = signature(Self.phrase(sample))
            if terms.isEmpty { invalidExamples.append(sample) }
            else { signatures.insert(terms) }
        }
    }
    func signature(_ text: String) -> Set<String> {
        let range = NSRange(text.startIndex..., in: text)
        guard !text.isEmpty, reject?.firstMatch(in: text, range: range) == nil else { return [] }
        var terms = Set<String>(), start = text.startIndex
        func add(_ words: Substring) {
            for word in words.split(separator: " ") where !ignore.contains(String(word)) { terms.insert(String(word)) }
        }
        for match in phrases?.matches(in: text, range: range) ?? [] {
            guard let span = Range(match.range, in: text),
                  let i = labels.indices.first(where: { match.range(at: $0 + 1).location != NSNotFound }) else { return [] }
            add(text[start..<span.lowerBound])
            if labels[i] != "$skip" { terms.insert(labels[i]) }
            start = span.upperBound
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
