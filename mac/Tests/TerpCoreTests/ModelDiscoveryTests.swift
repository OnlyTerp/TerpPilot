import Foundation
import Network
import Testing
@testable import TerpCore

private let stubModels = #"{"object":"list","data":[{"id":"local-model-a"},{"id":"local-model-b"}]}"#

/// A local HTTP stub for model discovery. It records each request and answers from the test's closure.
private final class ModelServer: @unchecked Sendable {
    struct Request: Sendable {
        let method: String, path: String, authorization: String?
    }
    struct Response: Sendable {
        let status: Int, type: String, body: String, location: String?
        init(_ status: Int, _ body: String, type: String = "application/json", location: String? = nil) {
            self.status = status; self.type = type; self.body = body; self.location = location
        }
    }

    private let listener = try! NWListener(using: .tcp, on: .any), lock = NSLock()
    private var recorded: [Request] = []
    private let answer: @Sendable (Request) -> Response
    var requests: [Request] { lock.withLock { recorded } }

    init(_ answer: @escaping @Sendable (Request) -> Response) { self.answer = answer }

    func start() async -> String {
        listener.newConnectionHandler = { [self] connection in
            connection.start(queue: .global())
            read(connection, Data())
        }
        await withCheckedContinuation { ready in
            listener.stateUpdateHandler = { if case .ready = $0 { ready.resume() } }
            listener.start(queue: .global())
        }
        return "http://127.0.0.1:\(listener.port!.rawValue)"
    }

    func stop() { listener.cancel() }

    private func read(_ connection: NWConnection, _ already: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 1 << 20) { [self] data, _, complete, error in
            let all = already + (data ?? Data())
            if let end = all.range(of: Data("\r\n\r\n".utf8)) {
                let lines = String(decoding: all[..<end.lowerBound], as: UTF8.self).split(separator: "\r\n")
                let first = lines.first?.split(separator: " ") ?? []
                let request = Request(
                    method: first.first.map(String.init) ?? "",
                    path: first.dropFirst().first.map(String.init) ?? "",
                    authorization: lines.first { $0.lowercased().hasPrefix("authorization:") }
                        .map { $0.dropFirst("authorization:".count).trimmingCharacters(in: .whitespaces) }
                )
                lock.withLock { recorded.append(request) }
                return reply(connection, answer(request))
            }
            if !complete, error == nil { read(connection, all) }
        }
    }

    private func reply(_ connection: NWConnection, _ response: Response) {
        let body = Data(response.body.utf8)
        let redirect = response.location.map { "Location: \($0)\r\n" } ?? ""
        let head = "HTTP/1.1 \(response.status) Stub\r\nContent-Type: \(response.type)\r\n\(redirect)Content-Length: \(body.count)\r\nConnection: close\r\n\r\n"
        connection.send(content: Data(head.utf8) + body, completion: .contentProcessed { _ in
            connection.send(content: nil, contentContext: .finalMessage, isComplete: true, completion: .contentProcessed { _ in connection.cancel() })
        })
    }
}

