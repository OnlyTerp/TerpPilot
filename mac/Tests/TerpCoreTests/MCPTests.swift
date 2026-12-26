import Foundation
import Testing
@testable import TerpCore

private final class FakeMCP: MCPHost, @unchecked Sendable {
    private let lock = NSLock()
    let items: [MCPToolInfo]
    var calls: [(server: String, tool: String, args: String)] = []
    var reply: @Sendable (String, String, [String: Any]) throws -> String = { _, _, _ in "mock result" }

    init(_ items: [MCPToolInfo]) { self.items = items }
    func catalog() -> [MCPToolInfo] { items }
    func has(server: String, tool: String) -> Bool { items.contains { $0.server == server && $0.name == tool } }
    func isReadOnly(server: String, tool: String) -> Bool { items.first { $0.server == server && $0.name == tool }?.readOnly ?? false }
    func call(server: String, tool: String, args: [String: Any]) async throws -> String {
        let json = (try? JSONSerialization.data(withJSONObject: args, options: [.sortedKeys, .withoutEscapingSlashes]))
            .flatMap { String(data: $0, encoding: .utf8) } ?? "{}"
        lock.withLock { calls.append((server, tool, json)) }
        return try reply(server, tool, args)
    }
    var recorded: [(server: String, tool: String, args: String)] { lock.withLock { calls } }
}

private final class Approvals: @unchecked Sendable {
    private let lock = NSLock()
    private var list: [String] = []
    func add(_ q: String) { lock.withLock { list.append(q) } }
    var all: [String] { lock.withLock { list } }
}

@Suite struct MCPTests {
    private let defaultTools = [
        MCPToolInfo(server: "notes", name: "search", description: "Search saved notes.", signature: "query*, limit?", readOnly: true),
        MCPToolInfo(server: "notes", name: "capture", description: "Save note to inbox.", signature: "content*", readOnly: false),
    ]

    @Test func readOnlyRunsWithoutApprovalAndFeedsNextTurn() async {
        let fakeMCP = FakeMCP(defaultTools)
        fakeMCP.reply = { _, _, _ in "Meeting with Ada at 14:00." }
        let (p, b) = pilot(Desk(Fake([])), [
            #"{"do":"mcp","server":"notes","tool":"search","args":{"query":"Ada"}}"# + "\n" + #"{"do":"look"}"#,
            #"{"do":"answer","say":"You have a meeting with Ada at 14:00."}"#,
        ])
        p.mcp = fakeMCP
        let approvals = Approvals()
        p.approve = { approvals.add($0); return false }

        let out = await p.run("What do my notes say about Ada?")
        #expect(out?.status == .answer)
        #expect(out?.say == "You have a meeting with Ada at 14:00.")
        #expect(approvals.all.isEmpty)
        #expect(fakeMCP.recorded.count == 1)
        #expect(b.asked.count == 2)
        #expect(b.asked[0].contains("notes.search(query*, limit?) [read-only]"))
        #expect(b.asked[1].contains("Meeting with Ada at 14:00."))
    }

    @Test func writeToolRequiresApproval() async {
        let fakeMCP = FakeMCP(defaultTools)
        let (p, _) = pilot(Desk(Fake([])), [
            #"{"do":"mcp","server":"notes","tool":"capture","args":{"content":"Buy coffee"}}"# + "\n" + #"{"do":"done","say":"Saved."}"#,
        ])
        p.mcp = fakeMCP
        let declined = Approvals()
        p.approve = { declined.add($0); return false }

        let out1 = await p.run("Save Buy coffee to notes")
        #expect(out1?.status == .declined)
        #expect(declined.all.count == 1)
        #expect(declined.all[0].contains("Use MCP tool notes.capture"))
        #expect(fakeMCP.recorded.isEmpty)

        let (p2, _) = pilot(Desk(Fake([])), [
            #"{"do":"mcp","server":"notes","tool":"capture","args":{"content":"Buy coffee"}}"# + "\n" + #"{"do":"done","say":"Saved."}"#,
            #"{"do":"done","say":"Saved in notes."}"#,
        ])
        p2.mcp = fakeMCP
        let accepted = Approvals()
        p2.approve = { accepted.add($0); return true }
        let out2 = await p2.run("Save Buy coffee to notes")
        #expect(out2?.status == .done)
        #expect(out2?.say == "Saved in notes.")
        #expect(accepted.all.count == 1)
        #expect(fakeMCP.recorded.count == 1)
    }

    @Test func unknownToolIsRejected() async {
        let fakeMCP = FakeMCP(defaultTools)
        let (p, _) = pilot(Desk(Fake([])), [
            #"{"do":"mcp","server":"notes","tool":"delete_page","args":{"slug":"secret"}}"# + "\n" + #"{"do":"done"}"#,
            #"{"do":"fail","say":"Not allowed."}"#,
        ])
        p.mcp = fakeMCP
        let out = await p.run("Delete secret")
        #expect(out?.status == .fail)
        #expect(fakeMCP.recorded.isEmpty)
    }

    @Test func sameTurnDoneForcesLookForMCP() async {
        let fakeMCP = FakeMCP(defaultTools)
        fakeMCP.reply = { _, _, _ in "Fact: 42" }
        let (p, b) = pilot(Desk(Fake([])), [
            #"{"do":"mcp","server":"notes","tool":"search","args":{"query":"42"}}"# + "\n" + #"{"do":"done","say":"Done"}"#,
            #"{"do":"done","say":"The fact is 42."}"#,
        ])
        p.mcp = fakeMCP
        let out = await p.run("Check 42")
        #expect(out?.status == .done)
        #expect(out?.say == "The fact is 42.")
        #expect(b.asked.count == 2)
        #expect(b.asked[1].contains("Fact: 42"))
    }

