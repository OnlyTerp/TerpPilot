import Foundation
import CoreMedia
import Testing
@testable import TerpCore

@Suite struct SpeechTailTests {
    private func at(_ a: Double, _ b: Double) -> CMTimeRange { CMTimeRange(start: CMTime(seconds: a, preferredTimescale: 1000), end: CMTime(seconds: b, preferredTimescale: 1000)) }

    /// Apple is still writing. Its next words come up to a second later.
    @Test(arguments: [0.8, 1.4, 1.9]) func aPauseBetweenTwoUpdatesDoesNotEndARequest(_ pause: Double) async throws {
        let ears = Ears()
        ears.pretendCall(at: CMTime(value: 9, timescale: 1))
        ears.got("Fill in the form", at(0, 1), false)
        let half = try #require(ears.latest)
        #expect(ears.consumeCommand(half, unchanged: pause) == nil && ears.latest === half)
        ears.got("Fill in the form but do not send it.", at(0, 3), true)
        #expect(ears.consumeCommand(half, unchanged: 3) == nil)
        let whole = try #require(ears.latest)
        #expect(ears.consumeCommand(whole, unchanged: 0.8)?.text == "Fill in the form but do not send it.")
        #expect(ears.consumeCommand(whole, unchanged: 1) == nil)
        await ears.stop()
    }

    @Test func aRequestDoesNotWaitForEverForItsFinalWords() async throws {
        let ears = Ears()
        ears.pretendCall(at: CMTime(value: 9, timescale: 1))
        ears.got("Fill in the form", at(0, 1), false)
        #expect(ears.consumeCommand(try #require(ears.latest), unchanged: 2)?.text == "Fill in the form")
        await ears.stop()
    }

    /// Apple had written "Scroll" up to 1.10 s, and "down" ended at 1.23 s.
    @Test func wordsThatAreStillOnTheirWayAreWaitedFor() {
        func at(_ s: Double) -> CMTime { CMTime(seconds: s, preferredTimescale: 1000) }
        #expect(Ears.isBehind(at(1.1), voice: at(1.23), unchanged: 0.4))
        #expect(!Ears.isBehind(at(1.1), voice: at(1.23), unchanged: 1.1))          // noise does not hold a command for ever
        #expect(Ears.isBehind(at(1.1), voice: at(1.05), unchanged: 0.4))           // the word at the edge is not written yet
        #expect(!Ears.isBehind(at(2.04), voice: at(1.23), unchanged: 0.4))
    }

    /// Seen with Apple's model on a real Mac: after a cut the final result of the next words was "....".
    @Test func dotsDoNotReplaceTheWords() async throws {
        let ears = Ears()
        ears.pretendCall(at: CMTime(value: 9, timescale: 1))
        ears.got("Scroll down", at(0, 0.5), false)
        #expect(ears.consume(try #require(ears.latest))?.text == "Scroll down")          // this divides the sound
        ears.got("Fill in the form.", at(0.5, 1), true)
        ears.got("But do not send it.", at(1, 3), false)
        ears.got("....", at(1, 3.1), true)
        #expect(ears.latest?.isFinal == true)
        #expect(Words.clean(ears.latest?.text ?? "") == Words.clean("Fill in the form. But do not send it."))
        ears.got("um", at(4, 5), false)
        ears.got("", at(4, 5), true)
        #expect(Words.clean(ears.latest?.text ?? "").last == "it")          // an empty one still takes them away
        await ears.stop()
    }

    /// A yes is only what was heard in the end.
    @Test func dotsAfterAYesAreNotAYes() async throws {
        let ears = Ears()
        ears.pretendCall()
        ears.cut(question: true)
        ears.got("Yes", at(0.5, 1), false)
        ears.got("...", at(0.5, 1.1), true)
        #expect(ears.latest.flatMap { ears.consumeApproval($0) } == nil)
        await ears.stop()
    }

    @Test func aSoftLastWordStaysWithItsSentence() throws {
        let buffer = ServerSpeechBuffer(tailPadSeconds: 0.25)
        let room = [Float](repeating: 0.002, count: 320)
        let voice = [Float](repeating: 0.1, count: 320)
        let tail = [Float](repeating: 0.008, count: 320)
        for _ in 0..<25 { #expect(buffer.append(room) == nil) }
        for _ in 0..<15 { #expect(buffer.append(voice) == nil) }
        for _ in 0..<30 { try #require(buffer.append(tail) == nil) }
        var completed: [Float]?
        for _ in 0..<19 { completed = buffer.append(room) ?? completed }
        let samples = try #require(completed)
        #expect(samples.filter { $0 == 0.008 }.count == 30 * 320)
        #expect(samples.prefix(8000).allSatisfy { $0 == 0.002 })
    }

    @Test func aBelowThresholdTailIsNotTrimmedAsSilence() throws {
        let buffer = ServerSpeechBuffer(tailPadSeconds: 0.1)
        #expect(buffer.append([Float](repeating: 0.1, count: 4000)) == nil)
        let soft = [Float](repeating: 0.001, count: 6400)
        let samples = try #require(buffer.append(soft))
        #expect(samples.suffix(soft.count).elementsEqual(soft))
    }

    @Test func aNewPhraseRetainsHalfASecondBeforeVoiceStarts() throws {
        let buffer = ServerSpeechBuffer()
        let prefix = [Float](repeating: 0.001, count: 8000)
        #expect(buffer.append(prefix) == nil)
        #expect(buffer.append([Float](repeating: 0.1, count: 4000)) == nil)
        let samples = try #require(buffer.flush())
        #expect(samples.prefix(prefix.count).elementsEqual(prefix))
        #expect(samples.count == 12_000)
    }
}
