import Foundation
import Testing
@testable import TerpCore

@Suite struct MacFreshWindows {
    @Test func askedThere() throws {
        let env = ProcessInfo.processInfo.environment
        guard let path = env["WINDOWS_CASES"], let tmp = env["RUNNER_TEMP"] else { return }
        let input = try Data(contentsOf: URL(fileURLWithPath: path))
        let cases = try #require(JSONSerialization.jsonObject(with: input) as? [[Any]])
        var report = [[String]]()
        for item in cases {
            let id = item[0] as! Int, kind = item[1] as! String, bundle = item[2] as! String
            let page = item[3] as! Bool, title = item[4] as! String, fields = item[5] as! [[String]]
            let step = Step(item[6] as! [String: Any]), typed = item[7] as! String, spoken = item[8] as! String
            let rows = fields.enumerated().map { i, f in
                Row(id: i + 1, kind: Kind(rawValue: f[0])!, label: f[1], value: f[2], hint: f[3], selected: f[4].isEmpty ? nil : f[4] == "1", web: page)
            }
            let s = Fake(rows)
            s.app = title; s.bundle = bundle; s.isBrowser = page; s.title = title
            s.url = page ? "https://example.org/test" : ""
            if let i = fields.firstIndex(where: { $0[5] == "1" }) { s.at = i + 1 }
            let risk = Gate.grave(step) ?? Gate.risk(step, s, typed: typed.isEmpty ? nil : (box: rows[0].label, text: typed), spoken: spoken)
            report.append([String(id), kind, risk ?? ""])
        }
        let dir = URL(fileURLWithPath: tmp).appendingPathComponent("score")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        try JSONEncoder().encode(report).write(to: dir.appendingPathComponent("windows.json"))
        print("APPROVALS", report.filter { !$0.last!.isEmpty }.count, "of", report.count)
    }
}
