import Foundation

/// A user-selected Mission Control tile, not a window title, file or model action.
struct NamedSpace: Equatable {
    let name: String
    let other: Bool

    private static let go = Rule(#"(?:go|switch|take me|bring me|move me|switch screens|switch desktops)(?: back)? to (?:the |my |a )?(.+)"#)
    private static let label = Rule(#"(?:mission control )?(?:desktop|space|screen)(?: (?:that is|that's|that was))? (?:called|named|labelled|labeled) (.+)"#)
    private static let suffix = Rule(#"(brave(?: browser)?(?: and safari)?) (?:desktop|space|screen)"#)
    private static let place = Rule(#"\b(?:desktops?|spaces?|screens?|split view)\b"#)
    private static let brave = Rule(#"brave(?: browser)?(?: and safari)?"#)
    private static let numbered = Rule(#"desktop \d+"#)
    private static let exclusion = Rule(#" (?:but |and )?(?:not|don't go to|do not go to|without) (.+)"#)
    private static let negative = Rule(#"^(?:don't|do not|never) (?:go|switch|take me) to (?:the )?(?:(?:desktop|space|screen)\b.*\b(?:called|named|labelled|labeled) (.+))"#)

    static func normalized(_ text: String) -> String {
        Words.joined(text.replacingOccurrences(of: "&", with: " and "))
    }

    /// "Switch to Brave" is the app, as ever. Only words for a place on the screen mean a Space. Google Chat has
    /// spaces and many apps have screens, so the name must be one macOS gives its tiles: open apps, or "Desktop 2".
    static func request(_ goal: String, running: (String) -> Bool) -> NamedSpace? {
        let text = Reflexes.civil(normalized(goal))
        guard place.has(text) else { return nil }
        let clarify = NamedSpace(name: "", other: false)
        func known(_ name: String) -> Bool {
            text.contains("mission control ") || numbered.full(name) != nil || name.components(separatedBy: " and ").allSatisfy(running)
        }
        if let name = negative.find(text)?[1] { return known(name) ? clarify : nil }
        guard var target = go.full(text)?[1] else { return nil }
        let excluded = exclusion.find(target)
        if let excluded { target = String(target[..<excluded.range.lowerBound]) }
        let other = target.hasPrefix("other ")
        if other { target.removeFirst(6) }
        if let explicit = label.full(target)?[1] ?? suffix.full(target)?[1] {
            target = explicit
        } else {
            guard brave.full(target) != nil else { return nil }
        }
        if target == "brave" { target = "brave browser" }
        if target == "brave and safari" { target = "brave browser and safari" }
        guard known(target) else { return nil }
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
