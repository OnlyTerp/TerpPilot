import AVFoundation
import Accelerate
import Speech

/// How loud each part of the sound is right now, for everything on screen that moves with a voice.
public final class Levels: @unchecked Sendable {
    public static let count = 24
    private let lock = NSLock()
    private var bands = [Float](repeating: 0, count: count), loud: Float = 0
    struct Pause {
        private var floor: Float = 0.008
        private var voice = Date.distantPast
        mutating func take(_ level: Float, at now: Date) {
            if level < floor * 2 { floor = min(0.03, max(0.003, floor * 0.97 + level * 0.03)) }
            else { floor = min(0.03, floor * 0.998 + level * 0.002) }
            if level > max(0.015, floor * 2.5) { voice = now }
        }
        func quiet(at now: Date) -> TimeInterval { max(0, now.timeIntervalSince(voice)) }
    }
    private var pause = Pause()
    public var quietFor: TimeInterval { lock.withLock { pause.quiet(at: Date()) } }
    public enum AnswerTiming { case wait, submit, useButtons }
    /// The recognizer can still be behind the speaker after it reports “yes”.
    /// Never let a much later gap in background sound approve an old yes.
    public static func answerTiming(_ verdict: Bool?, unchanged: TimeInterval, quiet: TimeInterval) -> AnswerTiming {
        if verdict == true {
            if unchanged > 4 { return .useButtons }
            return unchanged > 0.85 && quiet >= 0.65 ? .submit : .wait
        }
        return unchanged > (verdict == false ? 0.35 : 1.2) ? .submit : .wait
    }
    public static func settledAnswer(_ verdict: Bool?, unchanged: TimeInterval, quiet: TimeInterval) -> Bool {
        answerTiming(verdict, unchanged: unchanged, quiet: quiet) == .submit
    }
    public init() {}
    public var now: [Float] { lock.withLock { bands } }
    public var loudness: Float { lock.withLock { loud } }
    #if DEBUG
    public func pretend() {
        lock.withLock {
            bands = (0..<Self.count).map { i -> Float in
                let x = Float(i)
                let wave: Float = abs(sin(x * 0.9 + 0.6))
                return 0.2 + 0.5 * wave * (1 - x / 34)
            }
            loud = 0.6
        }
    }
    #endif
    public func rest() { lock.withLock { bands = bands.map { _ in 0 }; loud = 0; pause = Pause() } }

    private let setup = vDSP.FFT(log2n: 10, radix: .radix2, ofType: DSPSplitComplex.self)!
    private let window = vDSP.window(ofType: Float.self, usingSequence: .hanningDenormalized, count: 1024, isHalfWindow: false)

    func take(_ samples: UnsafeBufferPointer<Float>, rate: Double) {
        guard samples.count >= 256 else { return }
        let level = vDSP.rootMeanSquare(samples)
        var x = [Float](repeating: 0, count: 1024)
        let n = min(1024, samples.count)
        for i in 0..<n { x[i] = samples[samples.count - n + i] }
        x = vDSP.multiply(x, window)
        var re = [Float](repeating: 0, count: 512), im = re, power = re
        re.withUnsafeMutableBufferPointer { r in im.withUnsafeMutableBufferPointer { i in
            var s = DSPSplitComplex(realp: r.baseAddress!, imagp: i.baseAddress!)
            x.withUnsafeBytes { vDSP.convert(interleavedComplexVector: Array($0.bindMemory(to: DSPComplex.self)), toSplitComplexVector: &s) }
            setup.forward(input: s, output: &s)
            vDSP.squareMagnitudes(s, result: &power)
        } }
        var out = [Float](repeating: 0, count: Self.count)
        let low = 90.0, high = min(6500, rate * 0.47)
        for b in 0..<Self.count {                       // equal steps for the ear, not for the numbers
            let f0 = low * pow(high / low, Double(b) / Double(Self.count)), f1 = low * pow(high / low, Double(b + 1) / Double(Self.count))
            let i0 = min(510, max(1, Int(f0 / rate * 1024))), i1 = min(511, max(i0 + 1, Int(f1 / rate * 1024)))
            let db = 10 * log10(power[i0..<i1].reduce(0, +) / Float(i1 - i0) + 1e-9) - 12
            out[b] = min(1, max(0, (db + 34) / 52))
        }
        lock.withLock {
            loud = level
            pause.take(level, at: Date())
            for b in 0..<Self.count { bands[b] += (out[b] - bands[b]) * (out[b] > bands[b] ? 0.65 : 0.22) }
        }
    }
}

