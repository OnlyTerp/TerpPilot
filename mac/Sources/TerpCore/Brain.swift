import Foundation

/// A value that several threads look at.
@propertyWrapper public final class Locked<T>: @unchecked Sendable {
    private let lock = NSLock()
    private var value: T
    public init(wrappedValue: T) { value = wrappedValue }
    public var wrappedValue: T { get { lock.withLock { value } } set { lock.withLock { value = newValue } } }
}

/// Whoever writes the steps and does the thinking. It only returns text: it has no tools and cannot act.
public protocol Brain: AnyObject {
    var name: String { get }
    /// How many characters of window fit in one question.
    var room: Int { get }
    var sees: Bool { get }
    /// One question in this conversation. `onText` gets the answer as it is being written.
    func ask(_ text: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String
    /// Ends the answer that is being written, at once.
    func stop()
    /// Forget the conversation so far. The rules stay.
    func fresh()
    /// Get ready before the first question.
    func warm() async throws
    /// A model on the user's own machine or in their own network, which nobody else listens to.
    var near: Bool { get }
    /// Read this window already: a conversation may begin with it soon. Nothing is answered.
    func ahead(_ window: String)
    /// The window it read last in that way.
    var opening: String? { get }
    /// The conversation begins with this window, and the goal comes next. After `fresh`.
    func start(_ window: String)
    func close()
}

public extension Brain {
    func warm() async throws {}
    var near: Bool { false }
    func ahead(_ window: String) {}
    var opening: String? { nil }
    func start(_ window: String) {}
    func close() { stop() }
}

/// The model cannot be used right now, or turned the request down. The text is for the user.
public struct Down: Error, CustomStringConvertible, LocalizedError {
    public let description: String
    public init(_ why: String) { description = why }
    public var errorDescription: String? { description }

    /// A rejected model needs a settings change. Never echo the provider's account details.
    static let unavailableModel = Rule(#"\b(?:unknown|invalid|unsupported|unavailable|no such) model\b|model(?:_not_found|\b[^\n]{0,150}(?:not (?:supported|available|found|allowed)|does not exist|doesn't exist|no longer available|do not have access|may not exist))|(?:no access|don't have access|do not have access) to (?:this |the )?model"#, .caseInsensitive)
}
