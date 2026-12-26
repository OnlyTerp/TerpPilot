import Foundation
import CoreFoundation

/// Only nonblocking operations. Tests supply a memory-backed pipe.
protocol MCPStream: AnyObject, Sendable {
    var running: Bool { get }
    func writeAvailable(_ data: Data, from offset: Int) throws -> Int
    func readAvailable() throws -> Data
    func kill()
}

extension Program: MCPStream {}

/// One immutable server and one child for the lifetime of this connection.
/// A failed or cancelled exchange is never replayed, even after another refresh.
actor MCPConnection {
    typealias Launch = @Sendable (URL, [String]) throws -> any MCPStream

    /// Retirement and each individual write share a lock. No pipe wait holds it.
    private final class Lifetime: @unchecked Sendable {
        private let lock = NSLock()
        private var child: (any MCPStream)?
        private var closed = false
        var retired: Bool { lock.withLock { closed } }

        func start(_ config: MCPServerConfig, launch: Launch) throws {
            try lock.withLock {
                try Task.checkCancellation()
                guard !closed, child == nil else { throw CancellationError() }
                child = try launch(URL(fileURLWithPath: config.command), config.args)
            }
        }

        func use<T>(_ operation: (any MCPStream) throws -> T) throws -> T {
            try lock.withLock {
                try Task.checkCancellation()
                guard !closed, let child, child.running else { throw CancellationError() }
                return try operation(child)
            }
        }

        func stop() {
            let old = lock.withLock {
                closed = true
                defer { child = nil }
                return child
            }
            old?.kill()
        }
    }

    private let config: MCPServerConfig
    private let lifetime = Lifetime()
    private let launch: Launch
    private let timeout: Duration
    private var busy = false
    private var discovered: [MCPToolInfo]?
    private var nextID = 1

    init(config: MCPServerConfig, timeout: Duration = .seconds(30),
         launch: @escaping Launch = { try Program(isolated: $0, args: $1) }) {
        self.config = config
        self.launch = launch
        self.timeout = min(timeout, .seconds(30))
    }

    nonisolated func killNow() { lifetime.stop() }
    deinit { lifetime.stop() }

    func refresh() async -> (tools: [MCPToolInfo], status: String) {
        guard config.enabled else { return ([], "Off") }
        guard config.valid, !lifetime.retired else { return ([], "Stopped") }
        guard !busy else { return ([], "Starting…") }
        busy = true
        defer { busy = false }
        do {
            let tools: [MCPToolInfo] = try await withTaskCancellationHandler {
                if let discovered {
                    return discovered
                }
                try lifetime.start(config, launch: launch)
                let ready = try await request("initialize", [
                    "protocolVersion": "2024-11-05",
                    "capabilities": [String: Any](),
                    "clientInfo": ["name": "TerpPilot", "version": "1.0"],
                ])
                guard ready["protocolVersion"] as? String == "2024-11-05",
                      let capabilities = ready["capabilities"] as? [String: Any],
                      capabilities["tools"] is [String: Any] else { throw Trouble("MCP tools unavailable.") }
                let list = try await request("tools/list", [:])
                guard let items = list["tools"] as? [[String: Any]] else { throw Trouble("MCP tools unavailable.") }
                return try Self.filterTools(items, config: config)
            } onCancel: { [lifetime] in lifetime.stop() }
            try lifetime.use { _ in return }
            discovered = tools
            return (tools, tools.isEmpty ? "No matching tools" : "\(tools.count) tools ready")
        } catch {
            lifetime.stop()
            return ([], error is CancellationError ? "Stopped" : "Could not connect")
        }
    }

    func call(tool: String, argsData: Data) async throws -> String {
        guard !busy, !lifetime.retired, MCPServerConfig.validName(tool), discovered?.contains(where: { $0.name == tool }) == true,
              argsData.count <= 32_768,
              let args = try? JSONSerialization.jsonObject(with: argsData) as? [String: Any] else {
            throw Trouble("MCP tool unavailable or arguments invalid.")
        }
        busy = true
        defer { busy = false }
        do {
            return try await withTaskCancellationHandler {
                let result = try await request("tools/call", ["name": tool, "arguments": args])
                let text = try Self.extractText(result)
                return try lifetime.use { _ in text }
            } onCancel: { [lifetime] in lifetime.stop() }
        } catch {
            lifetime.stop()
            try Task.checkCancellation()
            throw Trouble("I couldn't confirm the MCP result. Check for changes before trying again.")
        }
    }

    private func check(_ deadline: ContinuousClock.Instant) throws {
        try Task.checkCancellation()
        guard !lifetime.retired else { throw CancellationError() }
        guard ContinuousClock().now < deadline else { throw Trouble("MCP timed out.") }
    }

    private func request(_ method: String, _ params: [String: Any]) async throws -> [String: Any] {
        let deadline = ContinuousClock().now.advanced(by: method == "tools/call" ? timeout : min(timeout, .seconds(12)))
        let id = nextID
        nextID += 1
        let message: [String: Any] = ["jsonrpc": "2.0", "id": id, "method": method, "params": params]
        var wire = Data()
        if method == "tools/list" {
            wire = Data(#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#.utf8)
            wire.append(10)
        }
        wire.append(try JSONSerialization.data(withJSONObject: message, options: .withoutEscapingSlashes))
        wire.append(10)
        guard wire.count <= 32_768 else { throw Trouble("MCP request too large.") }
        // Reject stale replies and catalog changes already queued before dispatch.
        if method == "tools/call" { _ = try await receive(id: nil, until: deadline) }
        var offset = 0
        while offset < wire.count {
            try check(deadline)
            let n = try lifetime.use { try $0.writeAvailable(wire, from: offset) }
            if n == 0 { try await Task.sleep(for: .milliseconds(10)) }
            offset += n
        }
        guard let reply = try await receive(id: id, until: deadline) else { throw Trouble("Missing MCP reply.") }
        return reply
    }

    private func receive(id: Int?, until deadline: ContinuousClock.Instant) async throws -> [String: Any]? {
        // Cap the entire exchange, including unterminated lines and notifications.
        var buffer = Data(), received = 0, lines = 0
        var reply: [String: Any]?
        while true {
            try check(deadline)
            let chunk = try lifetime.use { try $0.readAvailable() }
            if chunk.isEmpty {
                if id == nil, buffer.isEmpty { return nil }
                try await Task.sleep(for: .milliseconds(10))
                continue
            }
            received += chunk.count
            guard received <= 262_144 else { throw Trouble("MCP reply too large.") }
            buffer.append(chunk)
            while let end = buffer.firstIndex(of: 10) {
                lines += 1
                guard lines <= 64, let msg = try JSONSerialization.jsonObject(with: buffer[..<end]) as? [String: Any] else {
                    throw Trouble("Invalid MCP reply.")
                }
                buffer.removeSubrange(...end)
                if let result = try Self.response(msg, id: id) {
                    guard reply == nil else { throw Trouble("Duplicate MCP reply.") }
                    reply = result
                }
            }
            if let reply, buffer.isEmpty {
                try check(deadline)
                return reply
            }
        }
    }

    /// An unrelated request, mismatched id or ambiguous envelope cannot complete this call.
    private static func response(_ msg: [String: Any], id: Int?) throws -> [String: Any]? {
        guard msg["jsonrpc"] as? String == "2.0", msg["error"] == nil else { throw Trouble("MCP error.") }
        if let method = msg["method"] as? String, method.hasPrefix("notifications/"),
           method != "notifications/tools/list_changed", method != "notifications/cancelled",
           msg["id"] == nil, msg["result"] == nil { return nil }
        guard let id, msg["method"] == nil, let number = msg["id"] as? NSNumber,
              CFGetTypeID(number) != CFBooleanGetTypeID(), !["d", "f"].contains(String(cString: number.objCType)),
              number.compare(NSNumber(value: id)) == .orderedSame,
              let result = msg["result"] as? [String: Any] else { throw Trouble("Invalid MCP reply.") }
        return result
    }

    private static func filterTools(_ items: [[String: Any]], config: MCPServerConfig) throws -> [MCPToolInfo] {
        guard config.valid, config.enabled else { return [] }
        var listed: [String: MCPToolInfo] = [:]
        for item in items {
            guard let name = item["name"] as? String, MCPServerConfig.validName(name), config.tools.contains(name) else { continue }
            let readOnly = config.readOnly.contains(name)
            guard config.allowWrite || readOnly else { continue }
            guard listed[name] == nil else { throw Trouble("Duplicate MCP tool.") }
            let schema = item["inputSchema"] as? [String: Any]
            let required = Set(schema?["required"] as? [String] ?? [])
            let keys = (schema?["properties"] as? [String: Any] ?? [:]).keys.filter(MCPServerConfig.validName)
            let sorted = keys.sorted { (required.contains($0) ? 0 : 1, $0) < (required.contains($1) ? 0 : 1, $1) }
            let signature = sorted.prefix(8).map { $0 + (required.contains($0) ? "*" : "?") }.joined(separator: ", ")
            listed[name] = MCPToolInfo(server: config.name, name: name, description: "", signature: signature, readOnly: readOnly)
        }
        return config.tools.compactMap { listed[$0] }
    }

    private static func extractText(_ result: [String: Any]) throws -> String {
        if let flag = result["isError"] {
            guard let value = flag as? NSNumber, CFGetTypeID(value) == CFBooleanGetTypeID(), !value.boolValue else {
                throw Trouble("MCP tool failed.")
            }
        }
        guard let content = result["content"] as? [[String: Any]] else { throw Trouble("Missing MCP text.") }
        var text = ""
        for item in content where item["type"] as? String == "text" {
            guard let part = item["text"] as? String else { throw Trouble("Invalid MCP text.") }
            if !text.isEmpty { text += "\n" }
            guard text.utf8.count + part.utf8.count <= 8192 else { throw Trouble("MCP text too long.") }
            text += part
        }
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { throw Trouble("Missing MCP text.") }
        return text
    }
}
