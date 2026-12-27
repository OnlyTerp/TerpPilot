import CoreMedia
import Foundation
import Testing
@testable import TerpCore

@Suite struct SpeechVocabularyTests {

    @Test func addsDeduplicatesRemovesAndDecodesBackwardsCompatibly() throws {
        let empty = try JSONDecoder().decode(SpeechVocabulary.self, from: Data("{}".utf8))
        #expect(empty == SpeechVocabulary())

        var vocab = SpeechVocabulary()
        #expect(try vocab.addWord("  Burglengenfeld  ") == "Burglengenfeld")
        #expect(try vocab.addWord("burglengenfeld") == "Burglengenfeld")
        #expect(vocab.words == ["Burglengenfeld"])

        let saved = try vocab.addEntry("Längenfeld -> Burglengenfeld, Schwandorf")
        #expect(saved == ["Längenfeld → Burglengenfeld, Schwandorf"])
        vocab = SpeechVocabulary()
        _ = try vocab.addEntry("Längenfeld -> Burglengenfeld")
        _ = try vocab.addEntry("Schwandorf, Regensburg")
        #expect(vocab.words == ["Burglengenfeld", "Schwandorf", "Regensburg"])
        #expect(vocab.hintWords == ["Burglengenfeld", "Schwandorf", "Regensburg"])

        let encoded = try JSONEncoder().encode(vocab)
        let decoded = try JSONDecoder().decode(SpeechVocabulary.self, from: encoded)
        #expect(decoded == vocab)

        let removedSchwandorf = vocab.removeWord("schwandorf")
        #expect(removedSchwandorf)
        #expect(!vocab.words.contains("Schwandorf"))
        let removedLaengenfeld = vocab.removeWord("Längenfeld")
        #expect(removedLaengenfeld)
        #expect(vocab.corrections.isEmpty)
    }

    @Test func appliesWholeWordBoundariesCaseInsensitivelyWithoutSubstrings() throws {
        var vocab = SpeechVocabulary()
        try vocab.addCorrection(wrong: "Längenfeld", right: "Burglengenfeld")
        try vocab.addCorrection(wrong: "in Längenfeld Süd", right: "in Maxhütte")

        #expect(vocab.apply("Wie ist das Wetter heute in Längenfeld?") == "Wie ist das Wetter heute in Burglengenfeld?")
        #expect(vocab.apply("wie ist das wetter in längenfeld") == "wie ist das wetter in Burglengenfeld")
        #expect(vocab.apply("Wie ist das Wetter in Burglengenfeld?") == "Wie ist das Wetter in Burglengenfeld?")
        #expect(vocab.apply("Wetter in Längenfeld Süd") == "Wetter in Maxhütte")
        #expect(vocab.apply("Längenfelder Straße") == "Längenfelder Straße")
    }

    @Test func refusesApprovalAndStopWordsInCorrections() {
        var vocab = SpeechVocabulary()
        for protected in ["yes", "ja", "no", "nein", "stop", "stopp", "allow", "erlauben"] {
            #expect(throws: Down.self) {
                try vocab.addCorrection(wrong: "Burg", right: protected)
            }
            #expect(throws: Down.self) {
                try vocab.addCorrection(wrong: protected, right: "Burglengenfeld")
            }
        }
        #expect(vocab.corrections.isEmpty)
    }

    @Test func earsContextStringsKeepsCustomWordsAfterHintRevoke() {
        let withHints = Ears.contextStrings(hints: ["Notes", "Safari", "Burglengenfeld"], customWords: ["Burglengenfeld", "Schwandorf"])
        #expect(withHints.contains("Burglengenfeld"))
        #expect(withHints.contains("Schwandorf"))
        #expect(withHints.filter { $0.lowercased() == "safari" }.count == 1)
        #expect(withHints.filter { $0.lowercased() == "burglengenfeld" }.count == 1)

        let afterRevoke = Ears.contextStrings(hints: [], customWords: ["Burglengenfeld", "Schwandorf"])
        #expect(afterRevoke.contains("Burglengenfeld"))
        #expect(afterRevoke.contains("Schwandorf"))
    }

    @Test func earsAppliesVocabularyToCommandsButNeverToApprovalsOrWake() throws {
        var vocab = SpeechVocabulary()
        try vocab.addCorrection(wrong: "Längenfeld", right: "Burglengenfeld")

        let ears = Ears()
        ears.vocabulary = vocab
        ears.pretendCall()

        let range = CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 600),
                                duration: CMTime(seconds: 0.8, preferredTimescale: 600))
        ears.got("Wetter in Längenfeld", range, true)
        #expect(ears.latest?.text == "Wetter in Burglengenfeld")

        ears.cut(CMTime(seconds: 1.0, preferredTimescale: 600), question: true)
        let qRange = CMTimeRange(start: CMTime(seconds: 1.1, preferredTimescale: 600),
                                 duration: CMTime(seconds: 0.5, preferredTimescale: 600))
        ears.got("Längenfeld", qRange, true)
        #expect(ears.latest?.text == "Längenfeld")

        let waker = Ears(sieve: WakeSieve())
        waker.vocabulary = vocab
        waker.got("Hey Terp in Längenfeld", range, true)
        #expect(waker.latest?.text == "Hey Terp in Längenfeld")
    }

    @Test func parsesSpokenAndTypedVocabularyCommandsAndIgnoresQuestions() {
        #expect(SpeechVocabulary.command("Lerne das Wort Burglengenfeld.", tongue: .de) == .learnWord("Burglengenfeld"))
        #expect(SpeechVocabulary.command("Merk dir den Begriff Maxhütte-Haidhof", tongue: .de) == .learnWord("Maxhütte-Haidhof"))
        #expect(SpeechVocabulary.command("Ersetze Längenfeld durch Burglengenfeld!", tongue: .de) == .learnCorrection(wrong: "Längenfeld", right: "Burglengenfeld"))
        #expect(SpeechVocabulary.command("Wenn ich Längenfeld sage, meine ich Burglengenfeld", tongue: .de) == .learnCorrection(wrong: "Längenfeld", right: "Burglengenfeld"))
        #expect(SpeechVocabulary.command("Vergiss das Wort Längenfeld", tongue: .de) == .forget("Längenfeld"))
        #expect(SpeechVocabulary.command("Welche eigenen Wörter kennst du?", tongue: .de) == .list)

        #expect(SpeechVocabulary.command("Remember the word Burglengenfeld", tongue: .en) == .learnWord("Burglengenfeld"))
        #expect(SpeechVocabulary.command("Replace Längenfeld with Burglengenfeld", tongue: .en) == .learnCorrection(wrong: "Längenfeld", right: "Burglengenfeld"))
        #expect(SpeechVocabulary.command("Forget the word Längenfeld", tongue: .en) == .forget("Längenfeld"))
        #expect(SpeechVocabulary.command("What custom words do you know?", tongue: .en) == .list)

        #expect(SpeechVocabulary.command("Wie heißt der Bürgermeister?", tongue: .de) == nil)
        #expect(SpeechVocabulary.command("Was bedeutet das?", tongue: .de) == nil)
        #expect(SpeechVocabulary.command("Ersetze diesen Text durch eine Zusammenfassung", tongue: .de) == nil)
    }
}
