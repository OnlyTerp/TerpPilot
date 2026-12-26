import AVFoundation
import Testing
@testable import TerpCore

// A microphone of many channels: channel 0 alone still reaches the speech model.

@Suite struct ManyChannels {
    private func stereo(interleaved: Bool) throws -> AVAudioPCMBuffer {
        let f = try #require(AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 48_000, channels: 2, interleaved: interleaved))
        let b = try #require(AVAudioPCMBuffer(pcmFormat: f, frameCapacity: 4))
        b.frameLength = 4
        let c = try #require(b.floatChannelData)
        for i in 0..<4 {
            if interleaved { c[0][2 * i] = Float(i + 1); c[0][2 * i + 1] = -9 } else { c[0][i] = Float(i + 1); c[1][i] = -9 }
        }
        return b
    }
    @Test(arguments: [false, true]) func channelZeroAlone(interleaved: Bool) throws {
        let m = try #require(Ears.firstChannel(try stereo(interleaved: interleaved)))
        #expect(m.format.channelCount == 1 && m.format.sampleRate == 48_000 && m.format.commonFormat == .pcmFormatFloat32)
        #expect(m.frameLength == 4)
        let c = try #require(m.floatChannelData)
        #expect((0..<4).map { c[0][$0] } == [1, 2, 3, 4])
    }
    @Test func monoConvertsToTheSpeechFormat() throws {
        let m = try #require(Ears.firstChannel(try stereo(interleaved: false)))
        let to = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: false))
        let c = try #require(AVAudioConverter(from: m.format, to: to))
        #expect(Ears.convert(m, c, to) != nil)
    }
    @Test func discreteSixChannelPreservesChannelZeroSignal() throws {
        let layout = try #require(AVAudioChannelLayout(layoutTag: kAudioChannelLayoutTag_DiscreteInOrder | 6))
        let f6 = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 44_100, interleaved: false, channelLayout: layout)
        let b = try #require(AVAudioPCMBuffer(pcmFormat: f6, frameCapacity: 1024))
        b.frameLength = 1024
        let c = try #require(b.floatChannelData)
        for i in 0..<1024 { c[0][i] = 0.5 * sin(Float(i) * 2 * .pi * 440 / 44_100) }
        let to = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true))
        var conv: AVAudioConverter?, single: AVAudioConverter?
        let out = try #require(Ears.fitBuffer(b, to: to, converter: &conv, single: &single))
        let p = try #require(out.int16ChannelData)
        var maxAbs: Int32 = 0
        for i in 0..<Int(out.frameLength) { maxAbs = max(maxAbs, abs(Int32(p[0][i]))) }
        #expect(out.frameLength > 300 && maxAbs > 5000)
    }
    @Test func punctuationOnlyIsNotHeard() {
        final class Box: @unchecked Sendable {
            private let lock = NSLock()
            private var items: [String] = []
            func add(_ s: String) { lock.withLock { items.append(s) } }
            var isEmpty: Bool { lock.withLock { items.isEmpty } }
        }
        let e = Ears(), box = Box()
        e.heard = { t, _ in box.add(t) }
        let range = CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 100), end: CMTime(seconds: 0.5, preferredTimescale: 100))
        e.got(".", range, false)
        e.got("...", range, true)
        #expect(box.isEmpty)
    }
    @Test func leadingSilenceDotsDoNotPrefixNextSentence() {
        final class Box: @unchecked Sendable {
            private let lock = NSLock()
            private var items: [String] = []
            func add(_ s: String) { lock.withLock { items.append(s) } }
            var last: String? { lock.withLock { items.last } }
        }
        let e = Ears(), box = Box()
        e.heard = { t, _ in box.add(t) }
        e.got(".", CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 100), end: CMTime(seconds: 0.3, preferredTimescale: 100)), true)
        e.got(".. Can you play the video?", CMTimeRange(start: CMTime(seconds: 0.4, preferredTimescale: 100), end: CMTime(seconds: 1.5, preferredTimescale: 100)), true)
        #expect(box.last == "Can you play the video?")
    }
    @Test func aWithdrawnYesIsToldAsNothing() {
        final class Box: @unchecked Sendable {
            private let lock = NSLock()
            private var items: [String] = []
            func add(_ s: String) { lock.withLock { items.append(s) } }
            var all: [String] { lock.withLock { items } }
        }
        let e = Ears(), box = Box()
        e.heard = { t, _ in box.add(t) }
        let range = CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 100), end: CMTime(seconds: 0.5, preferredTimescale: 100))
        e.got("Yes.", range, false)
        e.got(".", range, false)
        e.got(".", range, true)
        #expect(box.all == ["Yes.", ""])
    }
    @Test func wholeNumbersOfTwoChannelsAreStillConverted() throws {
        let from = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 48_000, channels: 2, interleaved: true))
        let b = try #require(AVAudioPCMBuffer(pcmFormat: from, frameCapacity: 1024))
        b.frameLength = 1024
        let to = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true))
        var conv: AVAudioConverter?, single: AVAudioConverter?
        let out = Ears.fitBuffer(b, to: to, converter: &conv, single: &single)
        #expect(out != nil && single == nil)
    }
    @Test func delayedTranscriptCannotEnterTheNextCall() async {
        let ears = Ears()
        let phrase = CMTimeRange(start: .zero, duration: CMTime(value: 1, timescale: 1))
        ears.got("Stop.", phrase, true, session: 0)
        #expect(ears.latest?.text == "Stop.")
        let closing = ears.close()
        ears.got("Yes.", phrase, true, session: 0)
        #expect(ears.latest == nil)
        await closing.value
        let newer = ears.pretend("Leave it alone.")
        ears.got("Delete it.", phrase, true, session: 0)
        #expect(ears.latest === newer)
    }

    @Test func releaseBeforeStartupDoesNotOpenAMicrophone() async {
        let ears = Ears()
        let (wait, gate) = AsyncStream<Void>.makeStream()
        let before = Task { for await _ in wait {} }
        let start = ears.open(after: before)
        ears.finishCapture()
        gate.finish()
        let result = await start.value
        if case .success = result { Issue.record("A released key opened a microphone") }
        if case .failure(let error) = result { #expect(error is CancellationError) }
        ears.resumeCall()
        #expect(ears.needsAnswerHold && ears.latest == nil)
        await ears.stop()
    }

    @Test func releaseUsesTheLastRevisionOnce() async throws {
        let ears = Ears()
        let phrase = CMTimeRange(start: .zero, duration: CMTime(value: 1, timescale: 1))
        ears.got("Test", phrase, false)
        let first = try #require(ears.latest)
        ears.finishCapture()
        ears.got("Test dictation.", phrase, true)
        let done = await ears.flush(endStream: true)
        #expect(done)
        let final = ears.finish(first)
        #expect(final == "Test dictation.")
        #expect(ears.finish(first) == nil)
    }

    private func segment(_ start: Int64, _ end: Int64) -> CMTimeRange {
        CMTimeRange(start: CMTime(value: start, timescale: 1000), end: CMTime(value: end, timescale: 1000))
    }

    @Test func aBorrowedHoldRejectsSpeechThatBeganBeforeKeyDown() throws {
        let ears = Ears()
        ears.pretendCall(at: CMTime(value: 1, timescale: 1))
        let previous = ears.age
        #expect(ears.beginHold())
        #expect(ears.age == previous + 1)
        ears.got("Stop", segment(800, 1500), false)
        ears.got("Stop!", segment(800, 1500), true)
        ears.got("Too early.", segment(974, 1500), true)
        #expect(ears.latest == nil && !ears.pendingSpeech)
        ears.got("Fresh words.", segment(1000, 1600), true)
        let fresh = try #require(ears.latest)
        ears.finishCapture(continuingCall: true)
        #expect(ears.finish(fresh) == "Fresh words.")
        ears.resumeCall()
        ears.got("Late hold revision.", segment(1100, 2000), true)
        #expect(ears.latest == nil && !ears.needsAnswerHold)
        ears.got("Next request.", segment(1650, 2300), true)
        #expect(ears.latest?.text == "Next request.")
    }

    @Test func aHoldKeepsClockSlackWithoutChangingOrdinaryCuts() {
        let held = Ears(), call = Ears(), at = CMTime(value: 1, timescale: 1)
        held.pretendCall(at: at)
        #expect(held.beginHold())
        held.got("At the tolerance.", segment(975, 1500), true)
        #expect(held.latest?.text == "At the tolerance.")
        call.pretendCall(at: at)
        call.cut()
        call.got("Still part of this request.", segment(800, 1500), true)
        #expect(call.latest?.text == "Still part of this request.")
    }

    @Test func targetChecksPauseAdmissionAndCannotRestartAClosedCall() async {
        let ears = Ears()
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        #expect(ears.needsAnswerHold)
        #expect(!ears.beginHold())
        #expect(ears.resumeCall())
        #expect(!ears.needsAnswerHold)
        #expect(!ears.resumeCall())
        #expect(ears.beginHold(checking: true))
        await ears.close().value
        #expect(!ears.resumeCall())
    }

    @Test func aDeviceChangeDuringTheTargetCheckCannotResumeTheOldTap() async {
        let ears = Ears(), firstCall: UInt64 = 1
        let (notices, send) = AsyncStream<String>.makeStream()
        defer { send.finish() }
        ears.broke = { reason in send.yield(reason) }
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        let before = ears.age
        let restart = ears.inputChanged(session: firstCall) { Issue.record("Reopened during the target check") }
        #expect(restart == nil)
        #expect(ears.age != before && !ears.resumeCall())
        ears.got("Late transcript.", segment(0, 700), true, session: firstCall)
        #expect(ears.latest == nil && ears.needsAnswerHold)
        let told = await Ears.bounded(.seconds(2)) {
            for await reason in notices { return reason.contains("microphone") }
            return false
        }
        #expect(told)
        await ears.stop()
    }

    @Test func aQueuedDeviceRestartMustFinishBeforeBorrowingTheCall() async throws {
        let ears = Ears()
        ears.pretendCall()
        let (wait, gate) = AsyncStream<Void>.makeStream()
        defer { gate.finish() }
        let work = ears.inputChanged(session: 1) { for await _ in wait {} }
        let restart = try #require(work)
        #expect(!ears.beginHold(checking: true))
        gate.finish()
        await restart.value
        #expect(ears.beginHold(checking: true))
        #expect(ears.resumeCall())
        await ears.stop()
    }

    @Test func releaseCannotResumeACallWhoseDeviceIsStillChanging() async throws {
        let ears = Ears()
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        #expect(ears.resumeCall())
        let (wait, gate) = AsyncStream<Void>.makeStream()
        defer { gate.finish() }
        let work = ears.inputChanged(session: 1) { for await _ in wait {} }
        let restart = try #require(work)
        ears.finishCapture(continuingCall: true)
        gate.finish()
        await restart.value
        #expect(!ears.resumeCall() && ears.needsAnswerHold)
        await ears.stop()
    }

    @Test func aLateDeviceChangeCannotInvalidateANewerTargetCheck() async {
        let ears = Ears()
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        await ears.stop()
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        let age = ears.age
        let stale = ears.inputChanged(session: 1) { Issue.record("Restarted a retired microphone") }
        #expect(stale == nil && ears.age == age)
        #expect(ears.resumeCall())
        #expect(!ears.needsAnswerHold)
        await ears.stop()
    }

    @Test func aHoldCannotTakeOverPendingSpeechOrAnAnswer() async {
        let ears = Ears()
        #expect(!ears.beginHold())
        ears.pretendCall()
        let pending = ears.pretend("Open Mail.")
        #expect(!ears.beginHold())
        #expect(ears.latest === pending && ears.age == pending.age)
        ears.cut(question: true)
        let question = ears.age
        #expect(!ears.beginHold() && ears.age == question)
        ears.answered()
        ears.muted = true
        #expect(!ears.beginHold())
        ears.muted = false
        #expect(ears.beginHold())
        ears.finishCapture(continuingCall: true)
        #expect(!ears.beginHold())
        await ears.stop()
        #expect(!ears.beginHold())
    }

    @Test func aHoldCannotEraseBufferedServerAudio() async {
        let ears = Ears(recognize: { _, _, _ in "Buffered speech." })
        ears.pretendCall()
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let age = ears.age
        ears.capture([Float](repeating: 0.2, count: 4000), age: age)
        #expect(!ears.beginHold() && ears.age == age)
        await ears.flush()
        #expect(ears.latest?.text == "Buffered speech.")
        await ears.stop()
    }

    @Test func heldCallCannotResumeAfterStop() async {
        let ears = Ears()
        let (wait, gate) = AsyncStream<Void>.makeStream()
        let before = Task { for await _ in wait {} }
        let opening = ears.open(after: before)
        ears.finishCapture(continuingCall: true)
        let closing = ears.close()
        ears.resumeCall()
        #expect(ears.needsAnswerHold)
        gate.finish()
        _ = await opening.value
        await closing.value
        #expect(ears.needsAnswerHold && !ears.pendingSpeech)
    }

    @Test func aLateRecognizerCannotWinTheDeadline() async {
        let (wait, gate) = AsyncStream<Void>.makeStream()
        let timedOut = await Ears.bounded(.milliseconds(20)) {
            for await _ in wait {}
            return true
        }
        gate.finish()
        let ready = await Ears.bounded(.seconds(2)) { true }
        #expect(!timedOut && ready)
    }
    @Test(arguments: [false, true]) func flushCompletesCleanlyAfterFinishCapture(endStream: Bool) async {
        let e = Ears()
        e.finishCapture()
        await e.flush(endStream: endStream)
        #expect(e.place == .zero)
    }
}
