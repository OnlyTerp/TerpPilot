import Foundation
import Testing
@testable import TerpCore

// Keys for the window that saves or opens a file. In a sandboxed app that window is a helper of macOS, and keys sent to the app are lost.

@Suite struct FileWindowKeys {
    private func h(_ pid: pid_t, _ of: pid_t, _ cursor: Bool) -> AXScreen.Helper { .init(pid: pid, of: of, cursor: cursor) }
    @Test func toTheAppWhenNoHelper() { #expect(AXScreen.hands(100, []) == 100) }
    @Test func toTheHelperThatHasTheCursor() { #expect(AXScreen.hands(100, [h(7, 100, true)]) == 7) }
    @Test func notWhileTheHelperOnlyWaits() { #expect(AXScreen.hands(100, [h(7, 100, false)]) == 100) }          // it stays alive after the window is closed
    @Test func neverToAnotherAppsHelper() {
        #expect(AXScreen.hands(100, [h(7, 200, true)]) == 100)
        #expect(AXScreen.hands(100, [h(7, 200, true), h(8, 100, false)]) == 100)
        #expect(AXScreen.hands(100, [h(7, 200, true), h(8, 100, true)]) == 8)
    }
    @Test func aBrokenAnswerIsNoHelper() { #expect(AXScreen.hands(100, [h(0, 100, true), h(-1, 100, true)]) == 100) }
    @Test func theListIsReadWithoutTrouble() {
        for x in AXScreen.helpers() { #expect(x.pid > 0); #expect(x.pid != getpid()) }
        #expect(AXScreen.hands(getpid(), AXScreen.helpers().filter { $0.of != getpid() }) == getpid())
    }
}

@Suite struct ReturnInTheWindowForFiles {
    private func box(_ value: String, file: Bool = true, extra: [String] = [], says: [String]? = nil) -> Fake {
        let s = Fake([Row(id: 1, kind: .field, label: value, value: value)] + (["Close"] + extra).enumerated().map { Row(id: 2 + $0.offset, kind: .button, label: $0.element) })
        s.dialog = says ?? [value]; s.at = 1; s.app = "TextEdit"; s.fileWindow = file; return s
    }
    private func ret(_ s: Fake) -> String? { Gate.risk(Step(["do": "key", "keys": "return"]), s, typed: nil, spoken: "save it in /tmp as proof.txt") }
    @Test func goesToThePlace() { #expect(ret(box("/tmp")) == nil); #expect(ret(box("~/Desktop")) == nil) }
    @Test func savesUnderANameTheBoxDoesNotTell() { #expect(ret(box("proof.txt")) == nil) }          // TextEdit, macOS 26: the box is known only by what is in it
    @Test func notOutsideTheWindowForFiles() { #expect(ret(box("/tmp", file: false)) != nil); #expect(ret(box("proof.txt", file: false)) != nil) }
    @Test func notBesideAButtonThatSendsOrReplaces() { #expect(ret(box("/tmp", extra: ["Send"])) != nil); #expect(ret(box("proof.txt", extra: ["Replace"])) != nil) }
    @Test func notWhenItSaysSomethingIsLost() { #expect(ret(box("proof.txt", says: ["“proof.txt” already exists. Do you want to replace it?"])) != nil) }
    @Test func notInAPage() { let s = box("/tmp"); s.isBrowser = true; #expect(ret(s) != nil) }
}

@Suite struct HowToSaveIsTold {
    // Found on the real screen (TextEdit, macOS 26): the whole path in "go to the folder" sets folder and name at once; going there in two parts, the model never typed the name.
    @Test func theWholePathInOneGo() {
        let all = Prompts.planner
        #expect(all.contains("cmd+shift+g")); #expect(all.contains("the whole path with the name of the file at its end")); #expect(all.contains("press return again, which saves"))
    }
}
