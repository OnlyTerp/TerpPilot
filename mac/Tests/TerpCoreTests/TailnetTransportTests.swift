import Foundation
import Testing
@testable import TerpCore

@Suite struct TailnetTransportTests {
    @Test func aFinalDNSDotUsesTheSameScopedATSException() throws {
        #expect(try WebBrain.serverBase("http://Model.Example.TS.NET.:8000/v1") == "http://model.example.ts.net:8000/v1")
        #expect(try WebBrain.serverBase("https://model.ts.net.example.org./v1") == "https://model.ts.net.example.org./v1")
    }

    @Test func thePackagedTransportPolicyAllowsOnlyTheTailnetException() throws {
        let mac = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        let plist = try #require(PropertyListSerialization.propertyList(from: Data(contentsOf: mac.appendingPathComponent("Support/Info.plist")), format: nil) as? [String: Any])
        let ats = try #require(plist["NSAppTransportSecurity"] as? [String: Any])
        #expect(ats["NSAllowsArbitraryLoads"] as? Bool != true)
        #expect(ats["NSAllowsArbitraryLoadsInWebContent"] as? Bool != true)
        let domains = try #require(ats["NSExceptionDomains"] as? [String: [String: Any]])
        #expect(Set(domains.keys) == ["ts.net"])
        #expect(domains["ts.net"]?["NSIncludesSubdomains"] as? Bool == true)
        #expect(domains["ts.net"]?["NSExceptionAllowsInsecureHTTPLoads"] as? Bool == true)
        #expect(domains["ts.net"]?["NSExceptionMinimumTLSVersion"] == nil)
    }

    @Test func aTailnetExceptionDoesNotAuthorizeKeysOverHTTP() throws {
        let brain = WebBrain(maker: .openai, address: "http://fixture.tailnet.ts.net:8000/v1", key: "synthetic-key", model: "fixture", rules: "")
        #expect(throws: Down.self) { try brain.request("synthetic request", nil) }
        let other = WebBrain(maker: .openai, address: "http://fixture.ts.net.example.org/v1", key: "", model: "fixture", rules: "")
        #expect(throws: Down.self) { try other.request("synthetic request", nil) }
    }

    @Test func redirectsStillCannotForwardARequestOutsideTheSelectedServer() async throws {
        let session = URLSession(configuration: .ephemeral)
        defer { session.invalidateAndCancel() }
        let from = try #require(URL(string: "http://fixture.tailnet.ts.net/v1/models"))
        let task = session.dataTask(with: from)
        let response = try #require(HTTPURLResponse(url: from, statusCode: 302, httpVersion: nil, headerFields: ["Location": "https://example.org/"]))
        let request = URLRequest(url: try #require(URL(string: "https://example.org/")))
        let redirect = await WebBrain.Stay().urlSession(session, task: task, willPerformHTTPRedirection: response, newRequest: request)
        #expect(redirect == nil)
        task.cancel()
    }
}
