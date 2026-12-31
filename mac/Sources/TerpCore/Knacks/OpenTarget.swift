import Foundation

/// A concrete file, folder, or newest download named in an "open ..." request.
/// Used to verify that `open` actually brought up a window showing the target
/// instead of trusting the model's `say` after launching an app.
enum OpenTarget: Equatable, Sendable {
    case file(String)
    case folder(String)
    case latest(which: String, kind: String?, when: String)

    var label: String {
        switch self {
        case .file(let name), .folder(let name): return name
        case .latest(let which, let kind, _):
            let what = kind.map { $0 == "pdf" ? "PDF" : $0 == "sound" ? "sound file" : $0 }
                ?? (which == "recording" ? "screen recording" : which == "screenshot" ? which : "download")
            return "latest \(what)"
        }
    }

    var isFolder: Bool {
        if case .folder = self { return true }
        return false
    }

    /// Standard folders that `MacDesktop.open` opens directly without searching.
    static let standardFolders: Set<String> = [
        "downloads", "documents", "desktop", "pictures", "applications",
        "movies", "music", "home", "trash", "bin",
    ]

    /// File extensions recognized in open requests (excludes web TLDs like .com/.org/.net/.io/.dev/.ai).
    static let fileExtensions: Set<String> = [
        "txt", "md", "markdown", "pdf", "doc", "docx", "rtf", "rtfd", "pages", "odt", "epub",
        "xls", "xlsx", "csv", "tsv", "numbers", "ods",
        "ppt", "pptx", "key", "odp",
        "png", "jpg", "jpeg", "heic", "heif", "gif", "webp", "tif", "tiff", "bmp", "avif", "psd", "svg",
        "mp3", "m4a", "wav", "aif", "aiff", "flac", "ogg", "aac",
        "mp4", "mov", "m4v", "webm", "mkv", "avi",
        "zip", "gz", "tgz", "7z", "rar", "tar", "dmg", "pkg",
        "json", "xml", "yaml", "yml", "toml", "ini", "cfg", "conf", "log", "html", "htm", "css",
        "swift", "py", "js", "ts", "jsx", "tsx", "c", "h", "cpp", "rs", "go", "java", "rb", "sh", "zsh", "sql", "ics",
    ]

