#if DEBUG
import AppKit
import AVFoundation
import SwiftUI
import TerpCore

/// `TerpPilot --demo FOLDER`: films the bar and the engine at work in a practice window, for the README. Only the words are not spoken: they come where the microphone would bring them.
/// It films nothing but its own windows, and touches nothing else, so it needs no permissions.
@MainActor enum Demo {
    struct Event: Identifiable { let id = UUID(); var title: String, day: Int, from: Double, long: Double, color: Color }
    struct Talk: Identifiable { let id = UUID(); var text: String, mine = false }
    @Observable final class Week {
        var events = [Event(title: "Design review", day: 0, from: 10, long: 2, color: .blue), Event(title: "Piano", day: 0, from: 17, long: 1.5, color: .purple), Event(title: "Team lunch", day: 1, from: 12, long: 1.5, color: .orange),
                      Event(title: "Yoga", day: 1, from: 18, long: 1.5, color: .green), Event(title: "Focus time", day: 2, from: 9, long: 3, color: .indigo), Event(title: "Call with Leo", day: 2, from: 15, long: 1.5, color: .blue),
                      Event(title: "Dentist", day: 3, from: 9, long: 1.5, color: .red), Event(title: "Workshop", day: 3, from: 13, long: 3.5, color: .teal), Event(title: "Demo day", day: 4, from: 11, long: 2.5, color: .blue),
                      Event(title: "Market", day: 5, from: 10, long: 2, color: .green), Event(title: "Movie night", day: 5, from: 19, long: 2.5, color: .purple), Event(title: "Long run", day: 6, from: 9, long: 2, color: .orange)]
        var talk = [Talk(text: "Dinner this week? 🍜"), Talk(text: "The ramen place has a table on Friday at 8!")]
        var typing = false; var hint = ""
    }
    static let days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], ink = Color(red: 0.13, green: 0.12, blue: 0.20), rose = Color(red: 0.96, green: 0.33, blue: 0.42)

    /// A calendar with a talk next to it. What is pressed and filled in are real controls, laid over this.
    struct Page: View {
        let week: Week
        var body: some View {
            HStack(spacing: 0) {
                VStack(alignment: .leading, spacing: 0) {
                    HStack(alignment: .firstTextBaseline, spacing: 8) { Text("June").font(.system(size: 24, weight: .bold)); Text("8 – 14").font(.system(size: 17, weight: .medium)).foregroundStyle(ink.opacity(0.45)); Text(week.hint).font(.system(size: 13, weight: .medium)).foregroundStyle(rose) }.padding(.leading, 84).frame(height: 56)
                    HStack(spacing: 0) {
                        Color.clear.frame(width: 44)
                        ForEach(0..<7, id: \.self) { d in HStack(spacing: 4) { Text(days[d].prefix(3)).foregroundStyle(ink.opacity(0.5)); Text("\(d + 8)").fontWeight(.bold).foregroundStyle(ink) }.font(.system(size: 12.5, weight: .medium)).frame(maxWidth: .infinity) }
                    }.frame(height: 26).accessibilityHidden(true)
                    GeometryReader { g in
                        let w = (g.size.width - 44) / 7, h = g.size.height / 14
                        ForEach([9, 12, 15, 18, 21], id: \.self) { t in
                            Rectangle().fill(ink.opacity(0.07)).frame(width: g.size.width - 44, height: 1).offset(x: 44, y: CGFloat(t - 8) * h)
                            Text(t < 12 ? "\(t) AM" : t == 12 ? "Noon" : "\(t - 12) PM").font(.system(size: 10, weight: .medium)).foregroundStyle(ink.opacity(0.4)).frame(width: 38, alignment: .trailing).offset(y: CGFloat(t - 8) * h - 6)
                        }.accessibilityHidden(true)
                        Rectangle().fill(rose.opacity(0.05)).frame(width: w).offset(x: 44 + 4 * w).accessibilityHidden(true)
                        ForEach(week.events) { e in
                            HStack(spacing: 0) {
                                Rectangle().fill(e.color).frame(width: 3)
                                Text(e.title).font(.system(size: 11.5, weight: .semibold)).foregroundStyle(e.color.mix(with: .black, by: 0.35)).lineLimit(2).padding(.horizontal, 6).padding(.top, 5).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                            }
                            .background(e.color.opacity(0.17)).clipShape(.rect(cornerRadius: 6)).frame(width: w - 5, height: CGFloat(e.long) * h - 3).offset(x: 46.5 + CGFloat(e.day) * w, y: CGFloat(e.from - 8) * h + 1.5)
                            .transition(.scale(scale: 0.4).combined(with: .opacity)).accessibilityElement(children: .ignore).accessibilityLabel("\(e.title), \(days[e.day])")
                        }
                    }.clipped().padding(.trailing, 12)
                    HStack(spacing: 8) { box(210); box(112); box(92); Spacer(minLength: 0) }.padding(.leading, 20).frame(height: 66)
                }.frame(width: 620)
                VStack(alignment: .leading, spacing: 10) {
                    HStack(spacing: 10) {
                        Text("M").font(.system(size: 16, weight: .bold)).foregroundStyle(.white).frame(width: 34, height: 34).background(LinearGradient(colors: [.orange, .pink], startPoint: .top, endPoint: .bottom), in: .circle).accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 1) { Text("Maya").font(.system(size: 15, weight: .semibold)); Text("Online").font(.system(size: 11)).foregroundStyle(.green.mix(with: .black, by: 0.2)) }
                    }.padding(.bottom, 8)
                    ForEach(week.talk) { t in
                        Text(t.text).font(.system(size: 14)).foregroundStyle(t.mine ? .white : ink).padding(.horizontal, 13).padding(.vertical, 9).background(t.mine ? AnyShapeStyle(rose) : AnyShapeStyle(.white), in: .rect(cornerRadius: 17))
                            .frame(maxWidth: 228, alignment: t.mine ? .trailing : .leading).frame(maxWidth: .infinity, alignment: t.mine ? .trailing : .leading).transition(.move(edge: .bottom).combined(with: .opacity))
                    }
                    if week.typing { HStack(spacing: 4) { ForEach(0..<3, id: \.self) { _ in Circle().fill(ink.opacity(0.3)).frame(width: 7) } }.padding(.horizontal, 14).padding(.vertical, 13).background(.white, in: .capsule).transition(.opacity).accessibilityHidden(true) }
                    Spacer(minLength: 0)
                    RoundedRectangle(cornerRadius: 17).fill(.white).stroke(ink.opacity(0.12)).frame(height: 34).padding(.trailing, 44)
                }.padding(16).frame(width: 300).frame(maxHeight: .infinity).background(Color(red: 0.955, green: 0.945, blue: 0.965))
            }
            .foregroundStyle(ink).background(.white).environment(\.colorScheme, .light)
            .overlay(alignment: .topLeading) { HStack(spacing: 8) { ForEach([Color(red: 1, green: 0.37, blue: 0.34), Color(red: 1, green: 0.74, blue: 0.18), Color(red: 0.16, green: 0.79, blue: 0.26)], id: \.self) { Circle().fill($0).frame(width: 12) } }.padding(20).accessibilityHidden(true) }
            .ignoresSafeArea()
        }
        func box(_ w: CGFloat) -> some View { RoundedRectangle(cornerRadius: 8).fill(ink.opacity(0.045)).stroke(ink.opacity(0.12)).frame(width: w, height: 34) }
    }

    /// Hills at dusk.
    struct Dusk: View {
        var body: some View {
            Canvas { c, s in
                func rgb(_ r: Double, _ g: Double, _ b: Double) -> Color { Color(red: r / 255, green: g / 255, blue: b / 255) }
                c.fill(Path(CGRect(origin: .zero, size: s)), with: .linearGradient(Gradient(colors: [rgb(46, 31, 104), rgb(132, 62, 150), rgb(238, 105, 122), rgb(255, 176, 110)]), startPoint: .zero, endPoint: CGPoint(x: s.width * 0.25, y: s.height * 0.86)))
                let sun = CGPoint(x: s.width * 0.80, y: s.height * 0.60)
                c.fill(Path(CGRect(origin: .zero, size: s)), with: .radialGradient(Gradient(colors: [rgb(255, 226, 160).opacity(0.9), rgb(255, 170, 120).opacity(0.35), .clear]), center: sun, startRadius: 0, endRadius: s.width * 0.5))
                let hills: [(Double, Double, Double, Color, Color)] = [(0.66, 0.050, 0.4, rgb(226, 98, 128), rgb(170, 62, 130)), (0.74, 0.060, 2.3, rgb(172, 62, 134), rgb(112, 42, 122)), (0.82, 0.050, 4.4, rgb(112, 44, 126), rgb(66, 30, 100)), (0.91, 0.045, 0.9, rgb(66, 32, 104), rgb(30, 18, 62))]
                for (y, a, p, top, low) in hills {
                    var h = Path(); h.move(to: CGPoint(x: 0, y: s.height))
                    for x in stride(from: 0, through: s.width, by: 4) { let u = x / s.width; h.addLine(to: CGPoint(x: x, y: s.height * (y + a * sin(u * 5.2 + p) + a * 0.45 * sin(u * 11 + p * 2)))) }
                    h.addLine(to: CGPoint(x: s.width, y: s.height)); h.closeSubpath()
                    c.fill(h, with: .linearGradient(Gradient(colors: [top, low]), startPoint: CGPoint(x: 0, y: s.height * (y - a)), endPoint: CGPoint(x: 0, y: s.height * (y + 0.22))))
                }
            }
        }
    }
    final class Upside: NSView { override var isFlipped: Bool { true } }

    final class Plans: NSObject {
        let week = Week(); var sent: [String] = []
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 920, height: 500), styleMask: [.titled, .fullSizeContentView], backing: .buffered, defer: false)
        let name = NSTextField(), day = NSPopUpButton(), time = NSTextField(), message = NSTextField()
        func build(at p: CGPoint) {
            window.title = "Plans"; window.titleVisibility = .hidden; window.titlebarAppearsTransparent = true; window.isReleasedWhenClosed = false; window.appearance = NSAppearance(named: .aqua)
            let v = Upside(frame: NSRect(x: 0, y: 0, width: 920, height: 500)), page = NSHostingView(rootView: Page(week: week)); page.sizingOptions = []; page.frame = v.bounds; v.addSubview(page); window.contentView = v; window.setFrameOrigin(p)
            func field(_ f: NSTextField, _ label: String, _ hint: String, _ r: NSRect) {
                f.isBordered = false; f.drawsBackground = false; f.focusRingType = .none; f.font = .systemFont(ofSize: 14); f.textColor = NSColor(ink); f.placeholderString = hint; f.setAccessibilityLabel(label); f.frame = r; f.cell?.usesSingleLineMode = true; v.addSubview(f)
            }
            func button(_ s: String, _ r: NSRect, _ round: CGFloat, _ a: Selector) -> NSButton {
                let b = NSButton(title: s, target: self, action: a); b.isBordered = false; b.wantsLayer = true; b.layer?.backgroundColor = NSColor(rose).cgColor; b.layer?.cornerRadius = round; b.contentTintColor = .white
                b.attributedTitle = NSAttributedString(string: s, attributes: [.foregroundColor: NSColor.white, .font: NSFont.systemFont(ofSize: 13, weight: .semibold)]); b.frame = r; v.addSubview(b); return b
            }
            field(name, "Event name", "New event", NSRect(x: 30, y: 458, width: 190, height: 20)); field(time, "Start time", "9:00 AM", NSRect(x: 366, y: 458, width: 78, height: 20)); field(message, "Message to Maya", "Message", NSRect(x: 650, y: 458, width: 200, height: 20))
            day.isBordered = false; day.addItems(withTitles: days); day.font = .systemFont(ofSize: 14); day.setAccessibilityLabel("Day"); day.frame = NSRect(x: 244, y: 454, width: 100, height: 26); v.addSubview(day)
            _ = button("Add event", NSRect(x: 458, y: 450, width: 96, height: 34), 8, #selector(add))
            let b = button("Send", NSRect(x: 870, y: 450, width: 34, height: 34), 17, #selector(send)); b.image = NSImage(systemSymbolName: "arrow.up", accessibilityDescription: "Send")?.withSymbolConfiguration(.init(pointSize: 15, weight: .bold)); b.imagePosition = .imageOnly; b.setAccessibilityLabel("Send")
        }
        /// "8 pm", "8:30 PM" and "20:00" as hours.
        static func hour(_ s: String) -> Double? {
            let t = s.lowercased(), n = t.split { !$0.isNumber }.compactMap { Double($0) }; guard let h = n.first, h < 24 else { return nil }
            return (t.contains("p") && h < 12 ? h + 12 : h) + (n.count > 1 ? n[1] / 60 : 0)
        }
        @objc func add() {
            guard !name.stringValue.isEmpty, let h = Self.hour(time.stringValue) else { week.hint = name.stringValue.isEmpty ? "Name the event" : "Start time is missing"; return }; week.hint = ""
            withAnimation(.spring(duration: 0.55, bounce: 0.4)) { week.events.append(Event(title: name.stringValue, day: day.indexOfSelectedItem, from: h, long: 2, color: rose)) }
            name.stringValue = ""; time.stringValue = ""; day.selectItem(at: 0)
        }
        @objc func send() {
            guard !message.stringValue.isEmpty else { return }
            sent.append(message.stringValue); withAnimation(.spring(duration: 0.4)) { week.talk.append(Talk(text: message.stringValue, mine: true)) }; message.stringValue = ""
        }
        func answer(_ s: String) async {
            withAnimation { week.typing = true }; try? await Task.sleep(for: .seconds(1.1)); withAnimation(.spring(duration: 0.4)) { week.typing = false; week.talk.append(Talk(text: s)) }
        }
    }

    private typealias Many = @convention(c) (CGRect, CFArray, UInt32) -> Unmanaged<CGImage>?
    nonisolated(unsafe) private static let many: Many? = dlsym(UnsafeMutableRawPointer(bitPattern: -2), "CGWindowListCreateImageFromArray").map { unsafeBitCast($0, to: Many.self) }

    /// Films these windows, and only these, at their real speed.
    final class Film: @unchecked Sendable {
        private let writer: AVAssetWriter, input: AVAssetWriterInput, pool: AVAssetWriterInputPixelBufferAdaptor, from = Date(), w: Int, h: Int, q = DispatchQueue(label: "film")
        private var timer: DispatchSourceTimer?; private(set) var frames = 0
        init(_ file: URL, _ r: CGRect, _ numbers: @escaping @Sendable () -> [Int]) throws {
            w = Int(r.width) * 2; h = Int(r.height) * 2; try? FileManager.default.removeItem(at: file); writer = try AVAssetWriter(outputURL: file, fileType: .mp4)
            input = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h, AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 14_000_000]])
            input.expectsMediaDataInRealTime = true; pool = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA, kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h])
            writer.add(input); writer.startWriting(); writer.startSession(atSourceTime: .zero)
            let t = DispatchSource.makeTimerSource(queue: q); t.schedule(deadline: .now(), repeating: 1.0 / 30)
            t.setEventHandler { [weak self] in
                guard let self, input.isReadyForMoreMediaData else { return }
                let at = Date().timeIntervalSince(from), ids = numbers().map { UnsafeRawPointer(bitPattern: $0) }
                let list = ids.withUnsafeBufferPointer { b in b.baseAddress!.withMemoryRebound(to: UnsafeRawPointer?.self, capacity: b.count) { p in CFArrayCreate(nil, UnsafeMutablePointer(mutating: p), b.count, nil) } }
                guard let list, let i = Demo.many?(r, list, 0)?.takeRetainedValue(), let store = pool.pixelBufferPool else { return }
                var b: CVPixelBuffer?; CVPixelBufferPoolCreatePixelBuffer(nil, store, &b); guard let b else { return }
                CVPixelBufferLockBaseAddress(b, [])
                if let c = CGContext(data: CVPixelBufferGetBaseAddress(b), width: w, height: h, bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(b), space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue) {
                    c.interpolationQuality = .high; c.draw(i, in: CGRect(x: 0, y: 0, width: w, height: h))
                }
                CVPixelBufferUnlockBaseAddress(b, [])
                pool.append(b, withPresentationTime: CMTime(seconds: at, preferredTimescale: 600)); frames += 1
            }
            timer = t; t.resume()
        }
        func end() async { timer?.cancel(); q.sync {}; input.markAsFinished(); await writer.finishWriting() }
    }

    static func run(to folder: String) {
        let dir = URL(fileURLWithPath: folder); try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true); setvbuf(stdout, nil, _IOLBF, 0)
        AX.home = { f in                                    // its own windows are asked on the main thread
            let done = DispatchSemaphore(value: 0)
            CFRunLoopPerformBlock(CFRunLoopGetMain(), CFRunLoopMode.commonModes.rawValue) { f(); done.signal() }
            CFRunLoopWakeUp(CFRunLoopGetMain()); done.wait()
        }
        guard let s = NSScreen.main else { exit(1) }
        let size = CGSize(width: 1040, height: 720), o = CGPoint(x: (s.frame.midX - size.width / 2).rounded(), y: (s.frame.midY - size.height / 2).rounded())
        let back = NSPanel(contentRect: CGRect(origin: o, size: size), styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        back.isReleasedWhenClosed = false; back.hasShadow = false; back.setAccessibilityElement(false)
        back.contentView = NSHostingView(rootView: Dusk())
        let shop = Plans(); shop.build(at: CGPoint(x: o.x + 60, y: o.y + 184))
        back.orderFrontRegardless(); shop.window.orderFrontRegardless()
        let t = Assistant(store: Store(folder: FileManager.default.temporaryDirectory.appendingPathComponent("terp-demo-\(UUID().uuidString)")), only: getpid())
        t.prefs.bar = true; t.prefs.brain = .apple
        let bar = CapsulePanel(t); bar.mouse = { .zero }
        DispatchQueue.main.asyncAfter(deadline: .now() + 55) { print("BAD  too slow: “\(t.line)” “\(t.question)”"); exit(3) }
        func wait(_ s: Double, _ until: () -> Bool = { false }) async { let end = Date() + s; while Date() < end && !until() { try? await Task.sleep(for: .milliseconds(20)) } }
        /// As fast as people speak.
        func say(_ words: String) async { var h = ""; for w in words.split(separator: " ") { h += (h.isEmpty ? "" : " ") + w; t.demoHear(h); await wait(0.13 + Double(w.count) * 0.022) } }
        Task { @MainActor in
            await wait(0.8); t.demo(); await wait(0.6)
            bar.setFrameOrigin(CGPoint(x: o.x + size.width / 2 - bar.frame.width / 2, y: o.y + 18 - (bar.bar.minY - bar.frame.minY)))
            guard let top = NSScreen.screens.first?.frame.height else { print("BAD  no screen"); exit(1) }
            let area = CGRect(x: o.x, y: top - o.y - size.height, width: size.width, height: size.height)
            let numbers: @Sendable () -> [Int] = { DispatchQueue.main.sync { MainActor.assumeIsolated { ([bar] + NSApp.windows.filter { $0 is NSPanel && $0 !== bar && $0 !== back && $0.isVisible } + [shop.window, back]).map(\.windowNumber) } } }
            guard let film = try? Film(dir.appendingPathComponent("demo.mp4"), area, numbers) else { print("BAD  no film"); exit(1) }
            await wait(1)
            await say("Add dinner with Maya on Friday at 8 pm"); await wait(14) { shop.week.events.count == 13 && !t.busy && t.phase == .listening && !t.yours }
            let e = shop.week.events.last!, right = shop.week.events.count == 13 && e.day == 4 && e.from == 20 && e.title.lowercased().contains("dinner with maya"); print(right ? "ok   " : "BAD  ", e.title, days[e.day], e.from, "|", t.line)
            await wait(2)
            await say("Tell Maya I'm in, see you on Friday"); await wait(14) { t.phase == .holding }; print(t.phase == .holding ? "ok   " : "BAD  ", t.question)
            await wait(2.4); await say("Yes, send it"); await wait(8) { !shop.sent.isEmpty && !t.busy }; print(shop.sent.count == 1 ? "ok   " : "BAD  ", shop.sent, t.line)
            await wait(0.5); await shop.answer("Yay! See you there 🎉")
            await wait(2.4); await film.end(); print("\(film.frames) frames"); exit(right && shop.sent.count == 1 ? 0 : 1)
        }
    }
}
#endif
