import Foundation

/// Where in System Settings an app is allowed to press buttons in other apps. macOS 27.3 split that page: "Accessibility" is for assistive programs now, and Terp belongs on the other one.
public enum HandsPane {
    public static func name(split: Bool) -> String { split ? "System & App Protection Override" : "Accessibility" }
    public static var name: String {
        #if os(macOS)
        if #available(macOS 27.3, *) { return name(split: true) }
        #endif
        return name(split: false)
    }
    /// For the window.
    public static func path(_ pane: String = name) -> String { "System Settings › Privacy & Security › \(pane)" }
    /// For what is said.
    public static func place(_ pane: String = name) -> String { "System Settings, Privacy & Security, \(pane)" }

    public static func help(_ app: String, bundled: Bool, on: Bool, _ pane: String = name) -> String {
        let what = "To read the buttons and text of the window in front, and press them."
        if on { return what }
        return bundled ? "\(what) Turn on \(app) in \(path(pane))." : "\(what) \(turnOn(app, bundled: false, pane))"
    }
    public static func turnOn(_ app: String, bundled: Bool, _ pane: String = name) -> String {
        bundled ? "Turn on \(app) in \(path(pane))." : "This is not TerpPilot.app, so macOS asks for the terminal it was started from: turn that on in \(path(pane)), or build the app with ./build.sh."
    }
    /// macOS does not always put the app in the list, and an entry of an older build is on and does nothing.
    public static func hint(_ app: String) -> String { "If \(app) is not in the list, add it with +. If it is there from an earlier build, remove it first (−), then add it again." }
}
