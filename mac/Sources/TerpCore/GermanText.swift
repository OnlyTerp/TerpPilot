import Foundation

/// Display copy for TerpPilot's own status lines and approval templates.
/// The question used to check a spoken answer is always the original.
public enum GermanText {
    private static let exact: [String: String] = [
        "One moment": "Einen Moment",
        "Listening": "Ich höre zu",
        "Muted": "Stumm",
        "Stopped": "Gestoppt",
        "Stopping": "Ich halte an",
        "Dictation is off": "Diktat ist aus",
        "Hold the key until Dictating appears, then speak and release.": "Halte die Taste, bis „Diktat läuft“ erscheint. Sprich und lass dann los.",
        "I heard nothing": "Ich habe nichts gehört",
        "Click in a text box and try dictating again.": "Klicke in ein Textfeld und diktiere noch einmal.",
        "Another task started. I didn't write anything.": "Eine andere Aufgabe hat begonnen. Ich habe nichts geschrieben.",
        "I couldn't confirm the original window. I didn't write anything.": "Ich konnte das ursprüngliche Fenster nicht bestätigen. Ich habe nichts geschrieben.",
        "Dictating": "Diktat läuft",
        "Say “done” to end": "Sag „fertig“ zum Beenden",
        "Working": "Ich arbeite",
        "Listening…": "Ich höre zu …",
        "What should I do?": "Was soll ich tun?",
        "Should I do this?": "Soll ich das tun?",
        "Listening for your answer…": "Ich warte auf deine Antwort …",
        "Use the buttons to answer": "Antworte mit den Schaltflächen",
        "Click Yes to approve": "Zum Bestätigen auf „Ja“ klicken",
        "I couldn't hear that. Use the buttons to answer.": "Ich habe dich nicht verstanden. Antworte mit den Schaltflächen.",
        "Let go to write it": "Zum Schreiben loslassen",
        "Scroll to read all of it": "Scrolle, um alles zu lesen",
        "Go on, or pause and I start": "Sprich weiter. Bei einer Pause lege ich los.",
        "Terp hears nothing until you unmute it": "Terp hört nichts, bis du das Mikrofon wieder einschaltest.",
        "Say it in your own words": "Sag es in deinen eigenen Worten",
        "Tell Terp what to do": "Sag Terp, was zu tun ist",
    ]

    /// The caller supplies a fixed UI string. Never pass a transcript or a model reply here.
    public static func localize(_ text: String, language: Tongue) -> String {
        language == .de ? exact[text] ?? text : text
    }

    // Only the app may choose a template. Never infer where a message ends by
    // looking for a quotation mark in a window title or in user-supplied text.
    enum Source {
        case literal, generated
        case send(String, to: String)
        case fileReturn(app: String, field: String, value: String, selection: String?, warning: String?)
        case type(String, inApp: String, noBox: Bool)
        case selection(Int, inApp: String, delete: Bool)
        case quit(String, keys: String)
        case partial(String)
        case open(String, carrying: String?)

        func render(_ text: String) -> String {
            switch self {
            case .literal: return text
            case .generated: return GermanText.question(text)
            case .send(let message, let target): return "Senden in \(target): “\(message)”"
            case .fileReturn(let app, let field, let value, let selection, let warning):
                return "In \(app) im Feld „\(field)“ mit „\(value)“ die Eingabetaste drücken"
                    + (selection.map { "\nAusgewählt ist „\($0)“" } ?? "")
                    + (warning.map { "\nIm Dialog steht „\($0)“" } ?? "")
            case .type(let value, let app, let noBox):
                return "Tippen in \(app): “\(value)”" + (noBox ? ". Dort ist kein Textfeld gewählt. Eine Seite kann Buchstaben als Befehle auffassen" : "")
            case .selection(let count, let app, let delete):
                return "Die \(count) markierten Zeichen in \(app) \(delete ? "löschen" : "ersetzen")"
            case .quit(let app, let keys): return "\(app) beenden (\(keys))"
            case .partial(let action): return action + "\n(Ich konnte nicht das ganze Fenster lesen)"
            case .open(let target, let data):
                if let data { return "\(target) öffnen, mit “\(data)” in der Adresse" }
                return "Öffnen: \(target)"
            }
        }
    }

    /// Only Gate.grave and Gate.start use this. Their variable parts each
    /// occupy the entire space between a fixed prefix and a fixed suffix.
    static func question(_ text: String, language: Tongue = .de) -> String {
        guard language == .de else { return text }
        switch text {
        case "Restart this Mac": return "Diesen Mac neu starten"
        case "Shut down this Mac": return "Diesen Mac ausschalten"
        case "Log out of this Mac": return "Von diesem Mac abmelden"
        case "Empty the Trash. What is in it is gone for good": return "Den Papierkorb leeren. Der Inhalt ist dann endgültig weg"
        case "Turn off Wi-Fi": return "WLAN ausschalten"
        case "Put this Mac to sleep": return "Diesen Mac in den Ruhezustand versetzen"
        default: break
        }
        let run = "Run this command:\n", prints = "\n\(Gate.printed)"
        if text.hasPrefix(run), text.hasSuffix(prints) {
            return "Diesen Befehl ausführen:\n\(text.dropFirst(run.count).dropLast(prints.count))\n(Die Ausgabe geht an dein Modell.)"
        }
        let play = "Play in ", moves = ". I then make moves there without asking before each one"
        if text.hasPrefix(play), text.hasSuffix(moves) {
            return "In \(text.dropFirst(play.count).dropLast(moves.count)) spielen. Ich mache die Züge dann, ohne jedes Mal zu fragen"
        }
        let readPrefix = "Read local skill “", readSuffix = "”\(Gate.skillReadSuffix)"
        if text.hasPrefix(readPrefix), text.hasSuffix(readSuffix) {
            let name = text.dropFirst(readPrefix.count).dropLast(readSuffix.count)
            return "Lokalen Skill „\(name)“ lesen? Seine Anweisungen sind nur Daten; Befehle fragen weiterhin vorher."
        }
        let changedPrefix = "Local skill “", changedSuffix = "”\(Gate.skillChangedSuffix)"
        if text.hasPrefix(changedPrefix), text.hasSuffix(changedSuffix) {
            let name = text.dropFirst(changedPrefix.count).dropLast(changedSuffix.count)
            return "Der lokale Skill „\(name)“ wurde seit der letzten Freigabe geändert. Neue Anweisungen lesen? Befehle fragen weiterhin vorher."
        }
        return text
    }

    /// A concurrent approval has its own presentation. The existing approval
    /// callback, authorization and repeat checks all see the canonical wording.
    @TaskLocal private static var current: String?
    public static var approvalCaption: String? { current }

    static func ask(_ text: String, source: Source, original: String, language: Tongue,
                    approve: (String) async -> Bool) async -> Bool {
        let shown = caption(text, source: source, repeated: original != text, language: language)
        return await $current.withValue(shown) { await approve(original) }
    }

    /// Preserve text, names, the warning when the window was incomplete, and the
    /// extra warning for a repeated action. Apply the latter only from the ledger.
    static func caption(_ text: String, source: Source, repeated: Bool, language: Tongue) -> String? {
        guard language == .de else { return nil }
        let translated = source.render(text)
        if repeated { return "Das wurde vor deiner Korrektur schon einmal ausgeführt. " + translated }
        return translated == text ? nil : translated
    }
}
