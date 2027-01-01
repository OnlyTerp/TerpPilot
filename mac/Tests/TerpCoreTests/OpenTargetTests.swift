import Foundation
import Testing
@testable import TerpCore

@Suite struct OpenTargetTests {
    @Test func parsesFileNames() {
        #expect(OpenTarget.parse("Open draft.txt in whatever app normally opens it.") == .file("draft.txt"))
        #expect(OpenTarget.parse("open report.pdf") == .file("report.pdf"))
        #expect(OpenTarget.parse("Please pull up budget_2025.xlsx") == .file("budget_2025.xlsx"))
        #expect(OpenTarget.parse("show me the file notes.md") == .file("notes.md"))
        #expect(OpenTarget.parse("open \"summary.docx\"") == .file("summary.docx"))
    }

    @Test func parsesFolderNames() {
        #expect(OpenTarget.parse("open the Taxes folder") == .folder("Taxes"))
        #expect(OpenTarget.parse("open folder Invoices") == .folder("Invoices"))
        #expect(OpenTarget.parse("show me my Receipts folder") == .folder("Receipts"))
    }

    @Test func parsesLatestDownloadAndScreenshot() {
        #expect(OpenTarget.parse("open the pdf I just downloaded") == .latest(which: "download", kind: "pdf", when: ""))
        #expect(OpenTarget.parse("open my latest download") == .latest(which: "download", kind: nil, when: ""))
        #expect(OpenTarget.parse("open the screenshot I just took") == .latest(which: "screenshot", kind: nil, when: ""))
    }

    @Test(arguments: [
        "open TextEdit",
        "open Safari",
        "open Notes",
        "open Downloads",
        "open Documents",
        "open Desktop",
        "open Applications",
        "open https://example.com",
        "open example.com",
        "open a new tab",
        "open settings",
    ]) func ignoresNonFileTargets(_ goal: String) {
        #expect(OpenTarget.parse(goal) == nil)
    }

    @Test func matchesWindowTitlesStrictly() {
        #expect(OpenTarget.titleMatches("draft.txt", name: "draft.txt", allowStem: true))
        #expect(OpenTarget.titleMatches("draft.txt — Edited", name: "draft.txt", allowStem: true))
        #expect(OpenTarget.titleMatches("draft.txt - TextEdit", name: "draft.txt", allowStem: true))
        #expect(OpenTarget.titleMatches("draft — Edited", name: "draft.txt", allowStem: true))
        #expect(OpenTarget.titleMatches("draft", name: "draft.txt", allowStem: true))
        #expect(!OpenTarget.titleMatches("Untitled", name: "draft.txt", allowStem: true))
        #expect(!OpenTarget.titleMatches("other-draft.txt", name: "draft.txt", allowStem: true))
        #expect(!OpenTarget.titleMatches("draft.txt.bak", name: "draft.txt", allowStem: true))
        #expect(!OpenTarget.titleMatches("eggs", name: "draft.txt", allowStem: true))
        #expect(OpenTarget.titleMatches("Taxes", name: "Taxes", allowStem: false))
        #expect(!OpenTarget.titleMatches("Taxes 2025", name: "Taxes", allowStem: false))
    }

    @Test func documentAttributeIsAuthoritative() {
        let s = Fake([])
        s.title = "draft.txt"
        s.document = URL(fileURLWithPath: "/Users/ada/Desktop/draft.txt")
        let target = OpenTarget.file("draft.txt")
        #expect(target.matches(s, expectedPath: "/Users/ada/Desktop/draft.txt"))
        #expect(!target.matches(s, expectedPath: "/Users/ada/Documents/draft.txt"))
    }

