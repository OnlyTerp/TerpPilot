import Foundation
import Testing
@testable import TerpCore

private let watch = "https://www.youtube.com/watch?v=abc"
private func line(_ at: Int) -> Row { Row(id: 1, kind: .slider, label: "Seek slider", value: "\(at)", frame: CGRect(x: 100, y: 600, width: 800, height: 5), web: true) }
/// A page like YouTube's. Its slider goes stale, as the real one does while the controls are hidden, and any key wakes it.
private func tube(at: Int = 60, shown: Int? = nil, long: String = "10 Minutes 34 Seconds", _ more: [Row] = []) -> Fake {
    let f = Fake([line(shown ?? at), Row(id: 2, kind: .button, label: "0 Minutes 1 Seconds of \(long)"), Row(id: 3, kind: .field, label: "Search")] + more)
    let all = Film.length(f.rows)!
    f.app = "Safari"; f.isBrowser = true; f.url = watch; f.at = 3
    var now = Double(at)
    f.onKey = { f, k in
        guard f.at == 1 else { Issue.record("\(k) was typed somewhere else"); return }
        switch k { case "l": now += 10; case "j": now -= 10; case "right": now += 5; case "left": now -= 5; default: now = Double(Int(k)! * all) / 10 }
        now = min(Double(all), max(0, now)); f.rows[0].value = "\(Int(now))"
    }
    return f
}

