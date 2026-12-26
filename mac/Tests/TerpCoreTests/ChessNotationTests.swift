import CoreGraphics
import Testing
@testable import TerpCore

@Suite struct ChessNotationTests {
    private let frame = CGRect(x: 0, y: 0, width: 1000, height: 1000)
    private func line(_ text: String, _ x: CGFloat = 200) -> Sight.Line {
        Sight.Line(text, CGRect(x: x, y: 120, width: 80, height: 20))
    }
    private func board(_ text: [String], side: [String] = [], rows: [Row] = []) -> ChessMatch.Board {
        let primary = (["Your turn"] + text).map { line($0) }
        let view = Sight(image: nil, lines: primary + side.map { line($0, 860) }, frame: frame)
        return ChessMatch.Board(view, rows)
    }

    @Test func aGroupedHistoryKeepsEveryMove() {
        let expected = ["1.e4 e5", "2.Nf3 Nc6"]
        let grouped = board(["1. e4 e5 2. Nf3 Nc6"])
        #expect(grouped.notation == expected)
        #expect(grouped.recordedPly == 4)
        #expect(grouped.advanced(from: board(["1. e4 e5"])))
        #expect(board(["1.e4 e5 2.Nf3 Nc6"]).notation == expected)
        #expect(board(["1.e4 1...e5 2.Nf3", "2... Nc6"]).notation == expected)
        #expect(board(["1. e4 e5", "2. Nf3"]).notation == ["1.e4 e5", "2.Nf3"])
        #expect(board(["1.e4 e5 2.Nf3 Nc6", "private chat"]).notation == expected)
    }

    @Test func overlappingAccessibilityAndImageRowsMustAgree() {
        let ax = Row(id: 1, kind: .text, label: "1.e4 e5 2.Nf3 Nc6", frame: line("").at)
        #expect(board(["2.Nf3 Nc6", "1.e4 e5"], rows: [ax]).notation == ["1.e4 e5", "2.Nf3 Nc6"])
        #expect(board(["1.d4 d5"], rows: [ax]).notation.isEmpty)
        let cells = ["1.", "e4", "e5", "2.", "Nf3", "Nc6"].enumerated().map {
            Row(id: $0.offset, kind: .button, label: $0.element, frame: line("").at)
        }
        #expect(board([], rows: cells).notation == ["1.e4 e5", "2.Nf3 Nc6"])
    }

    @Test func aPreviousGameCannotSupplyMissingMoves() {
        let previous = ["Previous game", "1.d4 d5 2.c4 e6"]
        #expect(board([], side: previous).notation.isEmpty)
        #expect(board(["2.Nf3 Nc6"], side: previous).notation.isEmpty)
        #expect(board(["1.e4 e5"], side: previous).notation == ["1.e4 e5"])
    }

    @Test func incompleteOrMixedTextNeedsAnotherSource() {
        let invalid: [[String]] = [
            [], ["1...e5"], ["2.Nf3 Nc6"], ["1.e4", "2.Nf3 Nc6"],
            ["1.e4 e5 3.Bb5"], ["1.e4 1...e5 Nf3"], ["1.e4 e5", "Move 4"],
            ["1.e4 e5", "2.Nf3 Nc6 private chat"], ["1.e4 e5", "2. unreadable"],
            ["1.e4 e5", "1.d4 d5"], ["1.e4 e5", "257.Nf3 Nc6"]
        ]
        for text in invalid { #expect(board(text).notation.isEmpty) }
        let white = Sight(image: nil, lines: [line("White to move"), line("1.e4")], frame: frame)
        #expect(ChessMatch.Board(white, [], goal: "Play chess as White").notation.isEmpty)
    }
}