    /// Reproduces the MacReal false-done: "Open draft.txt" answered by opening TextEdit
    /// (showing unrelated content). With 1 hit, Pilot refuses the false done, finds & opens
    /// the real file, and verifies a window with draft.txt appears.
    @Test func openAppAloneIsNotDoneAndOneHitIsOpened() async throws {
        let box = try TempFiles()
        let path = try box.file("Documents/Office/draft.txt", "real draft")
        let finder = Fake([]); finder.app = "Finder"; finder.bundle = "com.apple.finder"; finder.title = "Office"
        let textEditWrong = Fake([Row(id: 1, kind: .area, label: "text", value: "eggs\nflour\nsugar")])
        textEditWrong.app = "TextEdit"; textEditWrong.bundle = "com.apple.TextEdit"; textEditWrong.title = "Untitled"
        let textEditRight = Fake([Row(id: 2, kind: .area, label: "text", value: "real draft")])
        textEditRight.app = "TextEdit"; textEditRight.bundle = "com.apple.TextEdit"; textEditRight.title = "draft.txt"
        textEditRight.document = URL(fileURLWithPath: path)
        textEditRight.key = 9

        let d = Desk(finder)
        d.possible = [finder, textEditWrong]
        var openedPaths: [String] = []
        let hand = box.makeHand(onOpen: { p in
            openedPaths.append(p)
            d.front = textEditRight
            return true
        })

        let (p, _) = pilot(d, [#"{"do":"open","app":"TextEdit","say":"Opening draft.txt"}"#])
        p.filesHand = { hand }
        let out = await p.run("Open draft.txt in whatever app normally opens it.")
        #expect(out?.status == .done, "\(out?.say ?? "")")
        #expect(openedPaths == [path])
        #expect(out?.say.contains("draft.txt") == true)
    }

    /// Multiple matches must ask the user which one and open neither.
    @Test func multipleHitsAskWhichAndOpenNeither() async throws {
        let box = try TempFiles()
        _ = try box.file("Documents/draft.txt", "one")
        _ = try box.file("Desktop/draft.txt", "two")
        let textEdit = Fake([]); textEdit.app = "TextEdit"; textEdit.bundle = "com.apple.TextEdit"; textEdit.title = "Untitled"
        let d = Desk(textEdit); d.possible = [textEdit]
        var openedPaths: [String] = []
        let hand = box.makeHand(onOpen: { p in openedPaths.append(p); return true })

        let (p, _) = pilot(d, [#"{"do":"open","app":"TextEdit","say":"Opening draft.txt"}"#])
        p.filesHand = { hand }
        let out = await p.run("Open draft.txt")
        #expect(out?.status == .ask, "\(out?.say ?? "")")
        #expect(openedPaths.isEmpty)
        #expect(out?.say.contains("Documents/draft.txt") == true)
        #expect(out?.say.contains("Desktop/draft.txt") == true)
    }

    /// Zero matches must NOT count as done.
    @Test func zeroHitsSayNotFound() async throws {
        let box = try TempFiles()
        let textEdit = Fake([]); textEdit.app = "TextEdit"; textEdit.bundle = "com.apple.TextEdit"; textEdit.title = "Untitled"
        let d = Desk(textEdit); d.possible = [textEdit]
        var openedPaths: [String] = []
        let hand = box.makeHand(onOpen: { p in openedPaths.append(p); return true })

        let (p, _) = pilot(d, [#"{"do":"open","app":"TextEdit","say":"Opening missing.txt"}"#])
        p.filesHand = { hand }
        let out = await p.run("Open missing.txt")
        #expect(out?.status == .ask, "\(out?.say ?? "")")
        #expect(openedPaths.isEmpty)
        #expect(out?.say.contains("missing.txt") == true)
    }

    /// Folder name: opening Finder on Home is NOT done for "open the Taxes folder".
    @Test func folderTargetFindsAndOpensFolder() async throws {
        let box = try TempFiles()
        let folder = try box.folder("Documents/Taxes")
        let wrong = Fake([]); wrong.app = "Finder"; wrong.bundle = "com.apple.finder"; wrong.title = "Home"
        let right = Fake([]); right.app = "Finder"; right.bundle = "com.apple.finder"; right.title = "Taxes"; right.key = 8
        right.document = URL(fileURLWithPath: folder)
        let d = Desk(wrong); d.possible = [wrong]
        var openedPaths: [String] = []
        let hand = box.makeHand(onOpen: { p in openedPaths.append(p); d.front = right; return true })

        let (p, _) = pilot(d, [#"{"do":"open","app":"Finder","say":"Opening Taxes"}"#])
        p.filesHand = { hand }
        let out = await p.run("Open the Taxes folder")
        #expect(out?.status == .done, "\(out?.say ?? "")")
        #expect(openedPaths == [folder])
    }

    /// "Open the pdf I just downloaded in Preview": bypasses the knack regex and hits the brain's
    /// `open Preview` step. Opening Preview on another PDF must NOT count as done.
    @Test func latestPdfDownloadOpensNewestAndRejectsEmpty() async throws {
        let box = try TempFiles()
        let previewWrong = Fake([]); previewWrong.app = "Preview"; previewWrong.bundle = "com.apple.Preview"; previewWrong.title = "old.pdf"
        let d = Desk(previewWrong); d.possible = [previewWrong]
        var openedPaths: [String] = []
        let hand = box.makeHand(onOpen: { p in openedPaths.append(p); return true })

        // First: empty Downloads -> must NOT say done.
        let (pEmpty, _) = pilot(d, [#"{"do":"open","app":"Preview","say":"Opening the PDF"}"#])
        pEmpty.filesHand = { hand }
        let emptyOut = await pEmpty.run("Open the pdf I just downloaded in Preview")
        #expect(emptyOut?.status == .ask, "\(emptyOut?.say ?? "")")
        #expect(openedPaths.isEmpty)

        // Second: two PDFs in Downloads -> opens the newest one and verifies window.
        _ = try box.file("Downloads/older.pdf", "old", ago: 300)
        let newest = try box.file("Downloads/receipt.pdf", "new", ago: 5)
        let previewRight = Fake([]); previewRight.app = "Preview"; previewRight.bundle = "com.apple.Preview"; previewRight.title = "receipt.pdf"; previewRight.key = 10
        previewRight.document = URL(fileURLWithPath: newest)
        let hand2 = box.makeHand(onOpen: { p in openedPaths.append(p); d.front = previewRight; return true })

        let (pFull, _) = pilot(d, [#"{"do":"open","app":"Preview","say":"Opening the PDF"}"#])
        pFull.filesHand = { hand2 }
        let fullOut = await pFull.run("Open the pdf I just downloaded in Preview")
        #expect(fullOut?.status == .done, "\(fullOut?.say ?? "")")
        #expect(openedPaths == [newest])
    }
}

private final class TempFiles: @unchecked Sendable {
    let root: URL, home: URL, downloads: URL
    var ages: [String: Date] = [:]
    let clock = Date()
    init() throws {
        root = FileManager.default.temporaryDirectory.appendingPathComponent("terp-open-\(UUID().uuidString)").resolvingSymlinksInPath()
        home = root.appendingPathComponent("ada")
        downloads = home.appendingPathComponent("Downloads")
        for d in ["Desktop", "Documents", "Downloads"] {
            try FileManager.default.createDirectory(at: home.appendingPathComponent(d), withIntermediateDirectories: true)
        }
    }
    deinit { try? FileManager.default.removeItem(at: root) }
    @discardableResult func file(_ rel: String, _ text: String, ago: Double = 0) throws -> String {
        let u = home.appendingPathComponent(rel)
        try FileManager.default.createDirectory(at: u.deletingLastPathComponent(), withIntermediateDirectories: true)
        try Data(text.utf8).write(to: u)
        ages[u.standardizedFileURL.path] = clock.addingTimeInterval(-ago)
        return u.standardizedFileURL.path
    }
    @discardableResult func folder(_ rel: String) throws -> String {
        let u = home.appendingPathComponent(rel)
        try FileManager.default.createDirectory(at: u, withIntermediateDirectories: true)
        return u.standardizedFileURL.path
    }
    func makeHand(onOpen: @escaping (String) -> Bool) -> FilesHand {
        FilesHand(
            home: home,
            downloads: downloads,
            now: { [unowned self] in clock },
            pause: 0.01,
            front: { "com.apple.finder" },
            selected: { _ in [] },
            place: { [unowned self] _ in home.appendingPathComponent("Documents").path },
            open: onOpen,
            reveal: { _ in },
            package: { $0.hasSuffix(".app") || $0.hasSuffix(".pages") },
            odd: { _ in false },
            added: { [unowned self] in ages[URL(fileURLWithPath: $0).standardizedFileURL.path] },
            shots: { nil },
            isShot: { _ in false },
            trash: { _ in "" },
            untrash: { _, _ in },
            clip: { _ in true },
            disks: { [] },
            eject: { _ in },
            zip: { _, _, _ in },
            search: { [unowned self] name, folder, stopped in
                OpenTarget.walkStandardFolders(
                    name: name, folder: folder, home: home, downloads: downloads,
                    package: { $0.hasSuffix(".app") || $0.hasSuffix(".pages") }, stopped: stopped
                )
            }
        )
    }
}
