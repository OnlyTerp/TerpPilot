import Foundation

/// "Change Monday to Thursday": other words in the text with the cursor. Only what stands there word for word, so nothing is guessed and no model is needed.
public struct WordingKnack: Knack {
    public init() {}
    public let acts: Set<String> = ["swap", "select"]
    public let guide = #"""
    {"do":"swap","from":"Monday","to":"Thursday"}  other words in the text with the cursor. "all":true everywhere, "to":"" takes them out
    {"do":"select","text":"Summer party"}  marks words there, before a Format command
    """#
    /// Whether it is about the text only the window can tell, so `Reflexes.find` asks `Wording.heard` itself.
    public func asked(_ said: String, _ text: String) -> [String: String]? { nil }
    /// Words that a page or a brain wants out are shown. The user's own order names them itself.
    public func question(_ step: Step, spoken: String) -> String? {
        guard step.act == "swap", step.string("to")?.flat.isEmpty == true, let from = step.string("from"), !from.flat.isEmpty else { return nil }
        return "Take “\(from.flat.cut(400))” out of the text"
    }
    public func told(_ step: Step) -> String {
        if step.act == "select" { return "Marked “\((step.string("text") ?? "").flat.cut(40))”" }
        if step.string("to")?.flat.isEmpty == true { return "Took out “\((step.string("from") ?? "").flat.cut(40))”" }
        return "Changed “\((step.string("from") ?? "").flat.cut(40))” to “\((step.string("to") ?? "").flat.cut(40))”"
    }
    public func serve(_ step: Step, _ m: Moment) throws -> String {
        if step.act == "select" {
            guard let s = m.screen, let words = step.string("text"), !words.flat.isEmpty else { throw Trouble("select needs text") }
            try m.check(); try s.mark(words)
            return ""
        }
        guard let s = m.screen, let from = step.string("from"), !from.flat.isEmpty, let to = step.string("to") else { throw Trouble("swap needs from and to") }
        try m.check()
        let back = try s.swap(from, to, all: step.bool("all") || step.string("all") == "yes")
        m.keep(back)
        return ""
    }
}

enum Wording {
    private static let order = Rule(#"^(?:(?:please|can you|could you|would you|now|and|then|just) )*(?:change|replace|swap|correct)(?: the words?)? (.+?) (?:to|with|for|by) (.+?)( everywhere\b.*| in (?:all|every) places?| throughout\b.*)?(?: (?:in|on|inside|from) (?:this|that|the|my)(?: \w+){1,3})?(?:,? (?:please|for me|thanks|thank you))?\s*[.!]?$"#, .caseInsensitive)
    /// These are settings of the Mac, whatever else the text says.
    private static let setting = Rule(#"^(?:(?:the|my) )?(?:volume|brightness|language|voice|speed|screen|tab|window|app|browser|brain|model|settings?)\b|^(?:this|that|it|these|those|them)$"#, .caseInsensitive)
    private static let each = Rule(#"^(?:every|each|all(?: of)?(?: the)?) "#, .caseInsensitive), where_ = Rule(#" (?:in (?:this|that|the|here|my)|here)\b.*$"#, .caseInsensitive)
    /// "… to Mira in that note" says where, and is nothing to write. What is left of that is for a brain to sort out.
    private static let place = Rule(#"\b(?:in|on|inside|from|and|then|but) (?:this|that|the|my|then|also)\b"#, .caseInsensitive)
    private static let signs = CharacterSet(charactersIn: " \"“”„‘’'")
    static func heard(_ text: String) -> (from: String, to: String, all: Bool)? {
        guard text.count < 300, !text.contains("\n"), let m = order.full(text.trimmingCharacters(in: .whitespaces)), var a = m[1]?.trimmingCharacters(in: signs), let b = m[2]?.trimmingCharacters(in: signs),
              !a.isEmpty, !b.isEmpty, a != b, !place.has(b), a.split(separator: " ").count <= 8, !setting.has(a), !Reflexes.goesOn(text) else { return nil }
        // "Every Berlin in this": how many, the words, and where.
        let every = each.start(a) != nil
        if every { a = where_.replace(each.replace(a, ""), "") }
        return a.isEmpty ? nil : (a, b, m[3] != nil || every)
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
    /// The lines that a new text would leave out, without the ones that only changed a little and the ones that the user spoke of.
    static func lost(_ old: String, in new: String, goal: String) -> [String] {
        func lines(_ t: String) -> [String] { t.split(whereSeparator: \.isNewline).map { String($0).flat }.filter { !$0.isEmpty } }
        let was = lines(old), now = lines(new), said = Set(Words.clean(goal))
        guard was.count > 1, was.count <= 400, now.count <= 400 else { return [] }
        return was.filter { l in
            let words = Words.clean(l)
            return !now.contains { $0 == l || $0.contains(l) || alike($0, l) >= 0.6 } && words.filter(said.contains).count * 2 < max(1, words.count)
        }
    }
    /// A line that is taken out leaves no empty one behind.
    static func line(_ r: NSRange, in text: NSString) -> NSRange {
        func isBreak(_ at: Int) -> Bool { at >= 0 && at < text.length && [10, 13].contains(text.character(at: at)) }
        guard r.length > 0, r.location == 0 || isBreak(r.location - 1), NSMaxRange(r) == text.length || isBreak(NSMaxRange(r)) else { return r }
        if isBreak(NSMaxRange(r)) { return NSRange(location: r.location, length: r.length + 1) }
        return r.location > 0 ? NSRange(location: r.location - 1, length: r.length + 1) : r
    }
    static let goto = Rule(#"^(?:(?:please|can you|could you|now|just) )*(?:go|jump|move|take me|bring me|scroll|put|set|send)(?: me)?(?: (?:the|my) (?:cursor|caret))?(?: (?:down|up|over|straight))?(?: to| on| at)? (?:the )?line(?: number)? (\d{1,6})(?: please| for me)?$"#)
    /// Spoken words come in small letters. What began with a capital keeps one.
    static func fitted(_ new: String, for old: String, said: String) -> String {
        guard old != said, old.first?.isUppercase == true, new == new.lowercased(), let c = new.first else { return new }
        return c.uppercased() + new.dropFirst()
    }
}
