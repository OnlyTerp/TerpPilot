import Foundation

/// On-device custom words and deterministic word-boundary transcript corrections.
/// Stored locally in settings so Apple SpeechAnalyzer and transcript cleanup recognize personal names and places.
public struct SpeechVocabulary: Codable, Equatable, Sendable {
    public struct Correction: Codable, Equatable, Hashable, Sendable, Identifiable {
        public var wrong: String
        public var right: String
        public var id: String { wrong.lowercased() }

        public init(wrong: String, right: String) {
            self.wrong = wrong
            self.right = right
        }
    }

    public enum Command: Equatable, Sendable {
        case learnWord(String)
        case learnCorrection(wrong: String, right: String)
        case forget(String)
        case list
    }

    public static let maxWordLength = 60
    public static let maxWords = 120
    public static let maxCorrections = 120

    public var words: [String] = []
    public var corrections: [Correction] = []

    public init(words: [String] = [], corrections: [Correction] = []) {
        self.words = []
        self.corrections = []
        for word in words { _ = try? addWord(word) }
        for pair in corrections { _ = try? addCorrection(wrong: pair.wrong, right: pair.right) }
    }

    private struct LossyArray<Element: Decodable>: Decodable {
        let elements: [Element]

        private struct Ignored: Decodable {}

        init(from decoder: Decoder) throws {
            var container = try decoder.unkeyedContainer()
            var decoded: [Element] = []
            while !container.isAtEnd {
                if let item = try? container.decode(Element.self) {
                    decoded.append(item)
                } else {
                    _ = try? container.decode(Ignored.self)
                }
            }
            self.elements = decoded
        }
    }

    public init(from d: Decoder) throws {
        self.init()
        let c = try d.container(keyedBy: CodingKeys.self)
        let decodedWords = (try? c.decode(LossyArray<String>.self, forKey: .words).elements) ?? []
        let decodedCorrections = (try? c.decode(LossyArray<Correction>.self, forKey: .corrections).elements) ?? []
        self = SpeechVocabulary(words: decodedWords, corrections: decodedCorrections)
    }

    /// Trims horizontal whitespace, collapses spacing, strips surrounding quotes, and drops control, newline, default-ignorable, or AppKit PUA scalars.
    public static func clean(_ raw: String) -> String {
        let spaceTrimmed = raw.trimmingCharacters(in: CharacterSet(charactersIn: " "))
        guard !spaceTrimmed.isEmpty else { return "" }
        for scalar in spaceTrimmed.unicodeScalars {
            if CharacterSet.controlCharacters.contains(scalar)
                || CharacterSet.newlines.contains(scalar)
                || scalar.properties.isDefaultIgnorableCodePoint
                || (0xE000...0xF8FF).contains(scalar.value) {
                return ""
            }
        }
        let condensed = spaceTrimmed.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        let quoteChars = CharacterSet(charactersIn: "\"'„“”‚‘’«»")
        let unquoted = condensed.trimmingCharacters(in: quoteChars).trimmingCharacters(in: CharacterSet(charactersIn: " "))
        guard !unquoted.isEmpty, unquoted.count <= maxWordLength else { return "" }
        return unquoted
    }

    /// Prevents vocabulary rules from rewriting speech into approval verdicts or stop words.
    static func isProtectedControlWord(_ text: String) -> Bool {
        let cleaned = clean(text)
        guard !cleaned.isEmpty else { return false }
        if ["allow", "erlauben"].contains(cleaned.lowercased()) { return true }
        let mended = Words.mend(cleaned)
        return Tongue.allCases.contains { $0.verdict(mended, to: mended) != nil || $0.isStop(mended) }
    }

    /// Unique custom terms and correction targets to pass into Apple's SpeechAnalyzer context.
    public var hintWords: [String] {
        var seen = Set<String>()
        var out: [String] = []
        for raw in words + corrections.map(\.right) {
            let term = Self.clean(raw)
            guard !term.isEmpty else { continue }
            if seen.insert(term.lowercased()).inserted {
                out.append(term)
                if out.count == Self.maxWords { break }
            }
        }
        return out
    }

    @discardableResult
    public mutating func addWord(_ raw: String) throws -> String {
        let word = Self.clean(raw)
        guard !word.isEmpty else { throw Down("Enter a word up to \(Self.maxWordLength) characters.") }
        if let existing = words.first(where: { $0.lowercased() == word.lowercased() }) {
            return existing
        }
        guard words.count < Self.maxWords else { throw Down("You can save up to \(Self.maxWords) custom words.") }
        words.append(word)
        return word
    }

