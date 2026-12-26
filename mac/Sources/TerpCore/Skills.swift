import CryptoKit
import Foundation

/// Compact metadata for one local `SKILL.md` guide.
public struct SkillEntry: Equatable, Sendable {
    public let name: String
    public let description: String
    public let url: URL
    public let hash: String
    let nameTokens: Set<String>
    let tokens: Set<String>

    public init(name: String, description: String, url: URL, hash: String = "") {
        self.name = name
        self.description = description
        self.url = url
        self.hash = hash
        self.nameTokens = Set(Words.clean(name))
        self.tokens = Set(Words.clean(name + " " + description))
    }

    public var promptLine: String { "- \(name): \(description)" }
}

/// Full read result returned after verifying a local skill file and hash on disk.
public struct SkillDocument: Equatable, Sendable {
    public let name: String
    public let hash: String
    public let body: String

    public init(name: String, hash: String, body: String) {
        self.name = name
        self.hash = hash
        self.body = body
    }
}

public enum SkillApprovalState: Equatable, Sendable {
    case firstTime
    case changed
}

/// Read-only index of local skill guides exposed to Pilot and tests.
public protocol SkillHost: AnyObject, Sendable {
    var count: Int { get }
    func relevant(for goal: String, limit: Int) -> [SkillEntry]
    func search(_ query: String, limit: Int) -> [SkillEntry]
    func read(name: String) throws -> SkillDocument
    func approvalState(name: String, hash: String) -> SkillApprovalState?
    func recordApproval(name: String, hash: String)
}

/// Loads `*/SKILL.md` metadata from standard local skill directories and enforces path, size, and hash checks on read.
public final class SkillIndex: SkillHost, @unchecked Sendable {
    public static let maxFileBytes = 200_000
    public static var defaultDirectories: [URL] {
        let home = FileManager.default.homeDirectoryForCurrentUser
        return [
            home.appendingPathComponent(".agents/skills", isDirectory: true),
            home.appendingPathComponent(".claude/skills", isDirectory: true),
            home.appendingPathComponent(".codex/skills", isDirectory: true),
        ]
    }

    private let lock = NSLock()
    private let directories: [URL]
    private let store: Store?
    private var entries: [SkillEntry] = []
    private var approved: [String: String]

    public convenience init(directory: URL, store: Store? = nil) {
        self.init(directories: [directory], store: store)
    }

    public init(directories: [URL] = SkillIndex.defaultDirectories, store: Store? = nil) {
        self.directories = directories
        self.store = store
        self.approved = store?.load("skills-approved", [String: String]()) ?? [:]
        reload()
    }

    public var count: Int { lock.withLock { entries.count } }

    public func reload() {
        let fm = FileManager.default
        var seen = Set<String>()
        var loaded: [SkillEntry] = []
        for directory in directories {
            guard let dirs = try? fm.contentsOfDirectory(at: directory, includingPropertiesForKeys: nil, options: [.skipsHiddenFiles]) else {
                continue
            }
            for dir in dirs.sorted(by: { $0.lastPathComponent < $1.lastPathComponent }) {
                let folderName = dir.lastPathComponent
                if folderName.hasPrefix(".") { continue }
                let skillDir = dir.resolvingSymlinksInPath()
                let file = dir.appendingPathComponent("SKILL.md").resolvingSymlinksInPath()
                guard Self.isSafeRegularSkillFile(file, inside: skillDir),
                      let data = try? Data(contentsOf: file),
                      data.count <= Self.maxFileBytes,
                      let text = String(data: data, encoding: .utf8) else { continue }
                let parsed = Self.parseFrontmatter(text)
                let name = (parsed.name?.flat).flatMap { $0.isEmpty ? nil : $0 } ?? folderName
                let key = name.lowercased()
                guard seen.insert(key).inserted else { continue }
                let rawDesc = parsed.description?.flat ?? ""
                let desc = rawDesc.isEmpty ? "Local skill guide." : rawDesc.cut(140)
                let digest = Self.sha256Hex(data)
                loaded.append(SkillEntry(name: name, description: desc, url: file, hash: digest))
            }
        }
        lock.withLock { entries = loaded }
    }

