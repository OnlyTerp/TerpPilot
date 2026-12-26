import Foundation

/// Configuration for one local stdio MCP server in `mcp.json`.
public struct MCPServerConfig: Codable, Equatable, Identifiable, Sendable {
    public var id: String { name }
    public var name: String
    public var enabled: Bool
    public var command: String
    public var args: [String]
    public var env: [String: String]
    public var envFrom: String?
    public var tools: [String]
    public var readOnly: [String]
    public var allowWrite: Bool

    public init(
        name: String,
        enabled: Bool = true,
        command: String,
        args: [String] = [],
        env: [String: String] = [:],
        envFrom: String? = nil,
        tools: [String] = [],
        readOnly: [String] = [],
        allowWrite: Bool = true
    ) {
        self.name = name
        self.enabled = enabled
        self.command = command
        self.args = args
        self.env = env
        self.envFrom = envFrom
        self.tools = tools
        self.readOnly = readOnly
        self.allowWrite = allowWrite
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        name = try c.decode(String.self, forKey: .name)
        command = try c.decode(String.self, forKey: .command)
        enabled = (try? c.decodeIfPresent(Bool.self, forKey: .enabled)) ?? true
        args = (try? c.decodeIfPresent([String].self, forKey: .args)) ?? []
        env = (try? c.decodeIfPresent([String: String].self, forKey: .env)) ?? [:]
        envFrom = try? c.decodeIfPresent(String.self, forKey: .envFrom)
        tools = (try? c.decodeIfPresent([String].self, forKey: .tools)) ?? []
        readOnly = (try? c.decodeIfPresent([String: Bool].self, forKey: .readOnly)).map { $0.filter(\.value).map(\.key) }
            ?? (try? c.decodeIfPresent([String].self, forKey: .readOnly))
            ?? []
        allowWrite = (try? c.decodeIfPresent(Bool.self, forKey: .allowWrite)) ?? true
    }
}

/// Compact description of one exposed MCP tool for the planner prompt and gate.
public struct MCPToolInfo: Equatable, Sendable {
    public let server: String
    public let name: String
    public let description: String
    public let signature: String
    public let readOnly: Bool

    public init(server: String, name: String, description: String, signature: String, readOnly: Bool) {
        self.server = server
        self.name = name
        self.description = description
        self.signature = signature
        self.readOnly = readOnly
    }

    public var promptLine: String {
        "- \(server).\(name)(\(signature)) [\(readOnly ? "read-only" : "asks")]: \(description)"
    }
}

/// Abstraction for Pilot and unit tests to inspect and invoke MCP tools.
public protocol MCPHost: AnyObject, Sendable {
    func catalog() -> [MCPToolInfo]
    func has(server: String, tool: String) -> Bool
    func isReadOnly(server: String, tool: String) -> Bool
    func call(server: String, tool: String, args: [String: Any]) async throws -> String
}

/// Imports stdio MCP server entries from `~/.claude.json` without copying secret env values.
public enum MCPImport {
    public static var defaultClaudeURL: URL {
        FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".claude.json")
    }

    public static func claudeConfigs(from url: URL? = nil) -> [MCPServerConfig] {
        let file = url ?? defaultClaudeURL
        guard let data = try? Data(contentsOf: file),
              let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let servers = root["mcpServers"] as? [String: Any] else { return [] }
        return servers.keys.sorted().compactMap { name in
            guard let cfg = servers[name] as? [String: Any],
                  let command = cfg["command"] as? String, !command.isEmpty else { return nil }
            let args = (cfg["args"] as? [Any])?.compactMap { $0 as? String } ?? []
            return MCPServerConfig(
                name: name,
                enabled: false,
                command: command,
                args: args,
                env: [:],
                envFrom: "claude",
                tools: [],
                readOnly: [],
                allowWrite: true
            )
        }
    }

    static func claudeEnv(for server: String, from url: URL? = nil) -> [String: String] {
        let file = url ?? defaultClaudeURL
        guard let data = try? Data(contentsOf: file),
              let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let servers = root["mcpServers"] as? [String: Any],
              let cfg = servers[server] as? [String: Any],
              let env = cfg["env"] as? [String: Any] else { return [:] }
        var out: [String: String] = [:]
        for (k, v) in env {
            if let s = v as? String { out[k] = s }
            else if let n = v as? NSNumber { out[k] = n.stringValue }
        }
        return out
    }
}

