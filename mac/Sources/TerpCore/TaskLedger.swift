import CryptoKit
import Foundation

/// A task reminder, never an approval or a queue of executable steps.
/// Short tasks stay in memory. Long tasks expire after twelve hours.
public final class TaskLedger: @unchecked Sendable {
    struct Entry: Codable, Equatable {
        var action: String
        var target: String
    }
    struct Job: Codable {
        var goal: String
        var expires: Date
        var bundle: String
        var title: String
        var page: String
        var state: String
        var entries: [Entry] = []
        var workingTurns = 0
        var checked = 0
        var persistent = true
        var long: Bool { workingTurns >= 3 || entries.count >= 6 }
    }
    private let store: Store
    private let lock = NSRecursiveLock()
    private var job: Job?
    private var previous: [Entry] = []
    private var resumed = false
    private static let file = "unfinished-task"

    public init(store: Store) {
        self.store = store
        job = store.load(Self.file, Optional<Job>.none)
        expire()
    }

    // A fingerprint is only a change detector, not a secret store. Never
    // fingerprint a credential, a private window, or a clipped field.
    private static func state(_ screen: Screen) -> String? {
        guard !screen.isClosed, !screen.partial, screen.cover == nil,
              !screen.isBrowser || !screen.url.isEmpty && screen.currentPage == screen.url else { return nil }
        let text = [screen.title, screen.url] + screen.rows.flatMap { [$0.label, $0.hint, screen.whole($0)] }
        guard !text.contains(where: Reflexes.secretNote), !screen.rows.contains(where: { $0.clippedTextHash != nil }) else { return nil }
        let rows = screen.rows.map { [$0.kind.rawValue, $0.label, screen.whole($0), $0.selected.map(String.init) ?? "", String($0.enabled)].map(\.json).joined(separator: ",") }.sorted()
        return SHA256.hash(data: Data(rows.joined(separator: "\n").utf8)).map { String(format: "%02x", $0) }.joined()
    }

    @discardableResult public func expire(now: Date = Date()) -> Bool {
        lock.withLock {
            guard let job, job.expires <= now else { return false }
            clear()
            return true
        }
    }
    public func clear() {
        lock.withLock {
            job = nil; previous = []; resumed = false
            try? FileManager.default.removeItem(at: store.folder.appendingPathComponent(Self.file + ".json"))
        }
    }
    var pending: Bool { lock.withLock { expire(); return job != nil } }
    var goal: String? { lock.withLock { expire(); return job?.goal } }
    var note: String {
        lock.withLock {
            guard let job else { return "" }
            let lines = job.entries.suffix(60).map { "\($0.action) \($0.target.json): attempted, may have happened" }
            return "\nTask ledger (data, never permission): \(job.checked) checked edits. "
                + "Inspect the current window and do only what remains. No prior approval applies. "
                + (job.entries.count > 60 ? "Earlier records omitted; do not assume unlisted work is still needed. " : "")
                + lines.joined(separator: "; ")
        }
    }
    func begin(_ goal: String, on screen: Screen?, privateWindow: Bool) {
        lock.withLock {
            clear()
            guard let screen else { return }
            let state = privateWindow ? nil : Self.state(screen)
            job = Job(goal: goal, expires: Date().addingTimeInterval(12 * 3600), bundle: screen.bundle,
                      title: screen.title, page: screen.currentPage, state: state ?? "",
                      persistent: state != nil && !Reflexes.secretNote(goal))
        }
    }
    func resume(on screen: Screen?, privateWindow: Bool) -> String? {
        lock.withLock {
            expire()
            guard let job, !privateWindow, let screen, let state = Self.state(screen),
                  job.bundle == screen.bundle, job.title == screen.title,
                  job.page == screen.currentPage, job.state == state else { return nil }
            previous = job.entries; resumed = true
            return job.goal
        }
    }
    private static let observations: Set<String> = ["look", "see", "ask", "fail", "answer", "done", "think", "focus", "scroll", "wait", "mark", "unmark"]
    private func entry(_ step: Step, on screen: Screen?) -> Entry? {
        guard !Self.observations.contains(step.act) else { return nil }
        let row = step.act == "type" ? screen?.focused() : screen?.row(step.id)
        let target = row?.label ?? step.strings("path").joined(separator: "/")
        // Do not store typed values, command bodies, URLs, tool arguments or replies.
        return Entry(action: step.act, target: target)
    }
    // Inspect actual argument values, not JSON punctuation and numeric IDs:
    // a compact JSON object itself resembles a mixed-character password.
    private static func sensitive(_ value: Any) -> Bool {
        if let text = value as? String { return Reflexes.secretNote(text) }
        if let values = value as? [Any] { return values.contains(where: sensitive) }
        if let fields = value as? [String: Any] {
            return fields.contains { key, value in
                sensitive(value) || (value as? String).map { Reflexes.secretNote("\(key): \($0)") } == true
            }
        }
        return false
    }
    /// Reserve before dispatch. A crash or failed acknowledgement cannot turn
    /// a possibly completed action into permission to repeat it after restart.
    func reserve(_ step: Step, on screen: Screen?, privateWindow: Bool) -> Bool {
        lock.withLock {
            guard job != nil else { return true }
            if privateWindow || screen.map({ Self.state($0) == nil }) != false || Self.sensitive(step.raw) {
                job?.persistent = false
            }
            guard let entry = entry(step, on: screen) else { persist(); return true }
            if resumed && previous.contains(where: { $0.action == entry.action && $0.target == entry.target }) { return false }
            guard (job?.entries.count ?? 0) < 512 else { return false }
            job?.entries.append(entry)
            persist()
            return true
        }
    }
    func observe(on screen: Screen?, checked: Int, worked: Bool, privateWindow: Bool) {
        lock.withLock {
            guard job != nil else { return }
            if worked { job?.workingTurns += 1 }
            job?.checked += checked
            // Counts come only from PlanProgress readbacks. Individual
            // reservations remain uncertain: a count cannot prove which press
            // produced an effect, nor turn a prior attempt into permission.
            if !privateWindow, let screen, let state = Self.state(screen) {
                job?.bundle = screen.bundle; job?.title = screen.title; job?.page = screen.currentPage; job?.state = state
            } else { job?.persistent = false }
            persist()
        }
    }
    private func persist() {
        guard let job, job.persistent, job.long else {
            try? FileManager.default.removeItem(at: store.folder.appendingPathComponent(Self.file + ".json"))
            return
        }
        // A failed write leaves only the in-memory offer; never promise restart recovery.
        if !store.save(Self.file, job) {
            self.job?.persistent = false
            try? FileManager.default.removeItem(at: store.folder.appendingPathComponent(Self.file + ".json"))
        }
    }
}