@Suite struct Videos {
    @Test(arguments: [("skip ahead thirty seconds", Film.by(30)), ("Skip ahead 30 seconds.", .by(30)), ("rewind ten seconds", .by(-10)), ("go back ten seconds", .by(-10)), ("jump forward a minute", .by(60)), ("skip the video ahead 15 seconds", .by(15)),
                      ("go back by a minute and a half", .by(-90)), ("fast forward 2 minutes", .by(120)), ("skip 20 seconds", .by(20)), ("move it back 30 seconds", .by(-30)), ("rewind", .by(-10)), ("skip ahead", .by(10)), ("skip back a bit", .by(-10)),
                      ("jump to 2:30", .to(150)), ("go to 1:02:03", .to(3723)), ("skip to the two minute mark", .to(120)), ("jump to 3 minutes", .to(180)), ("start it over", .to(0)), ("restart the video", .to(0)), ("play it from the beginning", .to(0)), ("back to the start", .to(0)),
                      ("skip the ad", .ad), ("skip ads", .ad), ("skip this ad please", .ad), ("skip", .next), ("skip this", .next)])
    func understood(_ t: String, _ want: Film) { #expect(reflex(t, tube()) == .film(want)); #expect(Reflexes.parts(t).count == 1) }
    @Test(arguments: ["go 30 seconds", "go back", "go forward", "skip to the comments", "jump to the comments", "go to the tab with the news", "skip the song", "jump to bed", "start a new video", "how do I skip ahead 30 seconds"])
    func anotherThing(_ t: String) { if case .film? = reflex(t, tube()) { Issue.record("\(t)") } }
    @Test func onlyOnAVideo() {
        let f = tube(); f.url = "https://www.youtube.com/results?search_query=a"
        #expect(reflex("skip", f) == .step(["do": "pc", "act": "next"])); #expect(reflex("skip ahead 30 seconds", f) == nil); #expect(reflex("skip", Fake(form)) == .step(["do": "pc", "act": "next"]))
        for (u, yes) in [(watch, true), ("https://m.youtube.com/watch?v=a", true), ("https://youtube.com.evil.example/watch?v=a", false), ("https://example.com/?u=https://www.youtube.com/watch?v=a", false)] { #expect(Film.isOpen(u) == yes, "\(u)") }
        let other = Fake([Row(id: 9, kind: .button, label: "Skip Ad")]); other.isBrowser = true; other.url = "https://video.example/a"
        #expect(reflex("skip the ad", other) == .click(other.rows[0]))
    }
    /// "Skip ahead" may go on with "thirty seconds", "a minute" with "and a half".
    @Test func finished() {
        for t in ["skip ahead 30 seconds", "jump to 2:30", "start it over", "skip the ad"] { #expect(Reflexes.shaped(t), "\(t)") }
        for t in ["skip ahead", "rewind", "skip ahead a minute", "jump to two minutes"] { #expect(!Reflexes.shaped(t), "\(t)") }
    }

    private func at(_ f: Fake) -> Int { Int(f.rows[0].value)! }
    @Test(arguments: [("skip ahead 30 seconds", 60, 90), ("rewind 15 seconds", 60, 45), ("rewind a minute", 20, 0), ("jump to 2:30", 60, 150), ("start it over", 300, 0), ("jump to 9:05", 5, 545)])
    func itMoves(_ t: String, _ from: Int, _ to: Int) async {
        let f = tube(at: from, shown: 2), (p, b) = pilot(Desk(f), []), o = await p.run(t)
        #expect(o?.status == .done, "\(o?.say ?? "")"); #expect(abs(at(f) - to) <= 3, "\(at(f))"); #expect(b.asked.isEmpty); #expect(f.did.allSatisfy { $0.hasPrefix("key ") } && f.did.count < 40)
    }
    @Test func aLongFilm() async {
        let f = tube(at: 600, long: "2 Hours 0 Minutes 0 Seconds"), (p, _) = pilot(Desk(f), [])
        #expect(await p.run("go to 1:15:00")?.status == .done); #expect(abs(at(f) - 4500) <= 3)
        #expect(await p.run("skip ahead 30 minutes")?.status == .done); #expect(abs(at(f) - 6300) <= 8); #expect(f.did.count < 130)
        #expect(await p.run("jump to 3:00:00")?.say.contains("only 2 hours long") == true)
    }
    @Test func neverLettersElsewhere() async {
        let f = tube(); f.takes = false
        let o = await pilot(Desk(f), []).0.run("skip ahead 30 seconds"); #expect(o?.status == .fail); #expect(f.did.isEmpty)
        let g = tube(), key = g.onKey; g.onKey = { f, k in key(f, k); f.at = 3 }           // the page takes the cursor away
        #expect(await pilot(Desk(g), []).0.run("skip ahead 30 seconds")?.status == .fail); #expect(g.did.count == 1)
    }
    /// A video goes on while you are asked. Only its own slider may move: anything else still ends the yes.
    @Test func aYesWhileItPlays() async {
        func ask(_ url: String, _ change: @escaping (Fake) -> Void) async -> (Pilot.Outcome?, [String]) {
            let f = tube(at: 60, [Row(id: 30, kind: .button, label: "Subscribe"), Row(id: 31, kind: .slider, label: "Volume", value: "50")]); f.url = url
            let (p, _) = pilot(Desk(f), []); p.approve = { _ in change(f); return true }
            return (await p.run("click Subscribe"), f.did)
        }
        let plays: (Fake) -> Void = { $0.rows[0].value = "64" }
        #expect(await ask(watch, plays).1 == ["press Subscribe"])
        #expect(await ask("https://shop.example/a", plays).1.isEmpty, "a slider elsewhere may be an amount")
        #expect(await ask(watch, { f in f.rows[f.rows.count - 1].value = "80" }).1.isEmpty)
        #expect(await ask(watch, { $0.url += "d" }).0?.say.contains("yes was dropped") == true)
    }
    @Test func doneOnlyWhenSeen() async {
        let f = tube(); f.onKey = { _, _ in }
        let o = await pilot(Desk(f), []).0.run("skip ahead 30 seconds"); #expect(o?.status == .fail && o?.say.contains("did not move") == true)
    }

    private let sign = Row(id: 20, kind: .button, label: "My Ad Center", frame: CGRect(x: 150, y: 560, width: 60, height: 20)), beside = Row(id: 21, kind: .button, label: "My Ad Center", frame: CGRect(x: 1000, y: 200, width: 60, height: 20))
    private let skip = Row(id: 22, kind: .button, label: "Skip", frame: CGRect(x: 800, y: 540, width: 60, height: 30))
    @Test func theAd() async {
        for t in ["skip", "skip the ad"] {
            let f = tube([sign, skip]); f.onPress = { f, _ in f.rows.removeAll { $0.id > 19 } }
            let v = MacServices(store: temporary(), practice: true), o = await pilot(Desk(f), [], v).0.run(t)
            #expect(o?.status == .done); #expect(f.did == ["press Skip"], "the video stays")
        }
        let f = tube([sign, skip]); f.onPress = { f, _ in f.rows.removeAll { $0.id > 19 } }          // first the ad, then the video
        #expect(await pilot(Desk(f), []).0.run("skip ahead 30 seconds")?.status == .done); #expect(f.did == ["press Skip", "key l", "key l", "key l"])
    }
    @Test func anAdThatStays() async {
        let f = tube([sign]), p = pilot(Desk(f), []).0; p.patience = 0.3
        let o = await p.run("skip"); #expect(o?.status == .fail && o?.say.contains("does not let me skip it yet") == true); #expect(f.did.isEmpty)
        let g = tube([beside]), q = pilot(Desk(g), []).0; #expect(await q.run("skip the ad")?.say.contains("I see no ad") == true)          // one beside the video is none in it
    }
}

@Suite struct SearchingRight {
    private let page: Fake = { let f = Fake([Row(id: 1, kind: .field, label: "Search"), Row(id: 2, kind: .button, label: "Pause (k)")]); f.isBrowser = true; f.url = watch; return f }()
    @Test(arguments: [("search rainy piano in the search bar and pick a song", "rainy piano", 2), ("Search for rainy piano and choose the first one.", "rainy piano", 2), ("search for um, rainy piano", "rainy piano", 1), ("search for uh lofi and hit play", "lofi", 2),
                      ("search for \"rock and play\"", "rock and play", 1), ("search YouTube for “stop and go” and play the first one", "stop and go", 2), ("search for \"what is love\"", "what is love", 1), ("search for \"um\"", "um", 1),
                      ("search for salt and pepper", "salt and pepper", 1), ("search for guides that compare and choose a laptop", "guides that compare and choose a laptop", 1), ("search for UM football", "UM football", 1),
                      ("search for lofi and hit enter", "lofi", 1), ("search for drummer umbrella", "drummer umbrella", 1)])
    func theWords(_ t: String, _ want: String, _ n: Int) {
        let parts = Reflexes.parts(t); #expect(parts.count == n, "\(parts)")
        guard case .search(_, let what, _)? = reflex(parts[0], page) else { Issue.record("no search: \(parts)"); return }
        #expect(what == want)
    }
    @Test func bothOfIt() {
        #expect(Reflexes.parts("scroll to the top and hit play") == ["scroll to the top", "hit play"]); #expect(Reflexes.parts("open Notes and pick a pen").count == 1)
        #expect(reflex("scroll to the top and sing") == nil); #expect(reflex("scroll to the top of the page") == .scroll("top"))
        #expect(reflex("scroll to top performers") == .seek("top performers", false)); #expect(reflex("go all the way down") == .scroll("bottom")); #expect(reflex("scroll all the way up") == .scroll("top"))
    }
    @Test func pressingPlay() {
        #expect(reflex("hit play", page) == nil); #expect(reflex("hit pause", page) == .click(page.rows[1]))          // it plays already
        #expect(reflex("hit play", Fake(form)) == .step(["do": "pc", "act": "play"])); let b = Row(id: 5, kind: .button, label: "Play (k)"); #expect(reflex("press play", Fake([b])) == .click(b))
    }
    @Test func bothAreDone() async {
        let f = Fake([Row(id: 5, kind: .button, label: "Play (k)")]), o = await pilot(Desk(f), []).0.run("scroll to the top and hit play")
        #expect(o?.status == .done); #expect(f.did == ["scroll top", "press Play (k)"])
    }
}