    public func relevant(for goal: String, limit: Int = 6) -> [SkillEntry] {
        let hits = match(goal, limit: limit)
        if !hits.isEmpty { return hits }
        let tokens = Set(Words.clean(goal))
        if !tokens.intersection(["skill", "skills", "fähigkeit", "fähigkeiten", "fahigkeit", "fahigkeiten"]).isEmpty {
            return lock.withLock { Array(entries.prefix(limit)) }
        }
        return []
    }

    public func search(_ query: String, limit: Int = 8) -> [SkillEntry] {
        match(query, limit: limit)
    }

    public func read(name: String) throws -> SkillDocument {
        let wanted = name.trimmingCharacters(in: .whitespacesAndNewlines)
        let entry: SkillEntry? = lock.withLock {
            entries.first { $0.name.caseInsensitiveCompare(wanted) == .orderedSame }
        }
        guard let entry else { throw Trouble("There is no local skill called \(wanted.json)") }
        let skillDir = entry.url.deletingLastPathComponent().resolvingSymlinksInPath()
        let resolvedFile = entry.url.resolvingSymlinksInPath()
        guard Self.isSafeRegularSkillFile(resolvedFile, inside: skillDir) else {
            throw Trouble("Local skill \(entry.name.json) points outside its directory or is too large")
        }
        guard let data = try? Data(contentsOf: resolvedFile),
              data.count <= Self.maxFileBytes,
              let text = String(data: data, encoding: .utf8) else {
            throw Trouble("Could not read skill \(entry.name.json)")
        }
        let body = Self.parseFrontmatter(text).body.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !body.isEmpty else {
            throw Trouble("Local skill \(entry.name.json) has no usable instructions")
        }
        return SkillDocument(name: entry.name, hash: Self.sha256Hex(data), body: String(body.prefix(5000)))
    }

    public func approvalState(name: String, hash: String) -> SkillApprovalState? {
        let key = name.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        return lock.withLock {
            guard let prior = approved[key] else { return .firstTime }
            return prior == hash ? nil : .changed
        }
    }

    public func recordApproval(name: String, hash: String) {
        let key = name.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let snapshot = lock.withLock { () -> [String: String] in
            approved[key] = hash
            return approved
        }
        _ = store?.save("skills-approved", snapshot)
    }

    // MARK: - Safety & Parsing

    private static func isSafeRegularSkillFile(_ file: URL, inside skillDir: URL) -> Bool {
        let dirPrefix = skillDir.path.hasSuffix("/") ? skillDir.path : skillDir.path + "/"
        guard file.path.hasPrefix(dirPrefix) else { return false }
        guard FileManager.default.isReadableFile(atPath: file.path),
              let vals = try? file.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
              vals.isRegularFile == true,
              let size = vals.fileSize, size <= maxFileBytes else {
            return false
        }
        return true
    }

    static func sha256Hex(_ data: Data) -> String {
        SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }

    static func parseFrontmatter(_ raw: String) -> (name: String?, description: String?, body: String) {
        let normalized = raw.replacingOccurrences(of: "\r\n", with: "\n")
        let lines = normalized.components(separatedBy: "\n")
        guard lines.first?.trimmingCharacters(in: .whitespaces) == "---" else {
            return (nil, nil, normalized)
        }
        var endIndex: Int?
        for i in 1..<lines.count where lines[i].trimmingCharacters(in: .whitespaces) == "---" {
            endIndex = i
            break
        }
        guard let endIndex else { return (nil, nil, normalized) }

        var name: String?
        var description: String?
        var i = 1
        while i < endIndex {
            let line = lines[i]
            if line.first == " " || line.first == "\t" || !line.contains(":") {
                i += 1
                continue
            }
            let parts = line.split(separator: ":", maxSplits: 1, omittingEmptySubsequences: false)
            let key = parts[0].trimmingCharacters(in: .whitespaces).lowercased()
            let valPart = parts[1].trimmingCharacters(in: .whitespaces)
            if [">", ">-", "|", "|-"].contains(valPart) {
                let fold = valPart.hasPrefix(">")
                var block: [String] = []
                i += 1
                while i < endIndex {
                    let next = lines[i]
                    if next.isEmpty {
                        block.append("")
                        i += 1
                    } else if next.first == " " || next.first == "\t" {
                        block.append(next.trimmingCharacters(in: .whitespaces))
                        i += 1
                    } else {
                        break
                    }
                }
                let joined = fold
                    ? block.filter { !$0.isEmpty }.joined(separator: " ")
                    : block.joined(separator: "\n")
                if key == "name" { name = joined }
                else if key == "description" { description = joined }
                continue
            }
            let stripped = stripQuotes(valPart)
            if key == "name" { name = stripped }
            else if key == "description" { description = stripped }
            i += 1
        }
        let body = lines[(endIndex + 1)...].joined(separator: "\n")
        return (name, description, body)
    }

