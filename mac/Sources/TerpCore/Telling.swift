import Foundation

/// What of the heard words is passed on. Dots and commas alone are a breath or a noise, and not worth telling.
/// But the speech model may take words back: a noise is first "Yes." and then ".". Whoever was told the yes has to be told that it is gone, or it still answers the question.
struct Telling {
    private var told = false
    // Only dots that stand by themselves: ".gitignore" and ".5" begin with one that belongs to them.
    private static let breath = Rule(#"^(?:\s|[.,]+(?=\s|$))+"#)
    private static func words(_ all: String) -> String {
        let t = breath.replace(all, "")
        return Words.clean(t).isEmpty ? "" : Words.mend(t)
    }
    /// Everything heard so far. Nil: nothing to tell. Empty: what was told does not count any more.
    mutating func hear(_ all: String) -> String? {
        let t = Self.words(all), before = told
        told = !t.isEmpty
        return told || before ? t : nil
    }
    /// The words so far have been dealt with, and this is left of them.
    mutating func cut(_ rest: String) -> String {
        let t = Self.words(rest)
        told = !t.isEmpty
        return t
    }
}
