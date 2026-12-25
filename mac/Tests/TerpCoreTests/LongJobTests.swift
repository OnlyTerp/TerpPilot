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

// The window of macOS for saving a file. Return there is its Save button, and saving a file is not sending anything.

private func panel(_ field: String, _ value: String, button: String = "Save", kind: Kind = .field, texts: [String] = ["Save As:", "Tags:", "Where:"]) -> Fake {
    let s = Fake([Row(id: 1, kind: kind, label: field, value: value), Row(id: 2, kind: .button, label: "Cancel"), Row(id: 3, kind: .button, label: button)] + texts.enumerated().map { Row(id: 10 + $0.offset, kind: .text, label: $0.element) })
    s.dialog = texts; s.at = 1; s.app = "TextEdit"; return s
}
private func key(_ k: String, _ s: Fake) -> String? { Gate.risk(Step(["do": "key", "keys": k]), s, typed: nil, spoken: "save it as expenses-clean.csv in the work folder") }

@Suite struct SavingAFile {
    @Test func returnInTheNameOfAFileIsNoSending() { #expect(key("return", panel("Save As:", "expenses-clean.csv")) == nil); #expect(key("return", panel("Export As:", "report.pdf", button: "Export")) == nil) }
    @Test func aFolderToGoTo() { #expect(key("return", panel("", "~/skybench/work", button: "Open")) == nil) }
    @Test func replacingIsStillAskedAbout() {
        let s = panel("Save As:", "a.txt", button: "Replace", texts: ["“a.txt” already exists. Do you want to replace it?"])
        #expect(key("return", s) != nil); #expect(Gate.risk(Step(["do": "click", "id": 3]), s, typed: nil) != nil)
    }
    @Test func whatTheDialogSaysCounts() { #expect(key("return", panel("Save As:", "a.txt", texts: ["Saving will delete the older versions"])) != nil) }
    @Test func aMessageBesideASaveButtonIsStillSent() { #expect(key("return", panel("Message", "hi all")) != nil); #expect(key("return", panel("Save As:", "hi all", kind: .area)) != nil) }
    @Test func notInABrowser() { let s = panel("Save As:", "a.txt"); s.isBrowser = true; #expect(key("return", s) != nil) }
    @Test func notWithoutTheWindow() { let s = panel("Save As:", "a.txt"); s.dialog = nil; #expect(key("return", s) != nil) }
    @Test func aPageInsideAnApp() { let s = panel("Save As:", "a.txt"); s.rows[0].web = true; #expect(key("return", s) != nil) }
}

@Suite struct YesNoStopAsOnWindows {
    @Test(arguments: ["Oh no, stop!", "oh stop", "Oh, cancel that"]) func stops(_ t: String) { #expect(Words.isStop(t)) }
    @Test(arguments: ["Sure, why not", "Yeah, no problem", "why not", "No problem"]) func yes(_ t: String) { #expect(Words.verdict(t) == true) }
    @Test(arguments: ["You sure?", "why not send it tomorrow", "no", "not now", "no problem with waiting, so don't"]) func isNoYes(_ t: String) { #expect(Words.verdict(t) != true) }
    @Test func aYesToSomethingElse() { #expect(Words.verdict("sure why not", to: "Delete 3 files") == true) }
}
