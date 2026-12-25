import Foundation
import Testing
@testable import TerpCore

// A job of many steps: it gets the turns it needs, it ends when it leads nowhere, and "continue" takes it up again.

private func write(_ n: Int) -> String { #"{"do":"set","id":1,"value":"line \#(n)"}"# }
private let list = "Do these six things in order: 1. write line 1. 2. write line 2. 3. write line 3. 4. write line 4. 5. write line 5. 6. write line 6 and leave it there"

@Suite struct LongJobs {
    @Test func aListOfSixIsFinished() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), (1...8).map(write) + [#"{"do":"done","say":"All written","expect":[{"shows":"line 8"}]}"#])
        let o = await p.run(list)
        #expect(o?.status == .done); #expect(b.asked.count == 9); #expect(s.rows[0].value == "line 8"); #expect(p.unfinished == nil)
    }
    @Test func outOfTurnsIsSaidAndKept() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), (1...9).map(write))
        var notes: [Pilot.Unfinished?] = []; p.kept = { notes.append($0) }
        p.turns = 3
        let o = await p.run(list)
        #expect(o?.status == .unproven); #expect(o?.say.contains("continue") == true); #expect(b.asked.count == 3)
        #expect(p.unfinished?.goal == list); #expect(p.unfinished?.steps.count == 3); #expect(notes.count == 1)
    }
    @Test func continueGoesOnWithTheWholeTask() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), (1...3).map(write) + [write(4) + "\n" + #"{"do":"done","say":"All written","expect":[{"shows":"line 4"}]}"#])
        var notes: [Pilot.Unfinished?] = []; p.kept = { notes.append($0) }
        p.turns = 3
        _ = await p.run(list)
        #expect(await p.run("continue", quick: true) == nil)            // never a short command
        let o = await p.run("Okay, continue please")
        #expect(o?.status == .done); #expect(s.rows[0].value == "line 4")
        #expect(b.asked[3].contains("write line 6 and leave it there")); #expect(b.asked[3].contains("begun before")); #expect(b.asked[3].contains("do not ask the user to give it again"))
        #expect(p.unfinished == nil); #expect(notes.count == 2 && notes[1] == nil)
    }
    @Test func aSecondBreakKeepsAllTheSteps() async {
        let s = Fake(form), (p, _) = pilot(Desk(s), (1...9).map(write))
        p.turns = 2
        _ = await p.run(list); _ = await p.run("keep going")
        #expect(p.unfinished?.goal == list); #expect(p.unfinished?.steps.count == 4)
    }
    @Test func continueWithNothingKeptIsARequestLikeAnyOther() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"ask","say":"Continue with what?"}"#])
        let o = await p.run("continue")
        #expect(o?.status == .ask); #expect(b.asked.first?.contains("begun before") == false)
    }
    @Test func anOldOneIsForgotten() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"ask","say":"Continue with what?"}"#])
        p.unfinished = Pilot.Unfinished(goal: list, steps: ["Wrote line 1"], say: "", status: .unproven, at: Date().addingTimeInterval(-3 * 3600))
        _ = await p.run("continue")
        #expect(b.asked.first?.contains("write line 6") == false)
    }
    @Test func aShortCommandInBetweenKeepsIt() async {
        let m = MacServices(store: temporary()), (p, _) = pilot(Desk(Fake(form)), [], m)
        let u = Pilot.Unfinished(goal: list, steps: [], say: "", status: .stopped); p.unfinished = u
        _ = await p.run("Remember that Ada likes tea")
        #expect(p.unfinished == u)
    }
    @Test func aNewJobThatIsDoneTakesItsPlace() async {
        let s = Fake(form), (p, _) = pilot(Desk(s), [write(1) + "\n" + #"{"do":"done","say":"Written","expect":[{"shows":"line 1"}]}"#])
        p.unfinished = Pilot.Unfinished(goal: list, steps: [], say: "", status: .stopped)
        #expect(await p.run("write line 1 into the message box")?.status == .done); #expect(p.unfinished == nil)
    }
    @Test func timeIsUp() async {
        let (p, b) = pilot(Desk(Fake(form)), (1...9).map(write))
        p.minutes = 0
        let o = await p.run(list)
        #expect(o?.status == .unproven); #expect(b.asked.isEmpty); #expect(o?.say.contains("minutes") == true)
    }
    @Test func lookingAgainAndAgainEnds() async {
        let (p, b) = pilot(Desk(Fake(form)), Array(repeating: #"{"do":"look"}"#, count: 30))
        let o = await p.run(list)
        #expect(o?.status == .unproven); #expect(b.asked.count == 6)
    }
    @Test func aLongRequestIsNotCutInTheTalk() async {
        let long = "user: " + String(repeating: "step and ", count: 150) + "the very end of the list"
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"answer","say":"A form"}"#])
        _ = await p.run("what is this window for?", talk: [long, "assistant: " + String(repeating: "x", count: 900)])
        #expect(b.asked.first?.contains("the very end of the list") == true); #expect(b.asked.first?.contains(String(repeating: "x", count: 500)) == false)
    }
    @Test func aLongJobBeginsAnewWithEverythingItNeeds() async {
        let s = Fake(form), (p, b) = pilot(Desk(s), (1...12).map(write))
        p.turns = 12
        _ = await p.run(list)
        #expect(b.asked[10].hasPrefix("Goal: ")); #expect(b.asked[10].contains("write line 6 and leave it there")); #expect(b.asked[10].contains("Steps that already ran"))
        #expect(!b.asked[9].hasPrefix("Goal: "))
    }
    @Test(arguments: ["continue", "Continue.", "keep going", "ok go on", "please continue with the task", "resume", "carry on where you left off", "finish the checklist", "do the rest"])
    func resumes(_ t: String) { #expect(Words.resumes(t)) }
    @Test(arguments: ["continue to the next page", "go on to the settings", "resume the video", "finish the email to Ada", "yes", "go ahead", "the rest of the page"])
    func isNoResume(_ t: String) { #expect(!Words.resumes(t)) }
}