@Suite struct ModelDiscovery {
    @Test func pathlessAddressFindsModelsUnderV1() async throws {
        let server = ModelServer { request in
            switch request.path {
            case "/models": .init(404, #"{"error":"not found"}"#)
            case "/v1/models": .init(200, stubModels)
            default: .init(404, #"{"error":"unexpected route"}"#)
            }
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "")
        #expect(found.address == address + "/v1")
        #expect(found.names == ["local-model-a", "local-model-b"])
        #expect(server.requests.map(\.path) == ["/models", "/v1/models"])
    }

    @Test func trailingSlashOnPathlessAddressIsFine() async throws {
        let server = ModelServer { request in
            request.path == "/v1/models" ? .init(200, stubModels) : .init(404, "not found", type: "text/plain")
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address + "/", key: "")
        #expect(found.address == address + "/v1")
        #expect(found.names == ["local-model-a", "local-model-b"])
        #expect(server.requests.map(\.path) == ["/models", "/v1/models"])
    }

    @Test func successfulReplyThatIsNotAModelListAlsoTriesV1() async throws {
        let replies: [ModelServer.Response] = [
            .init(200, "<!doctype html><title>Not an API</title>", type: "text/html"),
            .init(200, #"{"status":"ready"}"#),
            .init(200, #"{"data":[{"name":"missing-id"}]}"#)
        ]
        for reply in replies {
            let server = ModelServer { request in
                request.path == "/models" ? reply : .init(200, stubModels)
            }
            let address = await server.start()
            defer { server.stop() }
            let found = try await WebBrain.models(address: address, key: "")
            #expect(found.address == address + "/v1")
            #expect(found.names == ["local-model-a", "local-model-b"])
            #expect(server.requests.map(\.path) == ["/models", "/v1/models"])
        }
    }

    @Test func aWorkingPathlessAddressIsNotChanged() async throws {
        let server = ModelServer { request in
            request.path == "/models" ? .init(200, stubModels) : .init(500, #"{"error":"unexpected"}"#)
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "")
        #expect(found.address == address)
        #expect(found.names == ["local-model-a", "local-model-b"])
        #expect(server.requests.map(\.path) == ["/models"])
    }

    @Test func anEmptyModelListIsStillAValidReply() async throws {
        let server = ModelServer { request in
            request.path == "/models" ? .init(200, #"{"object":"list","data":[]}"#) : .init(500, #"{"error":"unexpected"}"#)
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "")
        #expect(found.address == address)
        #expect(found.names.isEmpty)
        #expect(server.requests.map(\.path) == ["/models"])
    }

    @Test func validIdsInMixedRowsAreStillReturned() async throws {
        let mixed = #"{"object":"list","data":[{"id":"local-model-a"},{"name":"legacy-without-id"},{"id":"local-model-b"}]}"#
        let server = ModelServer { request in
            request.path.hasSuffix("/models") ? .init(200, mixed) : .init(500, #"{"error":"unexpected"}"#)
        }
        let address = await server.start()
        defer { server.stop() }
        for asked in [address, address + "/api"] {
            let found = try await WebBrain.models(address: asked, key: "")
            #expect(found.address == asked)
            #expect(found.names == ["local-model-a", "local-model-b"])
        }
        #expect(server.requests.map(\.path) == ["/models", "/api/models"])
    }

    @Test func fallbackKeepsTheSameLocalCredential() async throws {
        let server = ModelServer { request in
            request.path == "/v1/models" ? .init(200, stubModels) : .init(404, "not found", type: "text/plain")
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "test-token")
        #expect(found.address == address + "/v1")
        #expect(server.requests.map(\.authorization) == ["Bearer test-token", "Bearer test-token"])
        #expect(server.requests.map(\.method) == ["GET", "GET"])
    }

    @Test func aPathBearingOrAlreadyVersionedAddressIsNotChanged() async throws {
        for suffix in ["/custom", "/v1"] {
            let server = ModelServer { request in
                request.path == suffix + "/v1/models" ? .init(200, stubModels) : .init(404, #"{"error":"not found"}"#)
            }
            let base = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: base + suffix, key: "")
                Issue.record("Expected \(suffix) not to be rewritten")
            } catch let error as Down {
                #expect(error.description.contains("404"), "\(suffix)")
            } catch {
                Issue.record("Unexpected error for \(suffix): \(error)")
            }
            #expect(server.requests.map(\.path) == [suffix + "/models"], "\(suffix)")
        }
    }

    @Test func otherFailuresAreNotRetriedUnderV1() async throws {
        for status in [400, 401, 403, 500] {
            let server = ModelServer { request in
                request.path == "/models" ? .init(status, #"{"error":"stub failure"}"#) : .init(200, stubModels)
            }
            let address = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: address, key: "")
                Issue.record("Expected HTTP \(status) to fail")
            } catch let error as Down {
                if status == 401 || status == 403 {
                    #expect(error.description.contains("wants a key"), "\(status)")
                } else {
                    #expect(error.description.contains("\(status)"), "\(status)")
                }
            } catch {
                Issue.record("Unexpected error for \(status): \(error)")
            }
            #expect(server.requests.map(\.path) == ["/models"], "\(status)")
        }
    }

    @Test func fallbackFailuresAreReportedAndNotRetried() async throws {
        for status in [401, 403, 500] {
            let server = ModelServer { request in
                request.path == "/models" ? .init(404, #"{"error":"not found"}"#) : .init(status, #"{"error":"stub failure"}"#)
            }
            let address = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: address, key: "")
                Issue.record("Expected fallback HTTP \(status) to fail")
            } catch let error as Down {
                if status == 401 || status == 403 {
                    #expect(error.description.contains("wants a key"), "\(status)")
                } else {
                    #expect(error.description.contains("\(status)"), "\(status)")
                }
            } catch {
                Issue.record("Unexpected error for \(status): \(error)")
            }
            #expect(server.requests.map(\.path) == ["/models", "/v1/models"], "\(status)")
        }
    }

    @Test func redirectIsNeitherFollowedNorUsedAsFallback() async throws {
        let server = ModelServer { request in
            request.path == "/models" ? .init(302, "", type: "text/plain", location: "/v1/models") : .init(200, stubModels)
        }
        let address = await server.start()
        defer { server.stop() }
        do {
            _ = try await WebBrain.models(address: address, key: "")
            Issue.record("Expected redirect not to be followed")
        } catch let error as Down {
            #expect(error.description.contains("302"))
        }
        #expect(server.requests.map(\.path) == ["/models"])
    }

    @Test func plaintextHTTPWithKeyIsStillRefusedForOtherHosts() async {
        do {
            _ = try await WebBrain.models(address: "http://example.invalid", key: "test-token")
            Issue.record("Expected plaintext key sending to be refused")
        } catch let error as Down {
            #expect(error.description.contains("without https"))
        } catch {
            Issue.record("Unexpected error: \(error)")
        }
    }

    @Test func failedFallbackIsNotKeptAsTheWorkingAddress() async throws {
        for reply in [ModelServer.Response(404, "not found", type: "text/plain"), .init(200, "<html>still not an API</html>", type: "text/html")] {
            let server = ModelServer { _ in reply }
            let address = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: address, key: "")
                Issue.record("Expected the failed fallback not to be accepted")
            } catch let error as Down {
                #expect(error.description.contains("\(reply.status)"), "\(reply.status)")
                #expect(!error.description.contains("Does the address end in /v1?"), "\(reply.status)")
            } catch {
                Issue.record("Unexpected error: \(error)")
            }
            #expect(server.requests.map(\.path) == ["/models", "/v1/models"], "\(reply.status)")
        }
    }

    @Test func fallbackIsTriedOnlyOnce() async throws {
        let server = ModelServer { request in
            request.path == "/v1/v1/models" ? .init(200, stubModels) : .init(404, #"{"error":"not found"}"#)
        }
        let address = await server.start()
        defer { server.stop() }
        do {
            _ = try await WebBrain.models(address: address, key: "")
            Issue.record("Expected only one fallback attempt")
        } catch let error as Down {
            #expect(error.description.contains("404"))
        }
        #expect(server.requests.map(\.path) == ["/models", "/v1/models"])
    }
}