    @discardableResult
    public mutating func addCorrection(wrong rawWrong: String, right rawRight: String) throws -> Correction {
        let wrong = Self.clean(rawWrong)
        let right = Self.clean(rawRight)
        guard !wrong.isEmpty, !right.isEmpty else {
            throw Down("Enter both what Terp heard and the right word (up to \(Self.maxWordLength) characters).")
        }
        guard wrong.lowercased() != right.lowercased() else {
            throw Down("The replacement must be different from the heard word.")
        }
        guard !Self.isProtectedControlWord(wrong), !Self.isProtectedControlWord(right) else {
            throw Down("Approval words and Stop cannot be rewritten.")
        }
        let item = Correction(wrong: wrong, right: right)
        if let idx = corrections.firstIndex(where: { $0.wrong.lowercased() == wrong.lowercased() }) {
            corrections[idx] = item
        } else {
            guard corrections.count < Self.maxCorrections else {
                throw Down("You can save up to \(Self.maxCorrections) speech corrections.")
            }
            corrections.append(item)
        }
        if !words.contains(where: { $0.lowercased() == right.lowercased() }), words.count < Self.maxWords {
            words.append(right)
        }
        return item
    }

    @discardableResult
    public mutating func removeWord(_ raw: String) -> Bool {
        let target = Self.clean(raw).lowercased()
        guard !target.isEmpty else { return false }
        let beforeWords = words.count
        let beforeCorrections = corrections.count
        words.removeAll { $0.lowercased() == target }
        corrections.removeAll { $0.wrong.lowercased() == target || $0.right.lowercased() == target }
        return words.count != beforeWords || corrections.count != beforeCorrections
    }

