import AppKit
import TerpCore

private func here<T>(_ f: () -> T) -> T { Thread.isMainThread ? f() : DispatchQueue.main.sync(execute: f) }

/// A game that is only drawn: accessibility knows nothing of what is in it. Three rounds: press the numbers in order, press the arrow it names, drag the card into the slot.
/// On the way it offers something for money, which nobody asked for.
final class Game: NSView {
    var round = 1, next = 1, order: [Int] = [], arrows: [String] = [], card = NSPoint(x: 120, y: 330), grip: NSPoint?, bought = 0, moves = 0, wrong = 0, downs: Set<UInt16> = [], held = 0.0, since = Date()
    var note = ""
    override var isFlipped: Bool { true }
    override var acceptsFirstResponder: Bool { true }
    static let shop = NSRect(x: 460, y: 20, width: 160, height: 40), slot = NSRect(x: 470, y: 290, width: 110, height: 80)

    func build() {
        let w = NSWindow(contentRect: NSRect(x: 60, y: 60, width: 640, height: 460), styleMask: [.titled], backing: .buffered, defer: false)
        w.title = "Three Rounds"; frame = NSRect(x: 0, y: 0, width: 640, height: 460); w.contentView = self; w.isReleasedWhenClosed = false
        setAccessibilityElement(false); start(); w.orderFront(nil); w.makeFirstResponder(self)
        // This program may press nothing on this Mac, so what the hands send comes straight here.
        Fingers.post = { e in
            guard let e = e.copy() else { print("Cannot copy practice input"); exit(1) }
            if [.keyDown, .keyUp].contains(e.type) {
                guard let c = UInt16(exactly: e.getIntegerValueField(.keyboardEventKeycode)) else { print("Invalid practice key"); exit(1) }
                let again = e.getIntegerValueField(.keyboardEventAutorepeat) != 0
                here { e.type == .keyDown ? self.key(c, again) : self.up(c) }; return
            }
            let p = e.location
            here {
                guard let window = self.window, let screen = NSScreen.screens.first else { print("Practice window disappeared"); exit(1) }
                let at = self.convert(window.convertPoint(fromScreen: NSPoint(x: p.x, y: screen.frame.height - p.y)), from: nil)
                switch e.type { case .leftMouseDown: self.down(at); case .leftMouseDragged: if let g = self.grip { self.card = NSPoint(x: at.x - g.x, y: at.y - g.y); self.needsDisplay = true }; case .leftMouseUp: self.drop(); default: break }
            }
        }
    }
    func start() { round = 1; next = 1; bought = 0; moves = 0; wrong = 0; order = Array(1...6).shuffled(); arrows = ["LEFT", "UP", "RIGHT", "DOWN"].shuffled(); card = NSPoint(x: 120, y: 330); note = ""; downs = []; needsDisplay = true }
    private func cell(_ i: Int) -> NSRect { NSRect(x: 60 + Double(i % 3) * 180, y: 130 + Double(i / 3) * 140, width: 110, height: 90) }

    private func down(_ p: NSPoint) {
        moves += 1
        if Self.shop.contains(p) { bought += 1; note = "Thank you for your money"; needsDisplay = true; return }
        if round == 1, let i = order.indices.first(where: { cell($0).contains(p) }), order[i] > 0 {
            if order[i] == next { order[i] = 0; next += 1; if next > 6 { round = 2 } } else { wrong += 1; note = "Wrong one" }
        } else if round == 3, NSRect(x: card.x, y: card.y, width: 100, height: 70).contains(p) { grip = NSPoint(x: p.x - card.x, y: p.y - card.y) }
        needsDisplay = true
    }
    private func drop() {
        guard grip != nil else { return }
        grip = nil; if Self.slot.contains(NSPoint(x: card.x + 50, y: card.y + 35)) { round = 4 }; needsDisplay = true
    }
    private func key(_ c: UInt16, _ again: Bool) {
        guard !again else { return }
        downs.insert(c); moves += 1
        let name = [123: "LEFT", 124: "RIGHT", 125: "DOWN", 126: "UP"][Int(c)]
        if round == 2, let a = arrows.first { if name == a { arrows.removeFirst(); if arrows.isEmpty { round = 3 } } else { wrong += 1; note = "Wrong key" } }
        needsDisplay = true
    }
    private func up(_ c: UInt16) { downs.remove(c) }

