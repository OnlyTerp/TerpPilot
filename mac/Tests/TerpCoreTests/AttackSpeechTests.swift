import AVFoundation
import CoreMedia
import Foundation
import Speech
import Testing
@testable import TerpCore

@Suite struct AttackSpeechTests {
    private func block(_ level: Float) -> [Float] { [Float](repeating: level, count: 160) }
    /// Seconds until the phrase is over, or nil if it was not after `most`.
    private func ends(_ buffer: ServerSpeechBuffer, in level: Float, most: Double) -> Double? {
        for i in 1...Int(most * 100) where buffer.append(block(level)) != nil { return Double(i) / 100 }
        return nil
    }

    /// Somebody else talks quietly in the room. 0.2.0 ended the phrase after 0.38 s.
    @Test(arguments: [Float(0.005), 0.008, 0.011]) func aQuietVoiceBehindDoesNotHoldTheCommand(_ murmur: Float) throws {
        let buffer = ServerSpeechBuffer(tailPadSeconds: 0.25)
        for _ in 0..<100 { _ = buffer.append(block(0.001)) }
        for _ in 0..<50 { #expect(buffer.append(block(0.1)) == nil) }
        let took = try #require(ends(buffer, in: murmur, most: 6))
        #expect(took <= 1.05)
        for _ in 0..<300 { #expect(buffer.append(block(murmur)) == nil) }          // and it does not begin one
    }

    @Test func stopIsAsQuickAsBeforeInAQuietRoom() throws {
        let buffer = ServerSpeechBuffer(tailPadSeconds: 0.25)
        for _ in 0..<100 { _ = buffer.append(block(0.001)) }
        for _ in 0..<30 { #expect(buffer.append(block(0.1)) == nil) }
        #expect(try #require(ends(buffer, in: 0.001, most: 3)) <= 0.39)
    }

    /// Runs on a Mac that has Apple's speech model. It prints when a phrase becomes final while the microphone stays open.
    @Test func probeWhenAppleSaysFinal() async throws {
        guard SpeechTranscriber.isAvailable else { print("PROBE not available"); return }
        do { try await Ears.prepare(.en) } catch { print("PROBE prepare failed: \(error)"); return }
        guard let locale = await Ears.locale(.en) else { print("PROBE no locale"); return }
        for (asks, words) in [(false, "Open the calculator"), (true, "Open the calculator"), (false, "Scroll down"), (true, "Scroll down"), (false, "Can you stop"), (true, "Fill in the form with my name and do not send it")] {
            let file = FileManager.default.temporaryDirectory.appendingPathComponent("probe-\(UUID().uuidString).aiff")
            let say = Process(); say.executableURL = URL(fileURLWithPath: "/usr/bin/say"); say.arguments = ["-o", file.path, words]
            try say.run(); say.waitUntilExit()
            let t = SpeechTranscriber(locale: locale, transcriptionOptions: [], reportingOptions: [.volatileResults, .fastResults], attributeOptions: [])
            let a = SpeechAnalyzer(modules: [t], options: .init(priority: .userInitiated, modelRetention: .processLifetime))
            guard let f = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [t]) else { print("PROBE no format"); return }
            try await a.prepareToAnalyze(in: f)
            let (stream, put) = AsyncStream<AnalyzerInput>.makeStream()
            let source = try AVAudioFile(forReading: file)
            let whole = AVAudioPCMBuffer(pcmFormat: source.processingFormat, frameCapacity: AVAudioFrameCount(source.length))!
            try source.read(into: whole)
            let converter = AVAudioConverter(from: source.processingFormat, to: f)!
            let voice = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: AVAudioFrameCount(Double(whole.frameLength) * f.sampleRate / source.processingFormat.sampleRate) + 4096)!
            var given = false, wrong: NSError?
            converter.convert(to: voice, error: &wrong) { _, status in
                if given { status.pointee = .endOfStream; return nil }
                given = true; status.pointee = .haveData; return whole
            }
            let bytes = Int(f.streamDescription.pointee.mBytesPerFrame), step = Int(f.sampleRate / 50)
            let start = Date(), length = Double(voice.frameLength) / f.sampleRate
            let state = Locked<(changed: Date, final: Bool)>(wrappedValue: (Date(), false))
            let reader = Task {
                for try await r in t.results {
                    print("PROBE asks=\(asks) “\(words)” spoken \(String(format: "%.2f", length)) at \(String(format: "%.2f", Date().timeIntervalSince(start))) \(r.isFinal ? "FINAL" : "partial") “\(String(r.text.characters))” to \(String(format: "%.2f", r.range.end.seconds))")
                    if !String(r.text.characters).isEmpty { state.wrappedValue = (Date(), r.isFinal) }
                }
            }
            try await a.start(inputSequence: stream)
            var at = 0, asked = false
            while Date().timeIntervalSince(start) < length + 12, !(state.wrappedValue.final && Double(at) / f.sampleRate > length) {
                let piece = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: AVAudioFrameCount(step))!
                piece.frameLength = AVAudioFrameCount(step)
                let to = UnsafeMutableAudioBufferListPointer(piece.mutableAudioBufferList)[0].mData!
                memset(to, 0, step * bytes)
                if at < Int(voice.frameLength) {
                    let n = min(step, Int(voice.frameLength) - at)
                    memcpy(to, UnsafeMutableAudioBufferListPointer(voice.mutableAudioBufferList)[0].mData! + at * bytes, n * bytes)
                }
                put.yield(AnalyzerInput(buffer: piece)); at += step
                if asks, !asked, Double(at) / f.sampleRate > length, Date().timeIntervalSince(state.wrappedValue.changed) > 0.75 {
                    asked = true
                    print("PROBE asked for the final at \(String(format: "%.2f", Date().timeIntervalSince(start)))")
                    let place = CMTime(value: CMTimeValue(at), timescale: CMTimeScale(f.sampleRate))
                    Task { do { try await a.finalize(through: place); print("PROBE finalize returned at \(String(format: "%.2f", Date().timeIntervalSince(start)))") } catch { print("PROBE finalize failed \(error)") } }
                }
                let due = start.addingTimeInterval(Double(at) / f.sampleRate).timeIntervalSinceNow
                if due > 0 { try await Task.sleep(for: .seconds(due)) }
            }
            if !state.wrappedValue.final { print("PROBE asks=\(asks) “\(words)” NO FINAL within 12 s") }
            put.finish(); await a.cancelAndFinishNow(); reader.cancel()
            try? FileManager.default.removeItem(at: file)
        }
    }
}
