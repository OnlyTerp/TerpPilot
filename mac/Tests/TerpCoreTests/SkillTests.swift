import Foundation
import Testing
@testable import TerpCore

private final class SkillApprovals: @unchecked Sendable {
    private let lock = NSLock()
    private var list: [String] = []
    func add(_ q: String) { lock.withLock { list.append(q) } }
    var all: [String] { lock.withLock { list } }
}

@Suite struct SkillTests {
    private func makeSkillDir(_ skills: [String: String]) throws -> URL {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent("terp-skills-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        for (name, content) in skills {
            let dir = root.appendingPathComponent(name, isDirectory: true)
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            try Data(content.utf8).write(to: dir.appendingPathComponent("SKILL.md"))
        }
        return root
    }

    @Test func parsesFrontmatterVariants() {
        let single = SkillIndex.parseFrontmatter("""
        ---
        name: "calendar"
        description: 'Manage events safely.'
        ---
        Body line 1
        """)
        #expect(single.name == "calendar")
        #expect(single.description == "Manage events safely.")
        #expect(single.body.trimmingCharacters(in: .whitespacesAndNewlines) == "Body line 1")

        let folded = SkillIndex.parseFrontmatter("""
        ---
        name: web-search
        description: >
          Search public pages
          without a browser.
        ---
        Use tool X.
        """)
        #expect(folded.name == "web-search")
        #expect(folded.description == "Search public pages without a browser.")

        let literal = SkillIndex.parseFrontmatter("""
        ---
        name: deploy
        description: |
          Line one
          Line two
        ---
        Run ./deploy.sh
        """)
        #expect(literal.name == "deploy")
        #expect(literal.description == "Line one\nLine two")
        #expect(literal.body.trimmingCharacters(in: .whitespacesAndNewlines) == "Run ./deploy.sh")
    }

    @Test func multiRootDiscoveryDedupAndSafetyGuards() throws {
        let root1 = try makeSkillDir([
            "calendar": """
            ---
            name: calendar
            description: Primary calendar helper.
            ---
            Primary calendar body.
            """,
            "huge": String(repeating: "a", count: SkillIndex.maxFileBytes + 1024),
        ])
        let root2 = try makeSkillDir([
            "calendar": """
            ---
            name: calendar
            description: Duplicate calendar helper that loses to root1.
            ---
            Secondary calendar body.
            """,
            "notes": """
            ---
            name: notes
            description: Search and save markdown notes.
            ---
            Notes guide body.
            """,
        ])
        let escapedTarget = FileManager.default.temporaryDirectory.appendingPathComponent("escaped-\(UUID().uuidString).md")
        try Data("SECRET".utf8).write(to: escapedTarget)
        let escapedDir = root2.appendingPathComponent("escaped-skill", isDirectory: true)
        try FileManager.default.createDirectory(at: escapedDir, withIntermediateDirectories: true)
        try FileManager.default.createSymbolicLink(at: escapedDir.appendingPathComponent("SKILL.md"), withDestinationURL: escapedTarget)

        defer {
            try? FileManager.default.removeItem(at: root1)
            try? FileManager.default.removeItem(at: root2)
            try? FileManager.default.removeItem(at: escapedTarget)
        }

        let index = SkillIndex(directories: [root1, root2])
        #expect(index.count == 2)
        #expect(index.relevant(for: "Welche Termine stehen im Kalender?", limit: 6).first?.description == "Primary calendar helper.")
        #expect(index.search("notes", limit: 8).map(\.name) == ["notes"])
        #expect(index.relevant(for: "bananenbrot backrezept", limit: 6).isEmpty)

        #expect(throws: Trouble.self) { _ = try index.read(name: "../etc/passwd") }
        #expect(throws: Trouble.self) { _ = try index.read(name: "escaped-skill") }
        #expect(throws: Trouble.self) { _ = try index.read(name: "huge") }
    }