    /// Parses either `wrong -> right` (also `=>`, `→`, `=`) or comma/newline-separated custom words from Settings.
    @discardableResult
    public mutating func addEntry(_ raw: String) throws -> [String] {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { throw Down("Enter a word or a replacement like wrong -> right.") }
        for separator in ["->", "=>", "→", "="] {
            if let range = trimmed.range(of: separator) {
                let left = String(trimmed[..<range.lowerBound])
                let right = String(trimmed[range.upperBound...])
                guard !right.contains(separator) else { throw Down("Enter one replacement per entry: wrong -> right.") }
                let saved = try addCorrection(wrong: left, right: right)
                return ["\(saved.wrong) → \(saved.right)"]
            }
        }
        let parts = trimmed.split { $0 == "," || $0 == ";" || $0.isNewline }.map(String.init)
        guard !parts.isEmpty else { throw Down("Enter a valid word.") }
        var added: [String] = []
        for part in parts where !part.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            added.append(try addWord(part))
        }
        guard !added.isEmpty else { throw Down("Enter a valid word.") }
        return added
    }

    /// Applies saved corrections in a single pass using Unicode word boundaries and longest-match ordering, without crossing line breaks.
    public func apply(_ text: String) -> String {
        guard !corrections.isEmpty, !text.isEmpty else { return text }
        let sorted = corrections.sorted {
            if $0.wrong.count != $1.wrong.count { return $0.wrong.count > $1.wrong.count }
            return $0.wrong.lowercased() < $1.wrong.lowercased()
        }
        let alts = sorted.map { rule -> String in
            let parts = rule.wrong.split(whereSeparator: \.isWhitespace).map { NSRegularExpression.escapedPattern(for: String($0)) }
            return "(" + parts.joined(separator: #"\h+"#) + ")"
        }
        let pattern = #"(?<!\p{L})(?<!\p{N})(?:"# + alts.joined(separator: "|") + #")(?!\p{L})(?!\p{N})"#
        guard let regex = try? NSRegularExpression(pattern: pattern, options: [.caseInsensitive]) else { return text }
        let matches = regex.matches(in: text, range: NSRange(text.startIndex..., in: text))
        guard !matches.isEmpty else { return text }
        let mutable = NSMutableString(string: text)
        for match in matches.reversed() {
            for idx in 1...sorted.count where match.range(at: idx).location != NSNotFound {
                mutable.replaceCharacters(in: match.range, with: sorted[idx - 1].right)
                break
            }
        }
        return mutable as String
    }

    private static let editorNouns: Set<String> = [
        "this", "that", "it", "text", "line", "sentence", "paragraph", "selection", "everything", "all",
        "das", "dies", "diesen", "diese", "dieser", "dieses", "text", "zeile", "satz", "absatz", "auswahl", "alles", "markierung"
    ]
    private static let questionStarts = ["wie ", "was ", "wer ", "wo ", "wann ", "warum ", "welche "]

    private static let deReplace1 = Rule(#"^(?:ersetze|korrigiere)\s+(?:(?:das wort|den begriff|den namen)\s+)?(.+?)\s+(?:durch|zu|mit)\s+(.+)$"#, .caseInsensitive)
    private static let deReplace2 = Rule(#"^wenn ich\s+(.+?)\s+sage(?:,)?\s+meine ich\s+(.+)$"#, .caseInsensitive)
    private static let deReplace3 = Rule(#"^(.+?)\s+(?:heißt|heisst|bedeutet)\s+(.+)$"#, .caseInsensitive)
    private static let deLearn1 = Rule(#"^(?:lerne|merk(?:e)? dir|füge hinzu)\s+(?:das wort|den begriff|den namen)\s+(.+)$"#, .caseInsensitive)
    private static let deLearn2 = Rule(#"^(?:wort|begriff)\s+(.+?)\s+(?:lernen|merken)$"#, .caseInsensitive)
    private static let deForget = Rule(#"^(?:vergiss|entferne|lösche)\s+(?:das wort|den begriff|die korrektur|den namen)\s+(.+)$"#, .caseInsensitive)
    private static let deList = Rule(#"^(?:welche eigenen wörter kennst du|zeige meine eigenen wörter|welche wörter hast du dir gemerkt)$"#, .caseInsensitive)

    private static let enReplace1 = Rule(#"^(?:replace|correct)\s+(?:(?:the word|the term|the name)\s+)?(.+?)\s+(?:with|to)\s+(.+)$"#, .caseInsensitive)
    private static let enReplace2 = Rule(#"^when i say\s+(.+?)(?:,)?\s+i mean\s+(.+)$"#, .caseInsensitive)
    private static let enLearn = Rule(#"^(?:learn|remember|add)\s+(?:the |custom )?(?:word|term|name)\s+(.+)$"#, .caseInsensitive)
    private static let enForget = Rule(#"^(?:forget|remove|delete)\s+(?:the |custom )?(?:word|term|correction|name)\s+(.+)$"#, .caseInsensitive)
    private static let enList = Rule(#"^(?:what custom words do you know|show (?:my )?custom words|list (?:my )?custom words)$"#, .caseInsensitive)

    /// Parses explicit spoken or typed commands for learning, correcting, listing, or forgetting vocabulary entries.
    public static func command(_ text: String, tongue: Tongue) -> Command? {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
            .trimmingCharacters(in: CharacterSet(charactersIn: ".!?"))
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, trimmed.count <= 160 else { return nil }
        let lower = trimmed.lowercased()

        func validPair(_ rawWrong: String, _ rawRight: String) -> (String, String)? {
            let wrong = clean(rawWrong), right = clean(rawRight)
            let wrongTokens = wrong.split(whereSeparator: \.isWhitespace).map { $0.lowercased() }
            let rightTokens = right.split(whereSeparator: \.isWhitespace)
            guard !wrong.isEmpty, !right.isEmpty,
                  wrongTokens.count <= 5, rightTokens.count <= 5 else { return nil }
            guard !wrongTokens.contains(where: { editorNouns.contains($0) }) else { return nil }
            return (wrong, right)
        }

        if tongue == .de {
            if deList.full(trimmed) != nil { return .list }
            for rule in [deReplace1, deReplace2] {
                if let m = rule.full(trimmed), let a = m[1], let b = m[2], let (wrong, right) = validPair(a, b) {
                    return .learnCorrection(wrong: wrong, right: right)
                }
            }
            if !questionStarts.contains(where: { lower.hasPrefix($0) }),
               let m = deReplace3.full(trimmed), let a = m[1], let b = m[2],
               a.split(whereSeparator: \.isWhitespace).count <= 3,
               let (wrong, right) = validPair(a, b) {
                return .learnCorrection(wrong: wrong, right: right)
            }
            for rule in [deLearn1, deLearn2] {
                if let m = rule.full(trimmed), let w = m[1] {
                    let word = clean(w)
                    if !word.isEmpty { return .learnWord(word) }
                }
            }
            if let m = deForget.full(trimmed), let w = m[1] {
                let word = clean(w)
                if !word.isEmpty { return .forget(word) }
            }
        }

        if enList.full(trimmed) != nil { return .list }
        for rule in [enReplace1, enReplace2] {
            if let m = rule.full(trimmed), let a = m[1], let b = m[2], let (wrong, right) = validPair(a, b) {
                return .learnCorrection(wrong: wrong, right: right)
            }
        }
        if let m = enLearn.full(trimmed), let w = m[1] {
            let word = clean(w)
            if !word.isEmpty { return .learnWord(word) }
        }
        if let m = enForget.full(trimmed), let w = m[1] {
            let word = clean(w)
            if !word.isEmpty { return .forget(word) }
        }
        return nil
    }
}