/// Manages one stdio MCP child process and its JSON-RPC 2.0 session.
actor MCPConnection {
    private final class ProcessHolder: @unchecked Sendable {
        private let lock = NSLock()
        private var current: Program?
        func set(_ p: Program?) { lock.withLock { current = p } }
        func killNow() {
            let p = lock.withLock { let old = current; current = nil; return old }
            p?.kill()
        }
    }

    private(set) var config: MCPServerConfig
    private var process: Program?
    private let holder = ProcessHolder()
    private var nextId = 1
    private var discovered: [MCPToolInfo] = []
    private var statusText = "Starting…"
    private let claudeURL: URL?

    init(config: MCPServerConfig, claudeURL: URL? = nil) {
        self.config = config
        self.claudeURL = claudeURL
    }

    func tools() -> [MCPToolInfo] { discovered }
    func status() -> String { statusText }

    func refresh() async -> (tools: [MCPToolInfo], status: String) {
        do {
            try await ensureReady()
            statusText = discovered.isEmpty ? "No matching tools" : "\(discovered.count) tools ready"
            return (discovered, statusText)
        } catch {
            statusText = error.localizedDescription.flat.cut(80)
            discovered = []
            return ([], statusText)
        }
    }

    func call(tool: String, argsData: Data) async throws -> String {
        try await ensureReady()
        guard discovered.contains(where: { $0.name == tool }) else {
            throw Trouble("MCP tool \(config.name).\(tool) is not available")
        }
        let args = (try? JSONSerialization.jsonObject(with: argsData) as? [String: Any]) ?? [:]
        let msg = try await request("tools/call", params: ["name": tool, "arguments": args], timeout: 30)
        if let err = msg["error"] as? [String: Any] {
            throw Trouble((err["message"] as? String) ?? "MCP error calling \(config.name).\(tool)")
        }
        guard let result = msg["result"] as? [String: Any] else {
            throw Trouble("MCP server \(config.name) gave no result")
        }
        let text = Self.extractText(from: result)
        if result["isError"] as? Bool == true {
            throw Trouble(text.isEmpty ? "MCP tool \(config.name).\(tool) failed" : text)
        }
        return text
    }

    func close() {
        process?.kill()
        process = nil
        holder.set(nil)
        discovered = []
        statusText = config.enabled ? "Stopped" : "Off"
    }

    nonisolated func killNow() {
        holder.killNow()
    }

    private func ensureReady() async throws {
        if let process, process.running, !discovered.isEmpty { return }
        close()
        guard config.enabled else { statusText = "Off"; return }
        guard let exe = Self.resolve(config.command) else {
            throw Trouble("Command not found: \(config.command)")
        }
        var addEnv = config.envFrom == "claude" ? MCPImport.claudeEnv(for: config.name, from: claudeURL) : [:]
        for (k, v) in config.env { addEnv[k] = v }

        let proc = try Program(exe, config.args, add: addEnv)
        process = proc
        holder.set(proc)

        do {
            let initResp = try await request("initialize", params: [
                "protocolVersion": "2024-11-05",
                "capabilities": [String: Any](),
                "clientInfo": ["name": "TerpPilot", "version": "1.0"],
            ], timeout: 12)
            if let err = initResp["error"] as? [String: Any] {
                throw Trouble((err["message"] as? String) ?? "MCP initialize failed")
            }
            try proc.send(["jsonrpc": "2.0", "method": "notifications/initialized"])
            let listResp = try await request("tools/list", params: [String: Any](), timeout: 12)
            if let err = listResp["error"] as? [String: Any] {
                throw Trouble((err["message"] as? String) ?? "MCP tools/list failed")
            }
            let rawTools = ((listResp["result"] as? [String: Any])?["tools"] as? [[String: Any]]) ?? []
            discovered = Self.filterTools(rawTools, config: config)
        } catch {
            close()
            throw error
        }
    }

    private func request(_ method: String, params: [String: Any]?, timeout: Double) async throws -> [String: Any] {
        guard let p = process, p.running else { throw Trouble("MCP server \(config.name) is not running") }
        let id = nextId
        nextId += 1
        var req: [String: Any] = ["jsonrpc": "2.0", "id": id, "method": method]
        if let params { req["params"] = params }
        try p.send(req)

        return try await withThrowingTaskGroup(of: [String: Any].self) { group in
            group.addTask {
                while true {
                    let msg = try await p.json()
                    if let respId = Self.intID(msg["id"]), respId == id { return msg }
                }
            }
            group.addTask { [name = config.name] in
                try await Task.sleep(for: .seconds(timeout))
                throw Trouble("MCP server \(name) timed out")
            }
            defer { group.cancelAll() }
            do {
                guard let first = try await group.next() else { throw Trouble("MCP server \(config.name) closed") }
                return first
            } catch {
                close()
                throw error
            }
        }
    }

    private static func resolve(_ command: String) -> URL? {
        if command.hasPrefix("/") {
            return FileManager.default.isExecutableFile(atPath: command) ? URL(fileURLWithPath: command) : nil
        }
        return Program.find(command) ?? ["/usr/bin/\(command)", "/bin/\(command)"]
            .first(where: { FileManager.default.isExecutableFile(atPath: $0) })
            .map { URL(fileURLWithPath: $0) }
    }

    private static func intID(_ raw: Any?) -> Int? {
        if let i = raw as? Int { return i }
        if let n = raw as? NSNumber, CFGetTypeID(n) != CFBooleanGetTypeID() { return n.intValue }
        if let s = raw as? String { return Int(s) }
        return nil
    }

    private static func filterTools(_ rawTools: [[String: Any]], config: MCPServerConfig) -> [MCPToolInfo] {
        let allow = Set(config.tools)
        let explicitRO = Set(config.readOnly)
        var parsed: [MCPToolInfo] = []
        for raw in rawTools {
            guard let name = raw["name"] as? String, !name.isEmpty else { continue }
            if !allow.isEmpty && !allow.contains(name) { continue }
            let ann = raw["annotations"] as? [String: Any]
            let isRO = (ann?["readOnlyHint"] as? Bool == true) || explicitRO.contains(name)
            if !config.allowWrite && !isRO { continue }
            let desc = compactDescription((raw["description"] as? String) ?? "")
            let sig = compactSignature(raw["inputSchema"] as? [String: Any])
            parsed.append(MCPToolInfo(server: config.name, name: name, description: desc, signature: sig, readOnly: isRO))
        }
        if !allow.isEmpty {
            let order = Dictionary(uniqueKeysWithValues: config.tools.enumerated().map { ($1, $0) })
            return parsed.sorted { (order[$0.name] ?? Int.max) < (order[$1.name] ?? Int.max) }
        }
        return Array(parsed.sorted { ($0.readOnly ? 0 : 1, $0.name) < ($1.readOnly ? 0 : 1, $1.name) }.prefix(20))
    }

    private static func compactDescription(_ text: String) -> String {
        let clean = text.flat
        guard !clean.isEmpty else { return "no description" }
        if let dot = clean.firstIndex(of: "."), clean.distance(from: clean.startIndex, to: dot) <= 110 {
            return String(clean[...dot])
        }
        return clean.cut(110)
    }

    private static func compactSignature(_ schema: [String: Any]?) -> String {
        guard let props = schema?["properties"] as? [String: Any], !props.isEmpty else { return "" }
        let req = Set((schema?["required"] as? [Any])?.compactMap { $0 as? String } ?? [])
        let sorted = props.keys.sorted { (req.contains($0) ? 0 : 1, $0) < (req.contains($1) ? 0 : 1, $1) }
        let items = sorted.prefix(8).map { $0 + (req.contains($0) ? "*" : "?") }
        return items.joined(separator: ", ") + (sorted.count > 8 ? ", …" : "")
    }

    private static func extractText(from result: [String: Any]) -> String {
        if let content = result["content"] as? [[String: Any]] {
            let blocks = content.compactMap { item -> String? in
                guard item["type"] as? String == "text" else { return nil }
                return item["text"] as? String
            }
            if !blocks.isEmpty { return blocks.joined(separator: "\n") }
        }
        if let data = try? JSONSerialization.data(withJSONObject: result, options: [.sortedKeys, .withoutEscapingSlashes]),
           let json = String(data: data, encoding: .utf8) {
            return json
        }
        return ""
    }
}

