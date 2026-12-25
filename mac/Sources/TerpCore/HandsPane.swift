import Foundation

/// Where in System Settings an app is allowed to press buttons in other apps. macOS has renamed that page twice.
public enum HandsPane {
    static let old = "Accessibility", device = "Device Control and Data Access", split = "System & App Protection Override"
    /// macOS 27.0 gave the page a new name. 27.3 split it: "Accessibility" is for assistive programs only since then, and Terp belongs on the other one.
    static func name(_ major: Int, _ minor: Int) -> String { major < 27 ? old : major == 27 && minor < 3 ? device : split }
    public static let name: String = { let v = ProcessInfo.processInfo.operatingSystemVersion; return name(v.majorVersion, v.minorVersion) }()
    /// For the window.
    public static func path(_ pane: String = name) -> String { "System Settings › Privacy & Security › \(pane)" }
    /// For what is said.
    public static func place(_ pane: String = name) -> String { "System Settings, Privacy & Security, \(pane)" }

    public static func help(_ app: String, bundled: Bool, _ reach: Trust.Reach, _ pane: String = name) -> String {
        let what = "To read the buttons and text of the window in front, and press them."
        switch reach {
        case .all: return what
        case .some: return "macOS lets \(app) work in some apps only. To change that, choose more apps or “Override System Protections” for it in \(path(pane))."
        case .none: return "\(what) \(turnOn(app, bundled: bundled, pane))"
        }
    }
    /// Since 27.3 macOS does not ask any more, and puts no app into the list by itself.
    public static func turnOn(_ app: String, bundled: Bool, _ pane: String = name) -> String {
        guard bundled else { return "This is not TerpPilot.app, so macOS asks for the terminal it was started from: turn that on in \(path(pane)), or build the app with ./build.sh." }
        return pane == split ? "Add \(app) with + in \(path(pane))." : "Turn on \(app) in \(path(pane))."
    }
    /// macOS does not always put the app in the list, and an entry of an older build is on and does nothing.
    public static func hint(_ app: String, _ pane: String = name) -> String {
        pane == split ? "Press +, pick \(app), then “Override System Protections” for every app, or “Choose Apps” for the ones you pick. If it is there from an earlier build, remove it first (−)."
            : "If \(app) is not in the list, add it with +. If it is there from an earlier build, remove it first (−), then add it again."
    }
}