/// Uses Apple on this Mac unless the user has selected a speech server.
public final class Ears: @unchecked Sendable {
    public let levels = Levels()
    /// Everything heard since the last `cut`, again and again while it grows.
    /// The number tells which `cut` it came after: what was on its way before the last one does not count any more.
    public var heard: @Sendable (String, Int) -> Void = { _, _ in }
    /// Apple can revise a result without changing either end of its audio range.
    /// Each delivered revision has its own identity, even if the words change back.
    public final class Receipt: Sendable {
        public let text: String, age: Int, place: CMTime
        fileprivate init(_ text: String, _ age: Int, _ place: CMTime) {
            self.text = text; self.age = age; self.place = place
        }
    }
    private var pending: Receipt?
    public var latest: Receipt? { lock.withLock { pending } }
    #if DEBUG
    /// For the microphone-free demo, through the same handoff as real speech.
    public func pretend(_ text: String) -> Receipt {
        lock.withLock {
            let receipt = Receipt(text, cuts, told)
            pending = receipt
            return receipt
        }
    }
    #endif
    /// Deliver server utterances in capture order, on the same actor that consumes
    /// them. The final word, for example “stop”, can be a command on its own.
    public struct ServerPhrase: Sendable {
        public let text: String
        public let latest: String
        public let window: Task<Int?, Never>?

        /// A final dictation segment is about to be written, with no further
        /// settling pass. During ordinary speech “para” may still continue.
        public func stops(_ tongue: Tongue, dictating: Bool) -> Bool {
            tongue.isStop(latest) && (dictating || !tongue.isOpen(latest))
        }
    }
    public var serverHeard: (@MainActor @Sendable (ServerPhrase, Int) -> Void)?
    public var age: Int { lock.withLock { cuts } }
    public var broke: @Sendable (String) -> Void = { _ in }
    /// Notices carry the same generation as the transcript so stale failures stay silent.
    public var onServerNotice: @Sendable (String, Int) -> Void = { _, _ in }

    /// The address and its key must change together. Editing either during a server call
    /// revokes that destination immediately. A new destination waits for the next call.
    @discardableResult public func configureSpeechServer(_ config: SpeechServerConfig, key: String) -> Bool {
        lock.withLock {
            guard config != speechServer || key != speechServerKey else { return false }
            speechServer = config; speechServerKey = key
            serverBuffer.markHealthy()
            guard batching else { return false }
            remoteAllowed = false
            invalidateBatch()
            return true
        }
    }

    private let lock = NSLock(), converting = NSLock()
    private static let readyLock = NSLock()
    private static var readyLocales: [Tongue: Locale] = [:]
    private var engine: AVAudioEngine?, analyzer: SpeechAnalyzer?, feed: AsyncStream<AnalyzerInput>.Continuation?, reader: Task<Void, Never>?
    private var warming = false, preRoll: [AVAudioPCMBuffer] = [], warmTask: Task<Void, Never>?, sessionID: UInt64 = 0
    private var converter: AVAudioConverter?, single: AVAudioConverter?, format: AVAudioFormat?
    private struct Piece { let raw: String, text: String, start: CMTime, end: CMTime }          // as it was heard, and what of it was not dealt with yet
    private var kept: [Piece] = [], seen: [Piece] = [], from = CMTime.zero, hard = CMTime.zero, clock = CMTime.zero, told = CMTime.zero, _muted = false, cuts = 0, telling = Telling()
    private var line: Task<Void, Never>?, watch: NSObjectProtocol?, hints: [String] = []
    private var speechServer = SpeechServerConfig(), speechServerKey = ""
    private var batching = false, remoteAllowed = false, accepting = true
    private var delivered: [(end: CMTime, text: String)] = []
    private var dictationWindow: (@Sendable () -> Int?)?
    private var atStart: Task<Int?, Never>?
    private struct Utterance: Sendable { let samples: [Float], window: Task<Int?, Never>? }
    private var answering = false, answerKey = false
    private var serverQueue: [Utterance] = []
    private var serverTask: Task<Void, Never>?
    private let serverBuffer = ServerSpeechBuffer()
    public var muted: Bool {
        get { lock.withLock { _muted } }
        set {
            lock.withLock { _muted = newValue; if newValue { answerKey = false; if batching { invalidateBatch() } } }
            if newValue { levels.rest() }
        }
    }
    private var transcribingLocked: Bool { serverTask != nil || serverBuffer.hasSpeech }
    public var transcribing: Bool { lock.withLock { transcribingLocked } }

    /// A live wake call may already have a correction on its way to the main actor.
    private var pendingSpeechLocked: Bool {
        !_muted && (pending?.text.isEmpty == false || transcribingLocked)
    }
    public var pendingSpeech: Bool { lock.withLock { pendingSpeechLocked } }

    /// With a sieve these ears only wait for the phrase: the model gets sound while somebody speaks, and nothing in between.
    private let sieve: WakeSieve?

    typealias Recognize = @Sendable ([Float], SpeechServerConfig, String) async throws -> String
    typealias Local = @Sendable ([Float]) async throws -> String
    private let recognize: Recognize
    private let localOverride: Local?

    public convenience init(sieve: WakeSieve? = nil) {
        self.init(sieve: sieve, recognize: { try await SpeechServer.transcribe(samples: $0, config: $1, apiKey: $2) })
    }

    init(sieve: WakeSieve? = nil, recognize: @escaping Recognize, local: Local? = nil) {
        self.sieve = sieve
        self.recognize = recognize
        self.localOverride = local
    }

    private func local(_ samples: [Float]) async throws -> String {
        if let localOverride { return try await localOverride(samples) }
        return try await Self.recognizeOnMac(samples, tongue: tongue)
    }

