import Foundation

/// "Change Monday to Thursday": other words in the text with the cursor. Only what stands there word for word, so nothing is guessed and no model is needed.
public struct WordingKnack: Knack {
    public init() {}
    public let acts: Set<String> = ["swap"]
    public let guide = #"""
    {"do":"swap","from":"Monday","to":"Thursday"}   other words in the text where the cursor is. "all":true for every place
    """#
    /// Whether it is about the text only the window can tell, so `Reflexes.find` asks `Wording.heard` itself.
    public func asked(_ said: String, _ text: String) -> [String: String]? { nil }
    public func told(_ step: Step) -> String { "Changed “\((step.string("from") ?? "").flat.cut(40))” to “\((step.string("to") ?? "").flat.cut(40))”" }
    public func serve(_ step: Step, _ m: Moment) throws -> String {
        guard let s = m.screen, let from = step.string("from"), !from.flat.isEmpty, let to = step.string("to") else { throw Trouble("swap needs from and to") }
        try m.check()
        let back = try s.swap(from, to, all: step.bool("all") || step.string("all") == "yes")
        m.keep(back)
        return ""
    }
}

enum Wording {
    private static let order = Rule(#"^(?:(?:please|can you|could you|would you|now|and|then|just) )*(?:change|replace|swap|correct)(?: the words?)? (.+?) (?:to|with|for|by) (.+?)( everywhere| in (?:all|every) places?| throughout)?(?:,? (?:please|for me|thanks|thank you))?\s*[.!]?$"#, .caseInsensitive)
    /// These are settings of the Mac, whatever else the text says.
    private static let setting = Rule(#"^(?:(?:the|my) )?(?:volume|brightness|language|voice|speed|screen|tab|window|app|browser|brain|model|settings?)\b|^(?:this|that|it|these|those|them)$"#, .caseInsensitive)
    private static let signs = CharacterSet(charactersIn: " \"“”„‘’'")
    static func heard(_ text: String) -> (from: String, to: String, all: Bool)? {
        guard text.count < 300, !text.contains("\n"), let m = order.full(text.trimmingCharacters(in: .whitespaces)), let a = m[1]?.trimmingCharacters(in: signs), let b = m[2]?.trimmingCharacters(in: signs),
              !a.isEmpty, !b.isEmpty, a != b, a.split(separator: " ").count <= 8, !setting.has(a), !Reflexes.goesOn(text) else { return nil }
        return (a, b, m[3] != nil)
    }
    /// Whole words only: "art" does not stand in "start". Written the same first, and in any case only if there is none.
    static func places(of words: String, in text: NSString) -> [NSRange] {
        guard !words.isEmpty else { return [] }
        func all(_ how: NSString.CompareOptions) -> [NSRange] {
            var out: [NSRange] = [], at = 0
            while at < text.length {
                let r = text.range(of: words, options: how, range: NSRange(location: at, length: text.length - at))
                guard r.location != NSNotFound, r.length > 0 else { break }
                let a = r.location > 0 ? text.substring(with: text.rangeOfComposedCharacterSequence(at: r.location - 1)) : "", b = NSMaxRange(r) < text.length ? text.substring(with: text.rangeOfComposedCharacterSequence(at: NSMaxRange(r))) : ""
                func joins(_ x: String, _ mine: Character?) -> Bool { x.first.map { $0.isLetter || $0.isNumber } ?? false && mine.map { $0.isLetter || $0.isNumber } ?? false }
                if !joins(a, words.first), !joins(b, words.last) { out.append(r) }
                at = NSMaxRange(r)
            }
            return out
        }
        let same = all([])
        return same.isEmpty ? all(.caseInsensitive) : same
    }
    /// Spoken words come in small letters. What began with a capital keeps one.
    static func fitted(_ new: String, for old: String, said: String) -> String {
        guard old != said, old.first?.isUppercase == true, new == new.lowercased(), let c = new.first else { return new }
        return c.uppercased() + new.dropFirst()
    }
}
