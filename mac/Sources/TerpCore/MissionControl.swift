import AppKit
import ApplicationServices

extension MacDesktop: SpaceSwitching {}

enum MissionControl {
    struct Window {
        let name: String
        let frame: CGRect
    }

    // Use only app names and visible frames. Never equate foreground Brave with
    // standalone Brave: in Split View it may be the foreground app too.
    static func layout(_ windows: [Window], on display: CGRect) -> String? {
        let tall = windows.filter {
            display.contains(CGPoint(x: $0.frame.midX, y: $0.frame.midY))
                && $0.frame.intersection(display).height >= 0.9 * display.height
        }.sorted { $0.frame.minX < $1.frame.minX }
        guard let left = tall.first, let right = tall.last, tall.count <= 2,
              abs(left.frame.minX - display.minX) < 20, abs(right.frame.maxX - display.maxX) < 20,
              tall.count == 1 || abs(left.frame.maxX - right.frame.minX) < 32 else { return nil }
        return NamedSpace.normalized(tall.map(\.name).joined(separator: " & "))
    }

    private static func visibleLayout() -> String? {
        guard let front = NSWorkspace.shared.frontmostApplication else { return nil }
        let windows = Front.list().filter { $0.layer == 0 }
        guard let frame = windows.first(where: { $0.pid == front.processIdentifier })?.at else { return nil }
        var display: CGDirectDisplayID = 0, count: UInt32 = 0
        guard CGGetDisplaysWithPoint(CGPoint(x: frame.midX, y: frame.midY), 1, &display, &count) == .success,
              count == 1 else { return nil }
        let shown = windows.compactMap { w -> Window? in
            guard let app = NSRunningApplication(processIdentifier: w.pid), app.activationPolicy == .regular,
                  let name = app.localizedName else { return nil }
            return Window(name: app.bundleIdentifier == "com.brave.Browser" ? "Brave Browser" : name, frame: w.at)
        }
        return layout(shown, on: CGDisplayBounds(display))
    }

    private static func children(_ node: AXUIElement, _ id: String) -> [AXUIElement] {
        AX.elements(node, kAXChildrenAttribute).filter { AX.string($0, kAXIdentifierAttribute) == id }
    }

    // Older systems expose mc.display under Dock/mc; newer ones under WindowManager.
    // Never search window thumbnails, which may have the same title as a Space.
    private static func tiles() -> [AXUIElement] {
        for bundle in ["com.apple.WindowManager", "com.apple.dock"] {
            guard let app = NSRunningApplication.runningApplications(withBundleIdentifier: bundle).first,
                  app.bundleURL?.path.hasPrefix("/System/") == true else { continue }
            let root = AXUIElementCreateApplication(app.processIdentifier)
            AXUIElementSetMessagingTimeout(root, 0.25)
            let displays = ([root] + children(root, "mc")).flatMap { children($0, "mc.display") }
            let lists = displays.flatMap { children($0, "mc.spaces") }.flatMap { children($0, "mc.spaces.list") }
            let buttons = lists.flatMap { AX.elements($0, kAXChildrenAttribute) }
                .filter { AX.string($0, kAXRoleAttribute) == kAXButtonRole }
            if !buttons.isEmpty { return buttons }
        }
        return []
    }

    static func label(title: String?, description: String?) -> String {
        if let title, !title.flat.isEmpty { return title.flat }
        let text = description?.flat ?? ""
        for prefix in ["exit to full screen ", "exit to "] where text.lowercased().hasPrefix(prefix) {
            return String(text.dropFirst(prefix.count))
        }
        return text
    }

    private static func name(_ tile: AXUIElement) -> String {
        label(title: AX.string(tile, kAXTitleAttribute), description: AX.string(tile, kAXDescriptionAttribute))
    }

    static func select(_ request: NamedSpace, permitted: Bool, check: () throws -> Void) throws {
        guard permitted else { throw Trouble("Switching Spaces needs Accessibility access.") }
        try check()
        let before = request.other ? visibleLayout() : nil
        if tiles().isEmpty {
            let open = Process()
            open.executableURL = URL(fileURLWithPath: "/usr/bin/open")
            open.arguments = ["/System/Applications/Mission Control.app"]
            try check()
            try open.run()
        }
        let deadline = Date().addingTimeInterval(2)
        var prior: [String] = []
        while Date() < deadline {
            try check()
            let buttons = tiles(), names = buttons.map(name)
            if !names.isEmpty, names == prior, !names.contains("") {
                let selected = buttons.indices.filter { AX.get(buttons[$0], kAXSelectedAttribute) as? Bool == true }
                let visible = names.indices.filter { NamedSpace.normalized(names[$0]) == before }
                let current = selected.isEmpty ? visible : selected
                guard let i = request.index(in: names, current: current.count == 1 ? current.first : nil) else {
                    throw Trouble("I couldn't identify one matching Space. Please choose the tile in Mission Control.")
                }
                let target = NamedSpace.normalized(names[i])
                try check()
                guard name(buttons[i]) == names[i], AX.perform(buttons[i], kAXPressAction) == .success else {
                    throw Trouble("I couldn't select that Space.")
                }
                for _ in 0..<20 {
                    try check()
                    Thread.sleep(forTimeInterval: 0.08)
                    if tiles().isEmpty, visibleLayout() == target { return }
                }
                throw Unsure("I selected the tile but couldn't confirm the new layout.")
            }
            prior = names
            Thread.sleep(forTimeInterval: 0.1)
        }
        throw Trouble("I couldn't read the Space labels in Mission Control.")
    }
}
