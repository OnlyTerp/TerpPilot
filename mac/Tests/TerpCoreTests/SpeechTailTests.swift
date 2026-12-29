import Foundation
import CoreMedia
import Testing
@testable import TerpCore

@Suite struct SpeechTailTests {
    @Test(arguments: [0.9, 2.0, 4.0])
    func aQuietMeterCannotFinalizeARevisableCommand(_ pause: Double) {
        #expect(Tongue.en.speechContinues(quietFor: pause, unchangedFor: pause,
                                        text: "Open the cal", partial: true))
        #expect(!Tongue.en.speechContinues(quietFor: pause, unchangedFor: pause,
                                         text: "Stop", partial: true))
    }

    @Test func aRevisionAtTheSameAudioBoundaryKeepsTheWholeCommand() async throws {
        let ears = Ears()
        ears.pretendCall()
        let range = CMTimeRange(start: .zero, duration: CMTime(value: 1000, timescale: 1000))
        ears.got("Open the cal", range, false)
        let partial = try #require(ears.latest)
        #expect(ears.consumeCommand(partial, unchanged: 2) == nil)
        #expect(ears.latest === partial)
        ears.got("Open the calculator", range, true)
        let final = try #require(ears.latest)
        #expect(ears.consumeCommand(partial, unchanged: 3) == nil)
        #expect(ears.consumeCommand(final, unchanged: 0.8)?.text == "Open the calculator")
        #expect(ears.consumeCommand(final, unchanged: 1) == nil)
        await ears.stop()
    }

    @Test func aStalledPartialFailsWithoutRunningIt() async throws {
        let ears = Ears()
        ears.pretendCall()
        ears.got("Delete the", CMTimeRange(start: .zero, duration: CMTime(value: 1, timescale: 1)), false)
        let partial = try #require(ears.latest)
        #expect(ears.consumeCommand(partial, unchanged: 10) == nil)
        #expect(ears.latest == nil)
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