    @Test func guestsCannotListOrCallMCPTools() async {
        let fakeMCP = FakeMCP(defaultTools)
        let (p, b) = pilot(Desk(Fake([])), [
            #"{"do":"mcp","server":"notes","tool":"search","args":{"query":"Ada"}}"# + "\n" + #"{"do":"done"}"#,
            #"{"do":"fail","say":"MCP is not available for guests."}"#,
        ])
        p.mcp = fakeMCP
        let out = await p.run("Check notes for Ada", guest: true)
        #expect(out?.status == .fail)
        #expect(fakeMCP.recorded.isEmpty)
        #expect(!b.asked[0].contains("notes.search"))
    }

    @Test func realStdioJSONRPCServerAllowWriteFalseAndHubLifecycle() async throws {
        let script = #"""
import json, sys
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    mid = msg.get("id")
    method = msg.get("method")
    if method == "initialize":
        sys.stdout.write(json.dumps({"jsonrpc":"2.0","method":"notifications/message","params":{"text":"boot"}}) + "\n")
        sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":mid,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"mock","version":"1"}}}) + "\n")
        sys.stdout.flush()
    elif method == "tools/list":
        sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":mid,"result":{"tools":[
            {"name":"ping","description":"Ping test. Extra text.","annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","properties":{"q":{"type":"string"}},"required":["q"]}},
            {"name":"write_note","description":"Write a note.","annotations":{"readOnlyHint":False},"inputSchema":{"type":"object","properties":{"text":{"type":"string"}},"required":["text"]}}
        ]}}) + "\n")
        sys.stdout.flush()
    elif method == "tools/call":
        name = msg["params"]["name"]
        args = msg["params"].get("arguments", {})
        if args.get("q") == "fail":
            sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":mid,"result":{"isError":True,"content":[{"type":"text","text":"boom"}]}}) + "\n")
        else:
            sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":mid,"result":{"content":[{"type":"text","text":f"{name}:{args}"}]}}) + "\n")
        sys.stdout.flush()
"""#
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("mock-mcp-\(UUID().uuidString).py")
        try Data(script.utf8).write(to: url)
        defer { try? FileManager.default.removeItem(at: url) }

        let hub = MCPHub(configs: [MCPServerConfig(name: "mock", enabled: true, command: "/usr/bin/python3", args: [url.path])])
        defer { hub.closeAll() }
        await hub.warm()

        let tools = hub.catalog()
        #expect(tools.count == 2)
        #expect(hub.isReadOnly(server: "mock", tool: "ping"))
        #expect(!hub.isReadOnly(server: "mock", tool: "write_note"))
        #expect(tools.first { $0.name == "ping" }?.signature == "q*")

        let ok = try await hub.call(server: "mock", tool: "ping", args: ["q": "hello"])
        #expect(ok.contains("ping:") && ok.contains("hello"))

        do {
            _ = try await hub.call(server: "mock", tool: "ping", args: ["q": "fail"])
            Issue.record("Expected error for isError=true")
        } catch let t as Trouble {
            #expect(t.description == "boom")
        }

        let roHub = MCPHub(configs: [MCPServerConfig(name: "readonly", enabled: true, command: "/usr/bin/python3", args: [url.path], allowWrite: false)])
        defer { roHub.closeAll() }
        await roHub.warm()
        #expect(roHub.catalog().map(\.name) == ["ping"])
    }

    @Test func configDecodingClaudeImportAndGermanText() throws {
        let minimal = Data(#"[{"name":"notes","command":"/usr/local/bin/notes-mcp"}]"#.utf8)
        let decoded = try JSONDecoder().decode([MCPServerConfig].self, from: minimal)
        #expect(decoded.count == 1)
        #expect(decoded[0].enabled == true)
        #expect(decoded[0].args.isEmpty)
        #expect(decoded[0].allowWrite == true)

        let claude = #"""
        {
          "mcpServers": {
            "notes": {
              "command": "/opt/bin/notes-mcp",
              "args": ["--stdio"],
              "env": { "SECRET_KEY": "super-secret-value" }
            },
            "calendar": {
              "type": "stdio",
              "command": "/usr/local/bin/calendar-mcp",
              "args": []
            },
            "remote": {
              "type": "http",
              "url": "https://example.com/mcp"
            }
          }
        }
        """#
        let claudeURL = FileManager.default.temporaryDirectory.appendingPathComponent("claude-\(UUID().uuidString).json")
        try Data(claude.utf8).write(to: claudeURL)
        defer { try? FileManager.default.removeItem(at: claudeURL) }

        let imported = MCPImport.claudeConfigs(from: claudeURL)
        #expect(imported.map(\.name) == ["calendar", "notes"])
        let n = imported[1]
        #expect(n.enabled == false)
        #expect(n.env.isEmpty)
        #expect(n.envFrom == "claude")
        #expect(n.allowWrite == true)
        #expect(MCPImport.claudeEnv(for: "notes", from: claudeURL)["SECRET_KEY"] == "super-secret-value")

        #expect(Step(["do": "mcp", "server": "notes", "tool": "search"]).told(nil) == "Used notes.search")
        #expect(GermanText.question(Gate.mcpQuestion(server: "notes", tool: "capture", args: ["content": "Test"])) == "MCP-Tool ausführen: notes.capture")
        #expect(GermanText.question("Use MCP tool notes.ping") == "MCP-Tool ausführen: notes.ping")
    }
}