    private static let openLead = Rule(#"^(?:please |can you |could you |would you |just )?(?:open(?: up)?|show(?: me)?|pull up|bring up|launch|load|view|reveal|let me see)\s+"#, .caseInsensitive)
    private static let folderNamed = Rule(#"^(?:the |my |an? )?(?:sub)?folder (?:called |named )?(.+?)$"#, .caseInsensitive)
    private static let trailingFolder = Rule(#"^(?:the |my |an? )?(.+?) (?:sub)?folder$"#, .caseInsensitive)
    private static let fileToken = Rule(#"(?:^|[\s"'“”‘’(\[])([A-Za-z0-9][A-Za-z0-9._-]*\.([A-Za-z0-9]{1,8}))(?=$|[\s"'“”‘’.,!?;:)\]])"#)
    private static let trailPlace = Rule(#"\s+(?:in (?:the )?finder|in (?:whatever|the) app\b.*|with (?:the )?default app\b.*|normally opens it.*)$"#, .caseInsensitive)
    private static let vagueFolder = Rule(#"^(?:this|that|these|those|it|them|the|my|a|an|current|same|new|other|another|wrong|last|parent|previous|next|project|repo|repository|home|settings|preferences|bookmarks|history|trash|downloads?|documents?|desktop|pictures?|applications?|movies?|music)$"#, .caseInsensitive)
    private static let urlLead = Rule(#"https?://|\bwww\."#, .caseInsensitive)

    static func parse(_ goal: String) -> OpenTarget? {
        let trimmed = goal.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, trimmed.count < 240 else { return nil }
        let plain = Reflexes.plain(trimmed)
        let latestCandidates = [trimmed, trimmed.replacingOccurrences(of: #"\s+(?:in|with|using)\s+[A-Za-z][A-Za-z0-9 ]{0,24}$"#, with: "", options: .regularExpression)]
        for cand in latestCandidates {
            if let step = FilesKnack().asked(Reflexes.plain(cand), cand),
               step["do"] == "files", step["act"] == "open",
               let which = step["which"], ["download", "screenshot", "recording", "finished"].contains(which) {
                return .latest(which: which, kind: step["kind"], when: step["when"] ?? "")
            }
        }
        guard !plain.isEmpty, openLead.has(trimmed), !urlLead.has(trimmed) else { return nil }
        var body = openLead.replace(trimmed, "")
        body = trailPlace.replace(body, "").trimmingCharacters(in: CharacterSet(charactersIn: " \"“”‘’',.!?;:"))
        // Look for an explicit file name with a recognized extension.
        let candidates = fileToken.all(body).compactMap { m -> String? in
            guard let full = m[1], let ext = m[2]?.lowercased(), fileExtensions.contains(ext) else { return nil }
            if full.contains("/") || full.contains("\\") || full.contains(":") { return nil }
            return full
        }
        if let file = candidates.first {
            return .file(file)
        }
        // Look for a named folder ("open the Taxes folder", "open folder Invoices").
        // Strip "in <App>" or trailing punctuation so "open the Taxes folder in Finder" works.
        if let m = folderNamed.full(body), let raw = m[1] {
            let name = cleanFolder(raw)
            if let name { return .folder(name) }
        }
        if let m = trailingFolder.full(body), let raw = m[1] {
            let name = cleanFolder(raw)
            if let name { return .folder(name) }
        }
        return nil
    }

    private static func cleanFolder(_ raw: String) -> String? {
        let t = raw.trimmingCharacters(in: CharacterSet(charactersIn: " \"“”‘’',.!?;:"))
        guard !t.isEmpty, t.count <= 80,
              !t.contains("/"), !t.contains("\\"), !t.contains(":"),
              !t.contains("*"), !t.contains("?"), !t.contains("\""),
              !t.unicodeScalars.contains(where: { [.control, .format, .lineSeparator, .paragraphSeparator].contains($0.properties.generalCategory) }) else { return nil }
        let low = t.lowercased()
        if standardFolders.contains(low) || vagueFolder.full(low) != nil { return nil }
        if t.split(whereSeparator: \.isWhitespace).count > 4 { return nil }
        return FilesKnack.clean(t)
    }

    /// Does `screen` actually show this target according to Accessibility `document` or `title`?
    func matches(_ screen: Screen?, expectedPath: String? = nil) -> Bool {
        guard let screen, !screen.isClosed else { return false }
        if let expectedPath {
            let wantURL = URL(fileURLWithPath: expectedPath).standardizedFileURL
            if let doc = screen.document?.standardizedFileURL {
                return doc.path == wantURL.path
            }
            let wantName = wantURL.lastPathComponent
            return Self.titleMatches(screen.title, name: wantName, allowStem: !isFolder)
        }
        switch self {
        case .file(let name):
            if let doc = screen.document, doc.lastPathComponent.lowercased() == name.lowercased() {
                return true
            }
            return Self.titleMatches(screen.title, name: name, allowStem: true)
        case .folder(let name):
            if let doc = screen.document, doc.lastPathComponent.lowercased() == name.lowercased() {
                return true
            }
            return Self.titleMatches(screen.title, name: name, allowStem: false)
        case .latest:
            // Without knowing the exact newest file path, we cannot confirm a random window is it.
            return false
        }
    }

    /// Match a window title against a file or folder name without accepting substrings
    /// like "other-draft.txt" or "draft.txt.bak".
    static func titleMatches(_ title: String, name: String, allowStem: Bool) -> Bool {
        let t = title.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let n = name.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        guard !t.isEmpty, !n.isEmpty else { return false }
        // Split off macOS window suffixes: "draft.txt — Edited", "draft.txt - TextEdit", "draft.txt — Locked".
        let head = t.components(separatedBy: " — ").first?
            .components(separatedBy: " - ").first?
            .trimmingCharacters(in: .whitespacesAndNewlines) ?? t
        if t == n || head == n { return true }
        if allowStem {
            let stem = (n as NSString).deletingPathExtension
            if !stem.isEmpty && (t == stem || head == stem) { return true }
        }
        // Also allow "TextEdit — draft.txt" or trailing filename segment.
        if let tail = t.components(separatedBy: " — ").last?.trimmingCharacters(in: .whitespacesAndNewlines), tail == n { return true }
        if let tail = t.components(separatedBy: " - ").last?.trimmingCharacters(in: .whitespacesAndNewlines), tail == n { return true }
        return false
    }

    /// Format a list of hits concisely for asking the user which one to open.
    static func displayPath(_ path: String, home: URL) -> String {
        let h = home.standardizedFileURL.path
        let p = URL(fileURLWithPath: path).standardizedFileURL.path
        if p.hasPrefix(h + "/") { return String(p.dropFirst(h.count + 1)) }
        return (p as NSString).lastPathComponent
    }

    /// Search for matching files/folders: front Finder folder first, then Desktop/Documents/Downloads + Spotlight via `hand.search`.
    func findHits(hand: FilesHand, frontFolder: String?, stopped: @escaping () -> Bool, isPrivate: (String) -> Bool = { _ in false }) -> [String] {
        guard case .file(let name) = self else {
            guard case .folder(let name) = self else { return [] }
            return Self.find(name: name, folder: true, hand: hand, frontFolder: frontFolder, stopped: stopped, isPrivate: isPrivate)
        }
        return Self.find(name: name, folder: false, hand: hand, frontFolder: frontFolder, stopped: stopped, isPrivate: isPrivate)
    }

    private static func find(name: String, folder: Bool, hand: FilesHand, frontFolder: String?, stopped: @escaping () -> Bool, isPrivate: (String) -> Bool) -> [String] {
        let want = name.lowercased()
        let wantStem = folder ? want : (want as NSString).deletingPathExtension
        var seen = Set<String>()
        var exact: [String] = []
        var stem: [String] = []

        func consider(_ raw: String) {
            let path = URL(fileURLWithPath: raw).standardizedFileURL.path
            guard seen.insert(path).inserted else { return }
            var isDir: ObjCBool = false
            guard FileManager.default.fileExists(atPath: path, isDirectory: &isDir) else { return }
            let actualFolder = isDir.boolValue && !hand.package(path)
            guard actualFolder == folder else { return }
            let homePath = hand.home.standardizedFileURL.path
            let rel = path.hasPrefix(homePath + "/") ? String(path.dropFirst(homePath.count + 1)) : path
            let parts = rel.split(separator: "/").map(String.init)
            guard let leaf = parts.last else { return }
            if parts.contains(where: { $0.hasPrefix(".") || isPrivate($0) }) || isPrivate((leaf as NSString).deletingPathExtension) { return }
            let low = leaf.lowercased()
            if low == want {
                exact.append(path)
            } else if !folder && !wantStem.isEmpty && (low as NSString).deletingPathExtension == wantStem && (want as NSString).pathExtension.isEmpty {
                stem.append(path)
            }
        }

        // 1. Front Finder folder (immediate, matches what the user is looking at).
        if let dir = frontFolder, !dir.isEmpty {
            let homePath = hand.home.standardizedFileURL.path
            let normDir = URL(fileURLWithPath: dir).standardizedFileURL.path
            let relDir = normDir.hasPrefix(homePath + "/") ? String(normDir.dropFirst(homePath.count + 1)) : normDir
            let dirParts = relDir.split(separator: "/").map(String.init)
            if !dirParts.contains(where: { $0.hasPrefix(".") || isPrivate($0) }),
               let entries = try? FileManager.default.contentsOfDirectory(atPath: dir) {
                for e in entries where !e.hasPrefix(".") {
                    if stopped() { break }
                    consider(dir + "/" + e)
                }
            }
        }
        // 2. Desktop, Documents, Downloads + Spotlight via hand.search.
        if !stopped() {
            for p in hand.search(name, folder, stopped) {
                if stopped() { break }
                consider(p)
            }
        }
        return !exact.isEmpty ? exact : stem
    }

    /// Bounded walk of Desktop/Documents/Downloads without Spotlight (also usable in tests).
    static func walkStandardFolders(name: String, folder: Bool, home: URL, downloads: URL, package: (String) -> Bool, maxDepth: Int = 4, maxEntries: Int = 12_000, stopped: () -> Bool = { false }, isPrivate: (String) -> Bool = { _ in false }) -> [String] {
        let want = name.lowercased()
        let wantStem = folder ? want : (want as NSString).deletingPathExtension
        let hasExt = !(want as NSString).pathExtension.isEmpty
        let roots = [
            home.appendingPathComponent("Desktop"),
            home.appendingPathComponent("Documents"),
            downloads,
        ]
        var seenRoots = Set<String>()
        var hits: [String] = []
        var visited = 0
        let skipDirs: Set<String> = ["node_modules", "site-packages", "Pods", "DerivedData", ".git"]

        func visit(_ dir: URL, depth: Int) {
            if depth > maxDepth || visited >= maxEntries || stopped() { return }
            guard let items = try? FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: [.isDirectoryKey, .isSymbolicLinkKey], options: [.skipsHiddenFiles]) else { return }
            for item in items {
                visited += 1
                if visited >= maxEntries || stopped() { return }
                let nameHere = item.lastPathComponent
                if isPrivate(nameHere) { continue }
                let low = nameHere.lowercased()
                let vals = try? item.resourceValues(forKeys: [.isDirectoryKey, .isSymbolicLinkKey])
                if vals?.isSymbolicLink == true { continue }
                let isDir = vals?.isDirectory == true
                let isPkg = isDir && package(item.path)
                let actualFolder = isDir && !isPkg

                if actualFolder == folder {
                    if low == want || (!folder && !hasExt && !wantStem.isEmpty && (low as NSString).deletingPathExtension == wantStem) {
                        hits.append(item.standardizedFileURL.path)
                    }
                }
                if actualFolder && !skipDirs.contains(nameHere) {
                    visit(item, depth: depth + 1)
                }
            }
        }

        for r in roots {
            let p = r.standardizedFileURL.path
            if seenRoots.insert(p).inserted {
                visit(r, depth: 0)
            }
        }
        return hits
    }
}