/// Thread-safe hub managing enabled stdio MCP servers for Pilot and the UI.
public final class MCPHub: MCPHost, @unchecked Sendable {
    private let lock = NSLock()
    private var configs: [MCPServerConfig]
    private var connections: [String: MCPConnection] = [:]
    private var tools: [MCPToolInfo] = []
    private var statuses: [String: String] = [:]
    private let claudeURL: URL?
    public var onChange: (@Sendable () -> Void)?

    public init(configs: [MCPServerConfig] = [], claudeURL: URL? = nil) {
        self.configs = configs
        self.claudeURL = claudeURL
        for c in configs { statuses[c.name] = c.enabled ? "Starting…" : "Off" }
    }

    public func catalog() -> [MCPToolInfo] { lock.withLock { tools } }

    public func has(server: String, tool: String) -> Bool {
        lock.withLock { tools.contains { $0.server == server && $0.name == tool } }
    }

    public func isReadOnly(server: String, tool: String) -> Bool {
        lock.withLock { tools.first { $0.server == server && $0.name == tool }?.readOnly ?? false }
    }

    public func status() -> [String: String] { lock.withLock { statuses } }

    public func update(_ newConfigs: [MCPServerConfig]) async {
        let oldConns: [MCPConnection] = lock.withLock {
            var removed: [MCPConnection] = []
            for (name, conn) in connections {
                guard let next = newConfigs.first(where: { $0.name == name }), next.enabled, next == configs.first(where: { $0.name == name }) else {
                    removed.append(conn)
                    connections.removeValue(forKey: name)
                    continue
                }
            }
            configs = newConfigs
            var nextStatuses: [String: String] = [:]
            for c in newConfigs {
                nextStatuses[c.name] = c.enabled ? (statuses[c.name] ?? "Starting…") : "Off"
            }
            statuses = nextStatuses
            return removed
        }
        for conn in oldConns { await conn.close() }
        await warm()
    }