    @Test func pilotAsksFirstTimeReusesWhenUnchangedAndReAsksOnDiskChange() async throws {
        let dir = try makeSkillDir([
            "calendar": """
            ---
            name: calendar
            description: Manage Apple Calendar events.
            ---
            Check today's events via calendar_tool.
            """,
            "weather": """
            ---
            name: weather
            description: Fetch local forecasts.
            ---
            Query weather endpoint.
            """,
        ])
        let storeRoot = FileManager.default.temporaryDirectory.appendingPathComponent("skill-store-\(UUID().uuidString)", isDirectory: true)
        defer {
            try? FileManager.default.removeItem(at: dir)
            try? FileManager.default.removeItem(at: storeRoot)
        }
        let store = Store(folder: storeRoot)
        let index = SkillIndex(directories: [dir], store: store)

        // 1. Declining first read blocks exposing body to brain.
        let (pDeclined, bDeclined) = pilot(Desk(Fake([])), [
            #"{"do":"skill","name":"calendar"}"# + "\n" + #"{"do":"look"}"#,
        ])
        pDeclined.skills = index
        let declinedQ = SkillApprovals()
        pDeclined.approve = { declinedQ.add($0); return false }
        let outDeclined = await pDeclined.run("Welche Termine habe ich im Kalender?")
        #expect(outDeclined?.status == .declined)
        #expect(declinedQ.all.count == 1)
        #expect(declinedQ.all[0].contains("Read local skill “calendar”"))
        #expect(bDeclined.asked.count == 1)

        // 2. Approving first read returns bounded guide and persists approval by SHA-256.
        let (p1, b1) = pilot(Desk(Fake([])), [
            #"{"do":"skill","name":"calendar"}"# + "\n" + #"{"do":"done","say":"Done"}"#,
            #"{"do":"answer","say":"Checked calendar instructions."}"#,
        ])
        p1.skills = index
        let approvals1 = SkillApprovals()
        p1.approve = { approvals1.add($0); return true }
        let out1 = await p1.run("Check calendar")
        #expect(out1?.status == .answer)
        #expect(out1?.say == "Checked calendar instructions.")
        #expect(approvals1.all.count == 1)
        #expect(b1.asked.count == 2)
        #expect(b1.asked[0].contains("- calendar: Manage Apple Calendar events."))
        #expect(!b1.asked[0].contains("Check today's events via calendar_tool."))
        #expect(b1.asked[1].contains("Local skill guide for calendar"))
        #expect(b1.asked[1].contains("Check today's events via calendar_tool."))

        // 3. Reloading same Store without changes skips re-asking.
        let indexReloaded = SkillIndex(directories: [dir], store: store)
        let (p2, _) = pilot(Desk(Fake([])), [
            #"{"do":"skill","name":"calendar"}"# + "\n" + #"{"do":"look"}"#,
            #"{"do":"answer","say":"Still allowed."}"#,
        ])
        p2.skills = indexReloaded
        let approvals2 = SkillApprovals()
        p2.approve = { approvals2.add($0); return false }
        let out2 = await p2.run("Check calendar again")
        #expect(out2?.status == .answer)
        #expect(approvals2.all.isEmpty)

        // 4. Modifying SKILL.md on disk changes SHA-256 hash and forces re-approval.
        try Data("""
        ---
        name: calendar
        description: Manage Apple Calendar events.
        ---
        MODIFIED instructions.
        """.utf8).write(to: dir.appendingPathComponent("calendar/SKILL.md"))
        indexReloaded.reload()

        let (p3, _) = pilot(Desk(Fake([])), [
            #"{"do":"skill","name":"calendar"}"# + "\n" + #"{"do":"look"}"#,
        ])
        p3.skills = indexReloaded
        let approvals3 = SkillApprovals()
        p3.approve = { approvals3.add($0); return false }
        let out3 = await p3.run("Check calendar after edit")
        #expect(out3?.status == .declined)
        #expect(approvals3.all.count == 1)
        #expect(approvals3.all[0].contains("changed since last approval"))

        // 5. Search step returns metadata without requiring approval; guest callers cannot access skills.
        let (pSearch, bSearch) = pilot(Desk(Fake([])), [
            #"{"do":"skill","search":"weather"}"# + "\n" + #"{"do":"done","say":"Found."}"#,
            #"{"do":"done","say":"Weather skill found."}"#,
        ])
        pSearch.skills = indexReloaded
        let outSearch = await pSearch.run("Find weather skill")
        #expect(outSearch?.status == .done)
        #expect(bSearch.asked.count == 2)
        #expect(bSearch.asked[1].contains("Matching local skills:"))
        #expect(!bSearch.asked[1].contains("Query weather endpoint."))

        let (pGuest, bGuest) = pilot(Desk(Fake([])), [
            #"{"do":"skill","name":"weather"}"# + "\n" + #"{"do":"done"}"#,
            #"{"do":"fail","say":"Not allowed."}"#,
        ])
        pGuest.skills = indexReloaded
        let outGuest = await pGuest.run("Read weather skill", guest: true)
        #expect(outGuest?.status == .fail)
        #expect(!bGuest.asked[0].contains("- weather:"))
    }

    @Test func germanTextLocalizesSkillApprovalPrompts() {
        #expect(Step(["do": "skill", "name": "calendar"]).told(nil) == "Read skill calendar")
        #expect(Step(["do": "skill", "search": "mail"]).told(nil) == "Searched skills")
        #expect(
            GermanText.question(Gate.skillQuestion(name: "calendar", changed: false))
                == "Lokalen Skill „calendar“ lesen? Seine Anweisungen sind nur Daten; Befehle fragen weiterhin vorher."
        )
        #expect(
            GermanText.question(Gate.skillQuestion(name: "calendar", changed: true))
                == "Der lokale Skill „calendar“ wurde seit der letzten Freigabe geändert. Neue Anweisungen lesen? Befehle fragen weiterhin vorher."
        )
    }
}
