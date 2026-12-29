import Foundation
import Testing
@testable import TerpCore

@Suite struct TaskLedgerTests {
    private let goal = "Prepare the draft by filling all eight rows with Ada. Do not submit it."
    private let look = #"{"do":"look"}"#
    private func form() -> Fake { Fake((1...8).map { Row(id: $0, kind: .field, label: "Row \($0)") }) }
    private func fill(_ n: Int) -> String { #"{"do":"set","id":\#(n),"value":"Ada"}"# + "\n" + look }

    @Test func restartKeepsTheGoalAndDoesNotRepeatAnEarlierEdit() async throws {
        let store = temporary(); defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = form()
        let (first, _) = pilot(Desk(s), (1...3).map(fill) + Array(repeating: look, count: 8))
        first.taskLedger = TaskLedger(store: store)
        _ = await first.run(goal, direct: true)
        let (next, brain) = pilot(Desk(s), [fill(4), #"{"do":"ask","say":"Which next?"}"#])
        next.taskLedger = TaskLedger(store: Store(folder: store.folder))
        #expect(next.continuesPlan("continue"))
        _ = await next.run("continue", direct: true)
        #expect(brain.asked.first?.contains(goal) == true)
        #expect(s.did == (1...4).map { "set Row \($0)=Ada" })
        let (retry, _) = pilot(Desk(s), [fill(1)])
        retry.taskLedger = TaskLedger(store: Store(folder: store.folder))
        let result = await retry.run("continue", direct: true)
        #expect(result?.status == .ask)
        #expect(s.did == (1...4).map { "set Row \($0)=Ada" })
    }

    @Test func anotherWindowCannotSpendTheStoredTask() async {
        let store = temporary(); defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = form()
        let ledger = TaskLedger(store: store)
        ledger.begin(goal, on: s, privateWindow: false)
        for _ in 0..<3 { ledger.observe(on: s, checked: 1, worked: true, privateWindow: false) }
        let other = form(); other.title = "Another draft"
        let (next, brain) = pilot(Desk(other), [fill(1)])
        next.taskLedger = TaskLedger(store: store)
        let result = await next.run("continue", direct: true)
        #expect(result?.status == .ask && brain.asked.isEmpty && other.did.isEmpty)
    }

    @Test func noProgressDoesNotBuyMoreTurns() async {
        let s = form()
        let (p, brain) = pilot(Desk(s), Array(repeating: look, count: 100))
        let store = temporary(); defer { try? FileManager.default.removeItem(at: store.folder) }
        p.taskLedger = TaskLedger(store: store)
        _ = await p.run(goal, direct: true)
        #expect(brain.asked.count == 7 && s.did.isEmpty)
    }

    @Test func repeatedPicturesDoNotBuyMoreTurns() async {
        let s = form()
        let (p, brain) = pilot(Desk(s), Array(repeating: #"{"do":"see"}"#, count: 40))
        p.sight = { _ in Sight(image: Data([1]), lines: [], frame: s.frame, small: [0, 0]) }
        _ = await p.run(goal, direct: true)
        #expect(brain.asked.count == 7 && s.did.isEmpty)
    }

    @Test(arguments: ["password is synthetic-example", "normal"])
    func shortOrSensitiveRequestsStayOffDisk(_ suffix: String) throws {
        let store = temporary(); defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = form(), ledger = TaskLedger(store: store)
        ledger.begin(goal + " " + suffix, on: s, privateWindow: false)
        if suffix != "normal" {
            for _ in 0..<3 { ledger.observe(on: s, checked: 1, worked: true, privateWindow: false) }
        }
        #expect(!TaskLedger(store: store).pending)
        #expect(ledger.pending)
    }

    @Test func privacyAndExpiryRemoveTheFile() {
        let store = temporary(); defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = form(), ledger = TaskLedger(store: store)
        ledger.begin(goal, on: s, privateWindow: false)
        for _ in 0..<3 { ledger.observe(on: s, checked: 1, worked: true, privateWindow: false) }
        #expect(TaskLedger(store: store).pending)
        ledger.observe(on: s, checked: 0, worked: false, privateWindow: true)
        #expect(!TaskLedger(store: store).pending)
        ledger.begin(goal, on: s, privateWindow: false)
        for _ in 0..<3 { ledger.observe(on: s, checked: 1, worked: true, privateWindow: false) }
        #expect(ledger.expire(now: Date().addingTimeInterval(13 * 3600)))
        #expect(!TaskLedger(store: store).pending)
    }

    // Adapted from outsourc-e's long-job regression in PR #86.
    @Test func checkedRowsEarnEnoughTurnsToFinishTheWholeRequest() async {
        let store = temporary(); defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = Fake((1...16).map { Row(id: $0, kind: .field, label: "Row \($0)") })
        let request = "Fill all sixteen rows with Ada, one at a time. Do not submit it."
        let (p, brain) = pilot(Desk(s), (1...16).map(fill) + [#"{"do":"done","expect":[{"id":16,"value":"Ada"}]}"#])
        p.taskLedger = TaskLedger(store: store)
        let result = await p.run(request, direct: true)
        #expect(result?.status == .done)
        #expect(brain.asked.count == 17 && brain.asked.last?.contains(request) == true)
        #expect(s.did == (1...16).map { "set Row \($0)=Ada" })
        #expect(!TaskLedger(store: store).pending)
    }

    @Test func sensitiveNestedArgumentsRemoveRecoveryBeforeDispatch() {
        let store = temporary(); defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = form(), ledger = TaskLedger(store: store)
        ledger.begin(goal, on: s, privateWindow: false)
        for _ in 0..<3 { ledger.observe(on: s, checked: 1, worked: true, privateWindow: false) }
        #expect(TaskLedger(store: store).pending)
        #expect(ledger.reserve(Step(["do": "mcp", "args": ["password": "synthetic-example"]]), on: s, privateWindow: false))
        #expect(!TaskLedger(store: store).pending)
    }

    @Test func anAttemptIsReservedBeforeItsAcknowledgement() {
        let store = temporary(); defer { try? FileManager.default.removeItem(at: store.folder) }
        let s = form(), ledger = TaskLedger(store: store)
        ledger.begin(goal, on: s, privateWindow: false)
        for _ in 0..<3 { ledger.observe(on: s, checked: 1, worked: true, privateWindow: false) }
        let step = Step(["do": "set", "id": 1, "value": "Ada"])
        #expect(ledger.reserve(step, on: s, privateWindow: false))
        let next = TaskLedger(store: store)
        #expect(next.resume(on: s, privateWindow: false) == goal)
        #expect(!next.reserve(step, on: s, privateWindow: false))
    }
}