    public func warm() async {
        let active: [(String, MCPConnection)] = lock.withLock {
            var list: [(String, MCPConnection)] = []
            for c in configs {
                guard c.enabled else {
                    statuses[c.name] = "Off"
                    continue
                }
                let conn = connections[c.name] ?? MCPConnection(config: c, claudeURL: claudeURL)
                connections[c.name] = conn
                list.append((c.name, conn))
            }
            return list
        }
        await withTaskGroup(of: (String, [MCPToolInfo], String).self) { group in
            for (name, conn) in active {
                group.addTask {
                    let res = await conn.refresh()
                    return (name, res.tools, res.status)
                }
            }
            var byServer: [String: [MCPToolInfo]] = [:]
            var nextStatuses: [String: String] = [:]
            for await (name, found, st) in group {
                byServer[name] = found
                nextStatuses[name] = st
            }
            lock.withLock {
                var merged: [MCPToolInfo] = []
                for c in configs {
                    if c.enabled {
                        statuses[c.name] = nextStatuses[c.name] ?? "Off"
                        merged += byServer[c.name] ?? []
                    } else {
                        statuses[c.name] = "Off"
                    }
                }
                tools = merged
            }
        }
        onChange?()
    }

    public func call(server: String, tool: String, args: [String: Any]) async throws -> String {
        let conn: MCPConnection? = lock.withLock { connections[server] }
        guard let conn else { throw Trouble("MCP server \(server) is not enabled") }
        let data = try JSONSerialization.data(withJSONObject: args, options: [])
        return try await conn.call(tool: tool, argsData: data)
    }

    public func closeAll() {
        let all: [MCPConnection] = lock.withLock {
            let list = Array(connections.values)
            connections = [:]
            tools = []
            for c in configs { statuses[c.name] = c.enabled ? "Stopped" : "Off" }
            return list
        }
        for conn in all { conn.killNow() }
    }
}
