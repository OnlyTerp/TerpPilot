import Foundation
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
}
