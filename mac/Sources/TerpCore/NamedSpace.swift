import Foundation

/// A user-selected Mission Control tile, not a window title, file or model action.
struct NamedSpace: Equatable {
    let name: String
    let other: Bool

    private static let go = Rule(#"(?:go|switch|take me|bring me|move me|switch screens|switch desktops)(?: back)? to (?:the |my |a )?(.+)"#)
    private static let label = Rule(#"(?:mission control )?(?:desktop|space|screen)(?: (?:that is|that's|that was))? (?:called|named|labelled|labeled) (.+)"#)
    private static let suffix = Rule(#"(brave(?: browser)?(?: and safari)?) (?:desktop|space|screen)"#)
    private static let otherBrave = Rule(#"(?:i meant |i mean )?(?:the )?other (brave(?: browser)?)"#)
    private static let brave = Rule(#"brave(?: browser)?(?: and safari)?"#)
    private static let exclusion = Rule(#" (?:but |and )?(?:not|don't go to|do not go to|without) (.+)"#)
    private static let negative = Rule(#"^(?:don't|do not|never) (?:go|switch|take me) to (?:the )?(?:(?:desktop|space|screen)\b.*\b(?:called|named|labelled|labeled) |brave\b)"#)

    static func normalized(_ text: String) -> String {
        Words.joined(text.replacingOccurrences(of: "&", with: " and "))
    }

    static func request(_ goal: String, braveRunning: @autoclosure () -> Bool) -> NamedSpace? {
        let text = Reflexes.civil(normalized(goal))
        let clarify = NamedSpace(name: "", other: false)
        if negative.has(text) { return clarify }
        if otherBrave.full(text) != nil { return NamedSpace(name: "brave browser", other: true) }
        guard var target = go.full(text)?[1] else { return nil }
        let excluded = exclusion.find(target)
        if let excluded { target = String(target[..<excluded.range.lowerBound]) }
        let other = target.hasPrefix("other ")
        if other { target.removeFirst(6) }
        if let explicit = label.full(target)?[1] ?? suffix.full(target)?[1] {
            target = explicit
        } else {
            guard brave.full(target) != nil else { return nil }
            if !other, excluded == nil, !target.contains(" and "), !braveRunning() { return nil }
        }
        if target == "brave" { target = "brave browser" }
        if target == "brave and safari" { target = "brave browser and safari" }
        // Only discard a negative qualifier when it unambiguously excludes the split tile.
        if let excluded {
            guard target == "brave browser", var tail = excluded[1] else { return clarify }
            if tail.hasPrefix("the ") { tail.removeFirst(4) }
            let avoid = label.full(tail)?[1] ?? tail
            guard ["safari", "one with safari", "split view", "brave browser and safari"].contains(avoid) else { return clarify }
            return NamedSpace(name: target, other: false)
        }
        return NamedSpace(name: target, other: other)
    }

    /// Never match a substring or rely on the order of the desktops.
    func index(in labels: [String], current: Int?) -> Int? {
        let keys = labels.map(Self.normalized)
        guard !name.isEmpty, !keys.contains("") else { return nil }
        if other {
            guard let current, keys.indices.contains(current),
                  keys[current].components(separatedBy: " and ").contains(name) else { return nil }
        }
        let matches = keys.indices.filter { i in
            other ? i != current && keys[i].components(separatedBy: " and ").contains(name) : keys[i] == name
        }
        return matches.count == 1 ? matches.first : nil
    }
}

protocol SpaceSwitching: Desktop {
    func switchSpace(_ request: NamedSpace) throws
}
