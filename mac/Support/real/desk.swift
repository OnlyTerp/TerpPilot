// The hands of the person in front of the Mac, for real_test.py: types, clicks and reads windows. Never part of the app.
import AppKit
import ApplicationServices

let args = Array(CommandLine.arguments.dropFirst())
func out(_ v: Any) { print(String(data: try! JSONSerialization.data(withJSONObject: v, options: [.sortedKeys, .fragmentsAllowed]), encoding: .utf8)!) }
func get(_ e: AXUIElement, _ k: String) -> CFTypeRef? { var v: CFTypeRef?; return AXUIElementCopyAttributeValue(e, k as CFString, &v) == .success ? v : nil }
func text(_ e: AXUIElement, _ k: String) -> String { (get(e, k) as? String) ?? (get(e, k) as? NSNumber)?.stringValue ?? "" }
func frame(_ e: AXUIElement) -> CGRect {
    var p = CGPoint.zero, s = CGSize.zero
    if let v = get(e, kAXPositionAttribute) { AXValueGetValue(v as! AXValue, .cgPoint, &p) }
    if let v = get(e, kAXSizeAttribute) { AXValueGetValue(v as! AXValue, .cgSize, &s) }
    return CGRect(origin: p, size: s)
}
func walk(_ e: AXUIElement, _ depth: Int, _ most: inout Int, _ see: (AXUIElement, Int) -> Bool) {
    guard most > 0, depth < 40 else { return }
    most -= 1
    guard see(e, depth) else { return }
    for c in (get(e, kAXChildrenAttribute) as? [AXUIElement]) ?? [] { walk(c, depth + 1, &most, see) }
}
func roots(_ pid: pid_t) -> [AXUIElement] {
    let app = AXUIElementCreateApplication(pid)
    AXUIElementSetMessagingTimeout(app, 3)
    let w = (get(app, kAXWindowsAttribute) as? [AXUIElement]) ?? []
    return w.isEmpty ? (get(app, kAXChildrenAttribute) as? [AXUIElement]) ?? [] : w
}
func rows(_ pid: pid_t) -> [[String: Any]] {
    var all: [[String: Any]] = [], most = 3000
    for r in roots(pid) {
        walk(r, 0, &most) { e, d in
            let f = frame(e)
            all.append(["depth": d, "role": text(e, kAXRoleAttribute), "title": text(e, kAXTitleAttribute), "value": String(text(e, kAXValueAttribute).prefix(4000)),
                        "about": text(e, kAXDescriptionAttribute), "at": [f.minX, f.minY, f.width, f.height].map(Double.init)])
            return true
        }
    }
    return all
}
func post(_ e: CGEvent?) { e?.post(tap: .cghidEventTap); usleep(9000) }
let keys: [String: CGKeyCode] = ["return": 36, "escape": 53, "tab": 48, "space": 49, "a": 0, "s": 1, "z": 6, "n": 45, "w": 13, "q": 12, "d": 2, "down": 125, "up": 126, "right": 124]

switch args.first ?? "" {
case "rights":
    out(["accessibility": AXIsProcessTrusted(), "screen": CGPreflightScreenCaptureAccess(), "post": CGPreflightPostEventAccess(), "listen": CGPreflightListenEventAccess()])
case "front":
    let a = NSWorkspace.shared.frontmostApplication
    out(["name": a?.localizedName ?? "", "pid": Int(a?.processIdentifier ?? 0), "bundle": a?.bundleIdentifier ?? ""])
case "apps":
    out(NSWorkspace.shared.runningApplications.filter { $0.activationPolicy == .regular }.map { ["name": $0.localizedName ?? "", "pid": Int($0.processIdentifier), "bundle": $0.bundleIdentifier ?? ""] })
case "tree":
    out(rows(pid_t(args[1])!))
case "type":
    for c in args[1] {
        let u = Array(String(c).utf16)
        for down in [true, false] {
            let e = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: down)
            e?.flags = []; e?.keyboardSetUnicodeString(stringLength: u.count, unicodeString: u); post(e)
        }
    }
case "key":
    var flags: CGEventFlags = []
    for m in args.dropFirst(2) { flags.insert(m == "command" ? .maskCommand : m == "shift" ? .maskShift : m == "option" ? .maskAlternate : .maskControl) }
    for down in [true, false] { let e = CGEvent(keyboardEventSource: nil, virtualKey: keys[args[1]]!, keyDown: down); e?.flags = flags; post(e) }
case "click":
    let p = CGPoint(x: Double(args[1])!, y: Double(args[2])!)
    post(CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: CGPoint(x: p.x - 2, y: p.y), mouseButton: .left)); usleep(150_000)
    for k in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] { post(CGEvent(mouseEventSource: nil, mouseType: k, mouseCursorPosition: p, mouseButton: .left)); usleep(60_000) }
case "activate":
    let a = NSRunningApplication.runningApplications(withBundleIdentifier: args[1]).first
    if let a { a.activate(); AXUIElementSetAttributeValue(AXUIElementCreateApplication(a.processIdentifier), kAXFrontmostAttribute as CFString, kCFBooleanTrue) }
    out(a != nil)
case "menus":
    let bar = get(AXUIElementCreateApplication(pid_t(args[1])!), kAXMenuBarAttribute) as! AXUIElement
    var found: [String] = []
    func go(_ e: AXUIElement, _ path: [String]) {
        for c in (get(e, kAXChildrenAttribute) as? [AXUIElement]) ?? [] {
            let t = text(c, kAXTitleAttribute), key = text(c, "AXMenuItemCmdChar"), mods = text(c, "AXMenuItemCmdModifiers"), here = t.isEmpty ? path : path + [t]
            let below = (get(c, kAXChildrenAttribute) as? [AXUIElement]) ?? []
            if below.isEmpty { if !t.isEmpty { found.append(here.joined(separator: " > ") + (key.isEmpty ? "" : "  [\(key) \(mods)]")) } } else { go(c, here) }
        }
    }
    go(bar, []); out(found)
case "windows":
    out((CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []).map { w -> [String: Any] in
        let b = CGRect(dictionaryRepresentation: w[kCGWindowBounds as String] as! NSDictionary) ?? .zero
        return ["owner": w[kCGWindowOwnerName as String] as? String ?? "", "pid": w[kCGWindowOwnerPID as String] as? Int ?? 0, "layer": w[kCGWindowLayer as String] as? Int ?? 0,
                "number": w[kCGWindowNumber as String] as? Int ?? 0, "title": w[kCGWindowName as String] as? String ?? "", "at": [b.minX, b.minY, b.width, b.height].map(Double.init)]
    })
default: print("unknown"); exit(2)
}