    private var _tongue = Tongue.en
    /// Counts from the next time the microphone opens.
    public var tongue: Tongue { get { lock.withLock { _tongue } } set { lock.withLock { _tongue = newValue } } }

    /// Nothing if macOS cannot hear that language here. Never another language instead.
    public static func locale(_ t: Tongue = .en) async -> Locale? {
        if let cached = readyLock.withLock({ readyLocales[t] }) { return cached }
        let usual = Locale(identifier: t.region)
        let mine = Locale.current.language.languageCode?.identifier == t.rawValue ? Locale.current : usual
        for want in [mine, usual] {
            if let l = await SpeechTranscriber.supportedLocale(equivalentTo: want), t.fits(l.identifier) { return l }
        }
        return nil
    }

    /// Makes sure the speech model is on this Mac. macOS downloads it once.
    public static func prepare(_ tongue: Tongue = .en) async throws {
        if readyLock.withLock({ readyLocales[tongue] != nil }) { return }
        guard SpeechTranscriber.isAvailable else { throw Down("This Mac cannot turn speech into text by itself. You can still type.") }
        guard let l = await locale(tongue) else { throw Down("macOS cannot turn spoken \(tongue.english) into text on this Mac. You can still type, or choose another language in Settings.") }
        let t = SpeechTranscriber(locale: l, transcriptionOptions: [], reportingOptions: [], attributeOptions: [])
        if let r = try await AssetInventory.assetInstallationRequest(supporting: [t]) { try await r.downloadAndInstall() }
        readyLock.withLock { readyLocales[tongue] = l }
    }

