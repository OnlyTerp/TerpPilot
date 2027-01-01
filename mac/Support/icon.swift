// Draws the app icon: swift icon.swift OUT.iconset
import AppKit
guard CommandLine.arguments.count == 2 else { print("icon.swift OUTPUT_DIRECTORY"); exit(2) }
let out = URL(fileURLWithPath: CommandLine.arguments[1])
let lime = NSColor(srgbRed: 0.714, green: 1, blue: 0.231, alpha: 1)
func draw(_ px: Int) -> Data {
    let r = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: px, pixelsHigh: px, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: r)
    let c = NSGraphicsContext.current!.cgContext; c.scaleBy(x: CGFloat(px) / 1024, y: CGFloat(px) / 1024)
    let tile = NSBezierPath(roundedRect: NSRect(x: 100, y: 100, width: 824, height: 824), xRadius: 186, yRadius: 186)
    c.saveGState(); c.setShadow(offset: CGSize(width: 0, height: -10 * CGFloat(px) / 1024), blur: 22 * CGFloat(px) / 1024, color: NSColor.black.withAlphaComponent(0.38).cgColor); NSColor.black.setFill(); tile.fill(); c.restoreGState()
    c.saveGState(); tile.addClip()
    NSGradient(starting: NSColor(srgbRed: 0.135, green: 0.155, blue: 0.105, alpha: 1), ending: NSColor(srgbRed: 0.03, green: 0.036, blue: 0.022, alpha: 1))!.draw(in: tile, angle: -90)
    NSGradient(colors: [lime.withAlphaComponent(0.30), lime.withAlphaComponent(0)])!.draw(fromCenter: NSPoint(x: 512, y: 500), radius: 0, toCenter: NSPoint(x: 512, y: 500), radius: 400, options: [])
    for (i, h) in [120.0, 270, 470, 270, 120].enumerated() {
        let bar = NSBezierPath(roundedRect: NSRect(x: 512 - 29 + (Double(i) - 2) * 112, y: 512 - h / 2, width: 58, height: h), xRadius: 29, yRadius: 29)
        c.saveGState(); c.setShadow(offset: .zero, blur: 46 * CGFloat(px) / 1024, color: lime.withAlphaComponent(0.6).cgColor); lime.setFill(); bar.fill(); c.restoreGState()
        NSGradient(starting: NSColor(srgbRed: 0.86, green: 1, blue: 0.58, alpha: 1), ending: NSColor(srgbRed: 0.62, green: 0.94, blue: 0.13, alpha: 1))!.draw(in: bar, angle: -90)
    }
    c.restoreGState()
    let rim = NSBezierPath(roundedRect: NSRect(x: 102, y: 102, width: 820, height: 820), xRadius: 184, yRadius: 184); rim.lineWidth = 4; NSColor.white.withAlphaComponent(0.13).setStroke(); rim.stroke()
    return r.representation(using: .png, properties: [:])!
}
do {
    try FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
    for s in [16, 32, 128, 256, 512] { for k in [1, 2] { try draw(s * k).write(to: out.appendingPathComponent("icon_\(s)x\(s)\(k == 2 ? "@2x" : "").png")) } }
} catch { print(error); exit(1) }