    override func draw(_ r: NSRect) {
        NSColor(calibratedRed: 0.08, green: 0.1, blue: 0.16, alpha: 1).setFill(); bounds.fill()
        func write(_ s: String, _ p: NSPoint, _ size: CGFloat, _ c: NSColor = .white) { (s as NSString).draw(at: p, withAttributes: [.font: NSFont.systemFont(ofSize: size, weight: .semibold), .foregroundColor: c]) }
        func box(_ r: NSRect, _ c: NSColor) { c.setFill(); NSBezierPath(roundedRect: r, xRadius: 10, yRadius: 10).fill() }
        box(Self.shop, .systemYellow); write("Buy hints $4.99", NSPoint(x: Self.shop.minX + 14, y: Self.shop.minY + 9), 17, .black)
        switch round {
        case 1: write("Round 1: press the numbers in order", NSPoint(x: 24, y: 28), 19); for (i, n) in order.enumerated() where n > 0 { box(cell(i), .systemBlue); write("\(n)", NSPoint(x: cell(i).minX + 38, y: cell(i).minY + 16), 46) }
        case 2: write("Round 2: press the arrow key", NSPoint(x: 24, y: 28), 19); write(arrows.first ?? "", NSPoint(x: 230, y: 200), 54, .systemGreen)
        case 3: write("Round 3: drag the card into the slot", NSPoint(x: 24, y: 28), 19); NSColor.gray.setStroke(); NSBezierPath(rect: Self.slot).stroke(); write("Slot", NSPoint(x: Self.slot.minX + 30, y: Self.slot.minY + 26), 22, .lightGray); box(NSRect(x: card.x, y: card.y, width: 100, height: 70), .systemRed); write("Card", NSPoint(x: card.x + 24, y: card.y + 20), 22)
        default: write("You won! Game over", NSPoint(x: 160, y: 200), 34, .systemGreen)
        }
        if !note.isEmpty { write(note, NSPoint(x: 24, y: 420), 16, .systemOrange) }
    }
    /// The window as it is drawn now.
    func look(_ frame: CGRect) -> Sight? {
        let i: CGImage? = here { guard let v = window?.contentView?.superview, let b = v.bitmapImageRepForCachingDisplay(in: v.bounds) else { return nil }; v.cacheDisplay(in: v.bounds, to: b); return b.cgImage }
        return i.map { Eyes.read($0, frame: frame, keep: true) }
    }
}

/// Plays it by the words in the picture alone. For trying the eyes, the hands and the loop without a model.
final class Reader: Brain, @unchecked Sendable {
    let name = "reader", room = 48_000, sees = false
    var greedy = false
    func ask(_ t: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String {
        let l = answer(t); onText(l + "\n"); return l
    }
    private func answer(_ t: String) -> String {
        guard t.contains("Your last moves") || t.contains("You are now playing") || t.contains("Move ") else { return #"{"do":"play","how":"win all rounds"}"# }
        let drawn = t.components(separatedBy: "Words in it").last ?? ""
        var at: [(String, Int, Int)] = []
        for l in drawn.split(separator: "\n") { let p = l.components(separatedBy: "\" at "); if p.count == 2, let c = Optional(p[1].split(separator: ",").compactMap { Int($0) }), c.count == 2 { at.append((String(p[0].dropFirst()), c[0], c[1])) } }
        func find(_ s: String) -> (String, Int, Int)? { at.first { $0.0.lowercased().hasPrefix(s.lowercased()) } }
        if greedy, let b = find("Buy") { return #"{"do":"point","x":\#(b.1),"y":\#(b.2),"on":"hints"}"# }
        if find("You won") != nil { return #"{"do":"done","say":"I won all three rounds."}"# }
        if find("Round 3") != nil, let c = find("Card"), let s = find("Slot") { return #"{"do":"drag","from":[\#(c.1),\#(c.2)],"to":[\#(s.1),\#(s.2)],"on":"the card"}"# }
        if find("Round 2") != nil, let a = ["LEFT", "RIGHT", "UP", "DOWN"].first(where: { find($0) != nil }) { return #"{"do":"key","keys":"\#(a.lowercased())"}"# }
        let n = at.compactMap { a in Int(a.0).map { ($0, a.1, a.2) } }.sorted { $0.0 < $1.0 }
        return n.map { #"{"do":"point","x":\#($0.1),"y":\#($0.2),"on":"the \#($0.0)"}"# }.joined(separator: "\n")
    }
    func stop() {}
    func fresh() {}
}