    private func listen(for sid: UInt64? = nil) async throws -> AVAudioFormat {
        let tongue = tongue
        try await Self.prepare(tongue)
        guard let l = await Self.locale(tongue) else { throw Down("\(tongue.english) speech is not available on this Mac.") }
        let t = SpeechTranscriber(locale: l, transcriptionOptions: [], reportingOptions: [.volatileResults, .fastResults], attributeOptions: [])
        let a = SpeechAnalyzer(modules: [t], options: .init(priority: sieve == nil ? .userInitiated : .utility, modelRetention: .processLifetime))
        guard let f = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [t]) else { throw Down("The speech model did not load.") }
        try? await a.setContext(Self.context(lock.withLock { hints }))
        do {
            try await a.prepareToAnalyze(in: f)
        } catch {
            await a.cancelAndFinishNow()
            throw error
        }
        let (stream, put) = AsyncStream<AnalyzerInput>.makeStream()
        let aborted = lock.withLock { () -> Bool in
            if let sid, sessionID != sid { return true }
            kept = []; seen = []; from = .zero; hard = .zero; clock = .zero; told = .zero; telling = Telling()
            return false
        }
        if aborted {
            put.finish()
            await a.cancelAndFinishNow()
            return f
        }
        let readTask = Task { [weak self] in
            do { for try await r in t.results { self?.got(String(r.text.characters), r.range, r.isFinal) } }
            catch is CancellationError {} catch { self?.broke("I stopped hearing you. Try again.") }
        }
        do {
            try await a.start(inputSequence: stream)
        } catch {
            put.finish()
            readTask.cancel()
            await a.cancelAndFinishNow()
            throw error
        }
        while true {
            let step: (aborted: Bool, pending: [AVAudioPCMBuffer]) = lock.withLock {
                if let sid, sessionID != sid { return (true, []) }
                if !preRoll.isEmpty {
                    let batch = preRoll
                    preRoll = []
                    return (false, batch)
                }
                analyzer = a; feed = put; reader = readTask; format = f; warming = false
                return (false, [])
            }
            if step.aborted {
                put.finish()
                readTask.cancel()
                await a.cancelAndFinishNow()
                return f
            }
            if step.pending.isEmpty { break }
            for buf in step.pending {
                deliver(buf, format: f, to: put)
            }
        }
        return f
    }

    func got(_ raw: String, _ range: CMTimeRange, _ final: Bool) {
        let new: (String, Int)? = lock.withLock {
            let slack = CMTime(value: 1, timescale: 40)
            if range.start < hard - slack { return nil }                // words from before a question are no answer to it, not even in part
            guard let text = left(raw, range.start, range.end, final) else { return nil }
            told = max(told, range.end)
            let piece = Piece(raw: raw, text: text, start: range.start, end: range.end)
            seen.append(piece); if seen.count > 400 { seen.removeFirst(200) }
            let now = (kept.map(\.text).joined() + text).flat
            if final, !kept.isEmpty || !Words.clean(text).isEmpty { kept.append(piece) }
            guard let words = telling.hear(now) else { return nil }
            pending = Receipt(words, cuts, told)          // an empty revision withdraws the previous one
            return (words, cuts)
        }
        if let (all, age) = new { heard(all, age) }
    }

    /// What of this piece was not dealt with yet. It may have begun before that, so that old words are in it.
    private func left(_ raw: String, _ start: CMTime, _ end: CMTime, _ final: Bool) -> String? {
        Self.rest(raw, start.seconds, end.seconds, from: from.seconds, final: final, old: seen.last { $0.end <= from + CMTime(value: 1, timescale: 40) && abs(($0.start - start).seconds) < 0.3 }?.raw)
    }
    /// `old`: how the same piece read when it was dealt with. "Next song" that is heard once more, a little longer, is not a second command.
    static func rest(_ text: String, _ start: Double, _ end: Double, from: Double, final: Bool, old: String?) -> String? {
        let slack = 0.025
        if end <= from + slack { return nil }
        if from - start <= slack { return text }
        guard final else { return nil }                     // what is still open will be cut in two
        if let old {
            let a = Words.clean(old), all = text.split(whereSeparator: \.isWhitespace).map(String.init)
            var had: [String] = [], i = 0
            while i < all.count, had.count < a.count || Words.clean(all[i]).isEmpty { had += Words.clean(all[i]); i += 1 }          // "… Undo." is one word in two pieces
            if !a.isEmpty, had == a { return i < all.count ? " " + all[i...].joined(separator: " ") : nil }
        }
        return from - start > end - from ? nil : text
    }

    /// Up to where the words told so far go.
    public var place: CMTime { lock.withLock { told } }
    /// Consume exactly the words that settled. A correction already waiting for
    /// the main actor must survive the old callback, including its audio.
    public func accept(_ receipt: Receipt) -> Bool {
        cut(receipt.place, question: false, tell: true, expecting: receipt) != nil
    }
    /// A released dictation can have one last revision waiting for the main
    /// actor. Choose the text and its audio boundary in the same critical section.
    public func finish(_ receipt: Receipt) -> String? {
        cut(receipt.place, question: false, tell: true, expecting: receipt, finishing: true)?.taken
    }
    /// What was heard so far has been dealt with. From here on, only what comes next counts. With a `place`, only up to there: what was said after it stays, and is told again.
    /// `question`: nothing that began before now may count.
    /// Gives what is left. `tell`: also through `heard`.
    @discardableResult public func cut(_ place: CMTime? = nil, question: Bool = false, tell: Bool = true) -> String {
        cut(place, question: question, tell: tell, expecting: nil)?.rest ?? ""
    }
    private func cut(_ boundary: CMTime?, question: Bool, tell: Bool, expecting receipt: Receipt?, finishing: Bool = false, answered: Bool = false) -> (rest: String, taken: String?)? {
        var taken: String?
        guard let (a, at, more, age) = lock.withLock({ () -> (SpeechAnalyzer?, CMTime, String, Int)? in
            var place = boundary
            if let receipt {
                guard let current = pending, current.age == cuts, receipt.age == cuts, !_muted, !current.text.isEmpty else { return nil }
                // A correction never stands in for an approval. During a live
                // call the replacement must also wait for its own quiet interval.
                guard current === receipt || (finishing && !accepting && !answering) else { return nil }
                place = current.place
                taken = current.text
            }
            if batching, let place, !question {
                // A quick job owns only what it heard when it began. Keep the next
                // utterance whether it is buffered, queued, in flight or already back.
                delivered.removeAll { $0.end <= place }
                let rest = delivered.map(\.text).joined(separator: " ")
                pending = rest.isEmpty ? nil : Receipt(rest, cuts, told)
                return (nil, .zero, rest, cuts)
            }
            // What was told may end a little after the sound that was counted.
            let now = max(clock, told); from = max(from, min(place ?? now, now)); preRoll.removeAll(); invalidateBatch()
            kept = place == nil ? [] : kept.compactMap { p in left(p.raw, p.start, p.end, true).map { Piece(raw: p.raw, text: $0, start: p.start, end: p.end) } }
            if let i = seen.lastIndex(where: { $0.end <= from }), i > 0 { seen.removeFirst(i) }
            if question || answered { hard = from; answering = question; answerKey = false }
            let rest = telling.cut(kept.map(\.text).joined().flat)
            pending = rest.isEmpty ? nil : Receipt(rest, cuts, told)
            return (analyzer, min(from, clock), rest, cuts)
        }) else { return nil }
        if tell, !more.isEmpty { heard(more, age) }
        Task { try? await a?.finalize(through: at) }
        return (more, taken)
    }

    /// Only the owner of the question can resume remote recognition. Ordinary
    /// cuts (for example after speaking the prompt) must keep the answer local.
    public func answered() {
        // A button can win while an Apple result is still waiting for the
        // main actor. Don't carry that answer into the next command.
        _ = cut(nil, question: false, tell: false, expecting: nil, answered: true)
    }

    /// Stop accepting samples synchronously, including when the input is still
    /// opening. The next explicit open is the only operation that resumes capture.
    public func finishCapture() { lock.withLock { accepting = false; answerKey = false } }

    /// Until release, an answer press might still be a tap to end the call.
    /// Track blocked presses too, so tapping while the prompt speaks still works.
    public enum AnswerPress: Equatable {
        case listening, blocked
        public enum Release: Equatable { case hangUp, submit, ignore }

        public func release(after duration: TimeInterval) -> Release {
            if duration <= 0.4 { return .hangUp }
            return self == .listening ? .submit : .ignore
        }
    }

    /// A wake-initiated call also ends after the answer, but it keeps
    /// listening. Only push-to-talk needs a second hold.
    public var needsAnswerHold: Bool { lock.withLock { !accepting } }

    public func pressForAnswer(when ready: Bool) -> AnswerPress {
        ready && holdForAnswer() ? .listening : .blocked
    }

    /// A second, deliberate key press can answer the current question only.
    /// This never reopens the ordinary command or server upload path.
    public func holdForAnswer() -> Bool {
        lock.withLock {
            guard answering, !accepting, !answerKey, !_muted else { return false }
            answerKey = true
            return true
        }
    }

    /// Window lookup begins at the start of speech, never when the server replies.
    public func trackDictation(_ window: (@Sendable () -> Int?)?) {
        lock.withLock { dictationWindow = window }
    }

    /// Include pending deliveries to the main actor before ending a call.
    /// Pass `endStream: true` when no more audio will ever be sent to this session (e.g. hold-to-dictate release before hang-up).
    public func flush(endStream: Bool = false) async {
        let warm = lock.withLock { warmTask }
        await warm?.value
        let (task, a, p, r, f, at, closing) = lock.withLock { () -> (Task<Void, Never>?, SpeechAnalyzer?, AsyncStream<AnalyzerInput>.Continuation?, Task<Void, Never>?, AVAudioFormat?, CMTime, Bool) in
            if batching {
                if !_muted, let tail = serverBuffer.flush() { enqueue(tail) }
                if !_muted { atStart = nil }
                return (serverTask, nil, nil, nil, nil, .zero, false)
            }
            let close = endStream && !accepting && !answerKey
            let cont = feed
            if close { feed = nil }
            return (serverTask, analyzer, cont, close ? reader : nil, format, clock, close)
        }
        await task?.value
        if closing {
            p?.finish()
            if let a, at > .zero {
                try? await a.finalizeAndFinishThroughEndOfInput()
                await r?.value
            }
        } else if let a, let p, let f, at > .zero {
            // Yield brief zeroed silence so SpeechAnalyzer can advance past the final word while keeping the stream open for follow-up answers.
            let chunk: AVAudioFrameCount = 1024
            let count = max(1, Int((f.sampleRate * 0.6) / Double(chunk)))
            for _ in 0..<count {
                if let silence = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: chunk) {
                    silence.frameLength = chunk
                    if let ch = silence.floatChannelData {
                        for c in 0..<Int(f.channelCount) { memset(ch[c], 0, Int(chunk) * MemoryLayout<Float>.size) }
                    } else if let ch = silence.int16ChannelData {
                        for c in 0..<Int(f.channelCount) { memset(ch[c], 0, Int(chunk) * MemoryLayout<Int16>.size) }
                    }
                    lock.withLock { clock = clock + CMTime(value: CMTimeValue(chunk), timescale: CMTimeScale(f.sampleRate)) }
                    p.yield(AnalyzerInput(buffer: silence))
                }
            }
            Task { try? await a.finalize(through: at) }
        }
    }

    /// Names on the screen and of the apps here, so that they are written the way they are spelled. They stay on this Mac.
    public func expect(_ names: [String]) {
        let a = lock.withLock { () -> SpeechAnalyzer? in hints = names; return analyzer }
        guard let a else { return }
        Task { try? await a.setContext(Self.context(names)) }
    }
    private static func context(_ names: [String]) -> AnalysisContext {
        let c = AnalysisContext()
        c.contextualStrings[.general] = ["Terp", "TerpPilot", "Safari", "Finder", "Xcode", "Excalidraw", "GitHub", "YouTube", "Codex", "Claude"] + names
        return c
    }

    private func deliver(_ b: AVAudioPCMBuffer, format f: AVAudioFormat, to put: AsyncStream<AnalyzerInput>.Continuation) {
        converting.lock(); defer { converting.unlock() }
        var out = b
        if b.format != f {
            guard let made = fit(b, f) else { return }
            out = made
        } else if sieve == nil {
            guard let mine = WakeSieve.own(b) else { return }
            out = mine
        }          // it is read after this returns. The sieve has its own already
        guard out.frameLength > 0 else { return }
        lock.withLock { clock = clock + CMTime(value: CMTimeValue(out.frameLength), timescale: CMTimeScale(f.sampleRate)) }
        put.yield(AnalyzerInput(buffer: out))
    }

    private func take(_ b: AVAudioPCMBuffer) {
        let (quiet, batch, age, isWarming, appleReady) = lock.withLock {
            (_muted || !(accepting || answerKey), batching, cuts, warming, format.flatMap { f in feed.map { (f, $0) } })
        }
        guard !quiet else { return }
        if let c = b.floatChannelData { levels.take(UnsafeBufferPointer(start: c[0], count: Int(b.frameLength)), rate: b.format.sampleRate) }
        if batch {
            if let mono = Self.extractMonoFloats(b) {
                capture(SpeechServer.resampleTo16k(mono, from: b.format.sampleRate), age: age)
            }
            return
        }

        if let (f, put) = appleReady {
            deliver(b, format: f, to: put)
        } else if isWarming, let owned = WakeSieve.own(b) {
            let fallback: (AVAudioFormat, AsyncStream<AnalyzerInput>.Continuation)? = lock.withLock {
                if warming {
                    if preRoll.count < 300 { preRoll.append(owned) }
                    return nil
                }
                return format.flatMap { f in feed.map { (f, $0) } }
            }
            if let (f, put) = fallback { deliver(owned, format: f, to: put) }
        }
    }

    private func sift(_ b: AVAudioPCMBuffer) {
        guard let sieve else { return take(b) }
        guard !muted else { return sieve.rest() }
        guard let mine = WakeSieve.own(b) else { return }
        let (through, over) = sieve.take(mine)
        through.forEach(take)
        guard over else { return }
        let (a, at) = lock.withLock { (analyzer, clock) }
        Task { try? await a?.finalize(through: at) }            // no more sound comes to tell the model that this was all
    }

    private static func extractMonoFloats(_ b: AVAudioPCMBuffer) -> [Float]? {
        let n = Int(b.frameLength)
        guard n > 0, let from = b.floatChannelData else { return nil }
        let step = b.format.isInterleaved ? Int(b.format.channelCount) : 1
        var out = [Float](repeating: 0, count: n)
        for i in 0..<n { out[i] = from[0][i * step] }
        return out
    }

    /// One FIFO for a whole call, including the 20-second local retry period.
    /// No live Apple stream competes with a replay of the same utterance.
    func beginBatch() -> Bool {
        lock.withLock {
            invalidateBatch()
            batching = sieve == nil && speechServer.enabled && !speechServer.address.trimmingCharacters(in: .whitespaces).isEmpty
            remoteAllowed = batching
            return batching
        }
    }

    /// Caller holds lock. A stale completion cannot touch a newer queue, cooldown or transcript.
    private func invalidateBatch() {
        cuts += 1
        pending = nil
        serverTask?.cancel(); serverTask = nil
        delivered.removeAll(); atStart = nil; serverQueue.removeAll(); serverBuffer.reset()
    }

    func capture(_ samples: [Float], age: Int) {
        lock.withLock {
            guard accepting || answerKey, batching, !_muted, age == cuts else { return }
            let began = !serverBuffer.hasSpeech
            let utterance = serverBuffer.append(samples)
            if began, serverBuffer.hasSpeech || utterance != nil {
                atStart = dictationWindow.map { window in Task.detached { window() } }
            }
            if let utterance { enqueue(utterance) }
            if !serverBuffer.hasSpeech { atStart = nil }
        }
    }

    /// Caller holds lock. Publish the worker before a flush, stop or another utterance can see it.
    private func enqueue(_ samples: [Float]) {
        guard serverQueue.count < 4 else {
            invalidateBatch()
            let age = cuts
            Task { [weak self] in self?.onServerNotice("Too much speech was waiting. Please repeat the request.", age) }
            return
        }
        serverQueue.append(Utterance(samples: samples, window: atStart))
        atStart = nil
        guard serverTask == nil else { return }
        let age = cuts
        serverTask = Task<Void, Never> { [weak self] in
            guard let self else { return }
            await self.drainSpeechServer(age: age)
        }
    }

    private func drainSpeechServer(age: Int) async {
        while !Task.isCancelled {
            let next: (Utterance, SpeechServerConfig?, String)? = lock.withLock {
                guard cuts == age else { return nil }
                guard !serverQueue.isEmpty else { serverTask = nil; return nil }
                let remote = remoteAllowed && !answering && !serverBuffer.inCooldown()
                return (serverQueue.removeFirst(), remote ? speechServer : nil, remote ? speechServerKey : "")
            }
            guard let (utterance, config, key) = next else { return }
            let samples = utterance.samples
            do {
                let text: String
                if let config {
                    do {
                        try Task.checkCancellation()
                        text = try await recognize(samples, config, key)
                    } catch {
                        guard lock.withLock({
                            guard age == cuts, !Task.isCancelled else { return false }
                            serverBuffer.markFailed()
                            return true
                        }) else { return }
                        onServerNotice("The speech server failed. Using Apple speech recognition for now.", age)
                        try Task.checkCancellation()
                        text = try await local(samples)
                    }
                } else {
                    try Task.checkCancellation()
                    text = try await local(samples)
                }
                let clean = text.flat
                guard !Words.clean(clean).isEmpty else { continue }
                await publish(clean, window: utterance.window, age: age)
            } catch {
                // A partial command must not run when its remaining words were lost.
                let failed: Int? = lock.withLock {
                    guard cuts == age, !Task.isCancelled else { return nil }
                    invalidateBatch()
                    return cuts
                }
                if let failed { onServerNotice("Apple could not transcribe that speech. Please repeat the request.", failed) }
                return
            }
        }
    }

    @MainActor private func publish(_ text: String, window: Task<Int?, Never>?, age: Int) {
        let phrase: ServerPhrase? = lock.withLock {
            guard age == cuts, !Task.isCancelled else { return nil }
            // Only the ordering matters for positional cuts in server mode.
            told = told + CMTime(value: 1, timescale: 1)
            delivered.append((told, text))
            let all = delivered.map(\.text).joined(separator: " ")
            pending = Receipt(all, cuts, told)
            return ServerPhrase(text: all, latest: text, window: window)
        }
        guard let phrase else { return }
        if let serverHeard { serverHeard(phrase, age) }
        else { heard(phrase.text, age) }
    }

    /// A finite local transcription has its own analyzer. It never installs a microphone tap,
    /// changes the streaming reader, or reports the previous call's audio to the next one.
    private static func recognizeOnMac(_ samples: [Float], tongue: Tongue) async throws -> String {
        try await prepare(tongue)
        try Task.checkCancellation()
        let unavailable = Down("Apple speech recognition is unavailable.")
        guard let language = await locale(tongue), !samples.isEmpty,
              let src = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(SpeechServer.sampleRate), channels: 1, interleaved: false),
              let input = AVAudioPCMBuffer(pcmFormat: src, frameCapacity: AVAudioFrameCount(samples.count)),
              let channels = input.floatChannelData else { throw unavailable }
        samples.withUnsafeBufferPointer { p in
            if let base = p.baseAddress { channels[0].update(from: base, count: samples.count) }
        }
        input.frameLength = input.frameCapacity
        let t = SpeechTranscriber(locale: language, transcriptionOptions: [], reportingOptions: [], attributeOptions: [])
        let a = SpeechAnalyzer(modules: [t], options: .init(priority: .userInitiated, modelRetention: .processLifetime))
        guard let f = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [t]) else { throw unavailable }
        var converter: AVAudioConverter?, single: AVAudioConverter?
        let converted: AVAudioPCMBuffer? = src == f ? input : fitBuffer(input, to: f, converter: &converter, single: &single)
        guard let out = converted, out.frameLength > 0 else { throw unavailable }
        try Task.checkCancellation()
        let (stream, put) = AsyncStream<AnalyzerInput>.makeStream()
        put.yield(AnalyzerInput(buffer: out)); put.finish()
        let results = Task<String, Error> {
            var text = ""
            for try await r in t.results where r.isFinal { text += String(r.text.characters) }
            return text
        }
        do {
            try await a.start(inputSequence: stream)
            try await a.finalizeAndFinishThroughEndOfInput()
            return try await results.value
        } catch {
            results.cancel(); await a.cancelAndFinishNow()
            throw error
        }
    }

    /// In the speech model's format. Multi-channel layouts (such as CoreAudio DiscreteInOrder aggregates) can silently convert to all-zero mono in AVAudioConverter, so extract mono first whenever targeting 1 channel.
    private func fit(_ b: AVAudioPCMBuffer, _ f: AVAudioFormat) -> AVAudioPCMBuffer? {
        Self.fitBuffer(b, to: f, converter: &converter, single: &single)
    }
    static func fitBuffer(_ b: AVAudioPCMBuffer, to f: AVAudioFormat, converter: inout AVAudioConverter?, single: inout AVAudioConverter?) -> AVAudioPCMBuffer? {
        if f.channelCount == 1, b.format.channelCount > 1, let mono = Self.firstChannel(b) {          // whole numbers instead of Float32 go the ordinary way
            if mono.format == f { return mono }
            if single?.inputFormat != mono.format { single = AVAudioConverter(from: mono.format, to: f); single?.primeMethod = .none }
            return single.flatMap { Self.convert(mono, $0, f) }
        }
        if converter?.inputFormat != b.format { converter = AVAudioConverter(from: b.format, to: f); converter?.primeMethod = .none }
        return converter.flatMap { Self.convert(b, $0, f) }
    }
    static func convert(_ b: AVAudioPCMBuffer, _ c: AVAudioConverter, _ f: AVAudioFormat) -> AVAudioPCMBuffer? {
        guard let made = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: AVAudioFrameCount(Double(b.frameLength) * f.sampleRate / b.format.sampleRate) + 32) else { return nil }
        var given = false, error: NSError?
        let s = c.convert(to: made, error: &error) { _, s in if given { s.pointee = .noDataNow; return nil }; given = true; s.pointee = .haveData; return b }
        return s == .error || error != nil ? nil : made
    }
    /// Channel 0 of a buffer, as mono Float32 at the same rate.
    static func firstChannel(_ b: AVAudioPCMBuffer) -> AVAudioPCMBuffer? {
        guard let from = b.floatChannelData, let mono = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: b.format.sampleRate, channels: 1, interleaved: false),
              let out = AVAudioPCMBuffer(pcmFormat: mono, frameCapacity: max(1, b.frameLength)), let to = out.floatChannelData else { return nil }
        let step = b.format.isInterleaved ? Int(b.format.channelCount) : 1
        for i in 0..<Int(b.frameLength) { to[0][i] = from[0][i * step] }
        out.frameLength = b.frameLength
        return out
    }

    // Opening and closing take their turns, in the order they were asked for: a quick double tap must not open twice, or leave the microphone on.
    private func inTurn<T: Sendable>(_ f: @escaping @Sendable () async -> T) -> Task<T, Never> {
        lock.withLock {
            let before = line, t = Task { await before?.value; return await f() }
            line = Task { _ = await t.value }
            return t
        }
    }
    /// `before`: other ears that have to close first.
    public func open(after before: Task<Void, Never>? = nil) -> Task<Result<Void, Error>, Never> {
        lock.withLock { accepting = true; answerKey = false }
        return inTurn { await before?.value; do { try await self.start(); return .success(()) } catch { await self.end(); return .failure(error) } }
    }
    private func closeLocked() {
        accepting = false; answerKey = false; batching = false; invalidateBatch()
    }
    /// Only the automatic end of a wake call waits for speech. Check and
    /// invalidate under one lock so a new receipt cannot slip between them.
    public func closeWakeIfIdle() -> Task<Void, Never>? {
        let closing = lock.withLock {
            guard !pendingSpeechLocked else { return false }
            closeLocked()
            return true
        }
        guard closing else { return nil }
        return inTurn { await self.end() }
    }
    @discardableResult public func close() -> Task<Void, Never> {
        lock.withLock { closeLocked() }
        return inTurn { await self.end() }
    }
    public func stop() async { await close().value }

    private func start() async throws {
        await end()
        if AVCaptureDevice.authorizationStatus(for: .audio) != .authorized {
            guard await AVCaptureDevice.requestAccess(for: .audio) else { throw Down("Allow the microphone in System Settings, Privacy & Security, then try again.") }
        }
        let batch = beginBatch()
        if !batch {
            // Cached in memory after first check (0 ms on normal calls); runs synchronously only on first-time model download or unsupported language.
            try await Self.prepare(tongue)
        }
        let sid: UInt64 = lock.withLock {
            sessionID &+= 1
            warming = !batch
            preRoll = []
            return sessionID
        }
        let e = AVAudioEngine()
        engine = e
        try tap(e)
        // Headphones in or out, another microphone, a call that takes over: the engine stops by itself then, and nobody would notice.
        watch = NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: e, queue: nil) { [weak self] _ in self?.again(e) }
        if !batch {
            if sieve != nil {
                _ = try await listen(for: sid)
            } else {
                let t = Task { [weak self] in
                    guard let self else { return }
                    do {
                        _ = try await self.listen(for: sid)
                    } catch is CancellationError {
                        self.lock.withLock { if self.sessionID == sid { self.warming = false; self.preRoll = [] } }
                    } catch {
                        let stillMine = self.lock.withLock { () -> Bool in
                            guard self.sessionID == sid else { return false }
                            self.warming = false; self.preRoll = []
                            return true
                        }
                        if stillMine {
                            self.close()
                            self.broke((error as? Down)?.description ?? "I stopped hearing you. Try again.")
                        }
                    }
                }
                lock.withLock { if sessionID == sid { warmTask = t } }
            }
        }
    }
    private func again(_ e: AVAudioEngine) {
        _ = inTurn {
            guard self.engine === e else { return }
            for wait in [0.1, 0.4, 1.0] {
                try? await Task.sleep(for: .seconds(wait))
                e.inputNode.removeTap(onBus: 0); e.stop()
                if (try? self.tap(e)) != nil { return }
            }
            await self.end()
            self.broke("The microphone went away. Press the key to try again.")
        }
    }
    private func tap(_ e: AVAudioEngine) throws {
        let i = e.inputNode, f = i.outputFormat(forBus: 0)
        guard f.sampleRate > 0, f.channelCount > 0 else { throw Down("No microphone found. Plug one in, then try again.") }
        i.installTap(onBus: 0, bufferSize: sieve == nil ? 1024 : 4096, format: nil) { [weak self] b, _ in self?.sift(b) }        // nil: whatever the microphone gives at that moment
        e.prepare()
        do { try e.start() } catch { i.removeTap(onBus: 0); throw Down("The microphone could not be opened.") }
    }

    /// The same path with a recording instead of the microphone, at real speed. For tests.
    public func play(_ file: URL, silence: Double = 1.5) async throws {
        _ = try await listen()
        let f = try AVAudioFile(forReading: file), size: AVAudioFrameCount = 1024
        while f.framePosition < f.length {
            guard let b = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: size) else { return }
            try f.read(into: b, frameCount: size)
            take(b)
            try await Task.sleep(for: .seconds(Double(b.frameLength) / f.processingFormat.sampleRate))
        }
        for _ in 0..<Int(silence * f.processingFormat.sampleRate / Double(size)) {
            guard let b = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: size) else { return }
            b.frameLength = size
            take(b)
            try await Task.sleep(for: .seconds(Double(size) / f.processingFormat.sampleRate))
        }
    }

    private func end() async {
        if let watch { NotificationCenter.default.removeObserver(watch) }
        watch = nil
        engine?.inputNode.removeTap(onBus: 0); engine?.stop(); engine = nil
        let (a, p, r, w) = lock.withLock { () -> (SpeechAnalyzer?, AsyncStream<AnalyzerInput>.Continuation?, Task<Void, Never>?, Task<Void, Never>?) in
            sessionID &+= 1
            warming = false; preRoll = []
            batching = false; invalidateBatch()
            let x = (analyzer, feed, reader, warmTask)
            analyzer = nil; feed = nil; reader = nil; warmTask = nil; kept = []; seen = []
            return x
        }
        w?.cancel()
        p?.finish()
        r?.cancel()
        await a?.cancelAndFinishNow()
        converting.withLock { converter = nil; single = nil }
        levels.rest()
    }
}
