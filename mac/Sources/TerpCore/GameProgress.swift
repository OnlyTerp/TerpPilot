import Foundation

/// Only the owner's request can name a whole match. A timer, a puzzle or a
/// request for a single move must keep its own stopping point.
enum ChessMatch {
    private static let name = Rule(#"\b(?:chess|lichess)\b"#, .caseInsensitive)
    private static let play = Rule(#"\b(?:play(?: out)?|finish|win|continue|keep playing|start)\b.{0,80}\b(?:chess|match|game|lichess)\b|\b(?:keep playing|continue playing|play on)\b"#, .caseInsensitive)
    private static let notALimit = Rule(#"\b(?:don['’]t|do not|never) stop after (?:just |only )?(?:one|two|three|four|five|six|seven|eight|nine|ten|a|\d+) moves?\b"#, .caseInsensitive)
    private static let short = Rule(#"\b(?:puzzles?|lessons?|practice|hint|how (?:do|can|should) I|show me how|teach|analyse|analyze|explain|(?:for|only|next|just) (?:[\w-]+ ){1,4}moves?|(?:a|one|two|three|four|five|six|seven|eight|nine|ten|the next|just|single|\d+) moves?|seconds?|minutes?|hours?)\b"#, .caseInsensitive)
    static func requested(_ goal: String, in s: Screen?) -> Bool {
        let line = goal.flat
        guard play.has(line), !short.has(notALimit.replace(line, " ")) else { return false }
        return name.has(line) || s?.bundle == "com.apple.Chess" || name.has(s?.host ?? "") || name.has(s?.title ?? "")
    }

    // Match a whole status line. A move list, a puzzle countdown, a Draw
    // button and the model's own description are not evidence of a result.
    private static let result = Rule(#"(?:(?:white|black|you|your opponent|opponent) (?:has |have )?(?:wins?|won|lost|loses|resigned|resigns|ran out of time|timed out)(?: (?:by|on) (?:checkmate|time|timeout|resignation|forfeit|abandonment))?|(?:checkmate|stalemate|game over)(?:[.!:, -]+(?:white|black|you) (?:wins?|won))?|(?:game drawn|draw by (?:agreement|repetition|stalemate|insufficient material|the fifty[- ]move rule)|(?:1[–-]0|0[–-]1|½[–-]½|1/2[–-]1/2)))[.!]?"#, .caseInsensitive)
    private static let opponent = Rule(#"(?:waiting for (?:your |the )?opponent(?:['’]s move)?|opponent['’]s (?:move|turn)|(?:your )?opponent is thinking)[.…!]*"#, .caseInsensitive)
    private static let ours = Rule(#"(?:playing (?:as )?(?:white|black)[.!] )?(?:(?:it(?:['’]s| is) )?your (?:move|turn)|you (?:are )?to move)(?:[.!:] (?:click|select) a piece)?[.!]?"#, .caseInsensitive)

    private static let moveNumber = Rule(#"move [0-9]{1,4}"#, .caseInsensitive)
    private static let score = Rule(#"(?:1[–-]0|0[–-]1|½[–-]½|1/2[–-]1/2)[.!]?"#)

    struct Board {
        /// The position of a status on the window, independent of a window drag.
        /// AX sometimes exposes no frame. Then use the same AX text row only.
        private struct Slot {
            let x: Int?, y: Int?, row: Int?
            init(_ frame: CGRect, _ sight: Sight, _ id: Int? = nil) {
                row = id
                if !frame.isEmpty, !sight.frame.isEmpty {
                    let p = sight.spot(CGPoint(x: frame.midX, y: frame.midY))
                    x = p.0; y = p.1
                } else { x = nil; y = nil }
            }
            func near(_ b: Slot) -> Bool {
                if let x, let y, let bx = b.x, let by = b.y {
                    return abs(x - bx) <= 140 && abs(y - by) <= 75
                }
                return row != nil && row == b.row
            }
        }

        private var turns: [Slot] = []
        private var numbers: [(number: Int, slot: Slot)] = []
        // A move list or a stale AX value alongside a newer label doesn't
        // establish a current move. Comparing that frame with itself must be inert.
        private var move: (number: Int, slot: Slot)? {
            guard let first = numbers.first,
                  numbers.allSatisfy({ $0.number == first.number && $0.slot.near(first.slot) }) else { return nil }
            return first
        }
        private var active: [Slot] {
            if !turns.isEmpty { return turns }
            if let move { return [move.slot] }
            return []
        }
        private var endings: [String: [Slot]] = [:]
        private(set) var results: [String] = []
        private var us = false, other = false
        var waiting: Bool { other && !us }
        var hasStatus: Bool { !active.isEmpty }

        func follows(_ prior: Board) -> Bool {
            guard hasStatus else { return false }
            // A move counter in the sidebar can't take over a missing turn label.
            return prior.turns.isEmpty || !turns.isEmpty ||
                active.contains { here in prior.turns.contains { here.near($0) } }
        }

        func localResults(replacing prior: Board) -> [String] {
            results.filter { candidate($0, replacing: prior) }
        }

        init(_ sight: Sight, _ rows: [Row]) {
            for line in sight.lines {
                read(line.text, at: Slot(line.at, sight))
            }
            for row in rows where row.kind == .text {
                let slot = Slot(row.frame, sight, row.id)
                read(row.label, at: slot); read(row.value, at: slot)
            }
        }

        private mutating func read(_ raw: String, at slot: Slot) {
            guard !raw.isEmpty, raw.utf8.count <= 160 else { return }
            let line = raw.flat
            if opponent.full(line) != nil { other = true; turns.append(slot) }
            if ours.full(line) != nil { us = true; turns.append(slot) }
            if moveNumber.full(line) != nil, let n = Int(line.dropFirst(5)) {
                numbers.append((n, slot))
            }
            if result.full(line) != nil, score.full(line) == nil {
                if endings[line] == nil { results.append(line) }
                endings[line, default: []].append(slot)
            }
        }

        func candidate(_ line: String, replacing prior: Board, pending first: Board? = nil) -> Bool {
            // A result in a chat or on a second board cannot end this game.
            guard results.count == 1, let positions = endings[line] else { return false }
            guard prior.active.contains(where: { here in positions.allSatisfy { $0.near(here) } }) else { return false }
            guard let first else { return true }
            guard let before = first.endings[line] else { return false }
            return positions.allSatisfy { end in before.allSatisfy { end.near($0) } }
        }

        func confirms(_ line: String, replacing prior: Board, pending first: Board? = nil) -> Bool {
            !us && !other && candidate(line, replacing: prior, pending: first)
        }

        func advanced(from prior: Board) -> Bool {
            if let move, let old = prior.move, move.slot.near(old.slot), move.number > old.number { return true }
            return waiting && prior.us && !prior.other &&
                turns.contains { here in prior.turns.contains { here.near($0) } }
        }
    }
}

/// An hour without a move that changed the game ends an unattended session.
/// Long games that still progress can continue. A timeout proves no result.
struct GameProgress {
    private var last: Duration
    private var seen: Set<String>
    private var missed = 0
    init(at now: Duration, initial: [String]) {
        last = now
        seen = Set(initial.map { $0.lowercased() })
    }
    func idle(at now: Duration) -> Bool { now - last >= .seconds(3600) }
    mutating func observed(_ results: [String], moved: Bool, at now: Duration) -> String? {
        if moved { last = now; missed = 0 }
        let fresh = results.first { !seen.contains($0.lowercased()) }
        seen.formUnion(results.map { $0.lowercased() })
        return fresh
    }
    mutating func mayRetryEnding() -> Bool {
        missed += 1
        return missed <= 3
    }
}