    private static func stripQuotes(_ s: String) -> String {
        guard s.count >= 2 else { return s }
        if (s.hasPrefix("\"") && s.hasSuffix("\"")) || (s.hasPrefix("'") && s.hasSuffix("'")) {
            return String(s.dropFirst().dropLast())
        }
        return s
    }

    private static let stopwords: Set<String> = [
        "was", "ist", "sind", "war", "die", "der", "das", "den", "dem", "ein", "eine", "einen", "einem",
        "und", "oder", "aber", "mein", "meine", "meinem", "meinen", "mir", "mich", "dir", "dich",
        "wie", "wer", "wo", "wann", "warum", "bitte", "kannst", "konntest", "magst", "wurdest",
        "soll", "muss", "gibt", "steht", "uber", "nach", "von", "mit", "auf", "fur", "aus", "bei",
        "zum", "zur", "hab", "habe", "the", "and", "for", "with", "what", "how", "from", "that",
        "this", "can", "you", "are", "about", "please", "tell", "show", "check", "find", "my",
        "have", "has", "use", "skill", "skills",
    ]

    private static let synonyms: [String: [String]] = [
        "kalender": ["calendar"],
        "termin": ["calendar"],
        "termine": ["calendar"],
        "mail": ["mail", "gmail"],
        "mails": ["mail", "gmail"],
        "email": ["mail", "gmail"],
        "emails": ["mail", "gmail"],
        "nachricht": ["message", "imessage"],
        "nachrichten": ["message", "imessage"],
        "aufgabe": ["task"],
        "aufgaben": ["task"],
        "notiz": ["note"],
        "notizen": ["note"],
        "wetter": ["weather"],
        "sicherheit": ["security"],
        "zusammenfassung": ["briefing"],
        "dokument": ["pdf", "parse"],
        "dokumente": ["pdf", "parse"],
    ]

    private func match(_ query: String, limit: Int) -> [SkillEntry] {
        let baseTokens = Words.clean(query).filter { $0.count >= 3 && !Self.stopwords.contains($0) }
        guard !baseTokens.isEmpty else { return [] }
        var expanded = Set(baseTokens)
        for tok in baseTokens {
            if let extra = Self.synonyms[tok] { expanded.formUnion(extra) }
        }
        let rawTrimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        let joinedQuery = Words.clean(query).joined(separator: " ")
        let snapshot = lock.withLock { entries }

        var scored: [(entry: SkillEntry, score: Int)] = []
        for entry in snapshot {
            var score = 0
            let cleanName = Words.clean(entry.name).joined(separator: " ")
            if entry.name.caseInsensitiveCompare(rawTrimmed) == .orderedSame
                || (!cleanName.isEmpty && (cleanName == joinedQuery || expanded.contains(cleanName))) {
                score += 6
            }
            let descOnly = entry.tokens.subtracting(entry.nameTokens)
            for tok in expanded {
                if entry.nameTokens.contains(tok) {
                    score += 4
                } else if descOnly.contains(tok) {
                    score += 2
                } else if tok.count >= 4, entry.tokens.contains(where: { $0.count >= 4 && ($0.hasPrefix(tok) || tok.hasPrefix($0)) }) {
                    score += 1
                }
            }
            if score >= 2 { scored.append((entry, score)) }
        }
        return Array(scored.sorted { ($0.score, $1.entry.name) > ($1.score, $0.entry.name) }.prefix(limit).map(\.entry))
    }
}
