import Foundation

/// Requests for Windows services that a Mac planner cannot see. Match the
/// user's command, never the contents of a window or a planner's reply.
enum WindowsOnly {
    private static let agent = #"(?:claude(?: code)?|codex|chat ?gpt|gemini|antigravity|hermes|omp|o m p|t3(?: code)?|t 3(?: code)?|tern)"#
    private static let groups: [(Rule, String)] = [
        (Rule(#"(?:watch|monitor|manage|handle|track|supervise|follow|babysit|keep (?:an eye|watch|tabs) on|look after|check on) (?:[\w']+ ){0,7}(?:sessions?|threads?|agent chats?)(?: .*)?|(?:watch|monitor|manage|handle) (?:my )?\#(agent) (?:until|while|for project) .+"#),
         "Watching existing coding sessions is Windows only. I can watch for text in a visible window instead."),
        (Rule(#"(?:(?:tell|ask|message|give|write|prompt|use|send (?:this|that|it|a message) to) (?:my )?|(?:hey )?)\#(agent) (?!and \#(agent)\b)(?!as (?:a |my )?(?:research |background )?helper\b).+|(?:catch me up on|what did you (?:tell|send to)|what is|what's|whats|what did|how is) (?:my )?\#(agent)(?: .*)?|(?:go|switch|take me|jump) to (?:the )?.+ (?:in (?:tern|t3(?: code)?)|thread)|(?:open|go to|switch to) the thread .+|(?:read|summari[sz]e) .+ agents'? chats?.*|who is waiting for me|what did the agents do .+"#),
         "Connecting to existing agent chats and panes is Windows only. For a new, text-only answer, say ‘Ask Claude as a helper to explain recursion’."),
        (Rule(#"(?:send|forward|share|pass|push|text) .+ (?:to|with|on) (?:my|the) (?:phone|iphone|android)(?: .+)?|(?:text myself|tell my phone|send (?:my|the) phone) .+"#),
         "The phone bridge is Windows only. I didn't send anything."),
        (Rule(#"watch me (?:do|perform|teach) .+|(?:make|create|save|build|learn|record) (?:me )?(?:an? |this |that )?(?:lesson|skill|demonstration)(?: .+)?|(?:i'll|i will) do the first (?:one|row) .+|(?:let me |start )?count into .+|what have you noticed(?: .+)?|show me before and after"#),
         "Learning from demonstrations, activity and repeated examples is Windows only. On Mac you can save a spoken routine."),
        (Rule(#"(?:cut|trim|edit|split|subtitle|crop|transcribe) .*(?:recording|clip|video).*|(?:make|create|find|export|pick) .*(?:clips|highlights).*|(?:follow|step through|walk me through) (?:this|the) (?:video|tutorial) with me"#),
         "The clip editor and guided video walkthroughs are Windows only. I haven't changed the recording."),
        (Rule(#"(?:switch|change|go) to (?:the )?.+ scene(?: in obs)?|(?:obs |in obs ).+|(?:mute|unmute|start|stop|switch|record|save) .+ (?:in|with|on) obs|(?:am i live|are we live|are we recording|am i recording)(?: in obs)?|clip that|mark that .+"#),
         "The OBS connection is Windows only. I can't verify or change your stream through it."),
        (Rule(#"(?:tell me|let me know|alert me|notify me) when .*(?:say|says|mention|mentions) .+|(?:take|make|keep) notes (?:on|for|during|of) .+|what did (?:we|they) (?:just say|decide|agree on)(?: .+)?|who promised what|(?:recap|transcribe|summari[sz]e) (?:the|this|my) (?:meeting|call)|(?:add|show|put|start|turn on|enable|make) .*(?:captions|subtitles).*|translate .*(?:stream|call|video|meeting).*|(?:share (?:this|my|the) (?:window|screen)|stop sharing)(?: .+)?"#),
         "Listening to app audio, live captions, meeting notes and automatic window sharing are Windows only. I can work with a transcript you show me."),
        (Rule(#"(?:close|remove|deduplicate|clean up) (?:all |the |my )*(?:duplicate|repeated|other) tabs(?: .+)?|close (?:everything|(?:all |the |my )*tabs) (?:except|but) .+|(?:how many|count|list|find|search|show) .*tabs .*all (?:my |the |browser )*windows|(?:where did i see|which page did i read|search my (?:browsing|browser) history) .+"#),
         "Bulk tab cleanup, history lookup and counts across windows are Windows only. I can count tabs in the front window."),
        (Rule(#"(?:turn on|enable|start|use|turn off|disable|show) (?:the |my )?(?:magnifier|dwell clicking|switch access|mouse keys)|click when i (?:rest|stop moving|hold) (?:the |my )?(?:mouse|pointer|cursor).*|give me more time to speak|(?:show|teach) me how to .+ with the keyboard|spell (?:[a-z] ){2,}[a-z]"#),
         "That hands-free control is Windows only. Try ‘Show numbers’ or use macOS Accessibility settings."),
        (Rule(#"(?:what did i say (?:yes|no) to|show (?:me )?my (?:approvals|consent history)|how much of my plan have i used|how long have we been talking|(?:show|read|list) (?:me )?(?:all )?(?:the |my )?notifications)(?: .+)?|(?:back up|backup) .+ (?:daily|weekly|every .+)|.+ even (?:when|if) (?:terp ?pilot|you're|you are) (?:is )?closed"#),
         "That history, usage or background service is Windows only. On Mac, scheduled requests need TerpPilot running."),
        (Rule(#"(?:install|enable|disable|load|uninstall|turn on|turn off|start|stop|use|configure) (?:the )?.+ (?:add ?on|plugin)|(?:connect|link) (?:to )?(?:roblox studio|obs|godot|blender|tern|home assistant)|blender .+|(?:tell me|let me know|notify me) when i (?:respawn|die|level up)|(?:make|create|draw) (?:me )?(?:a )?(?:pie|bar|line) chart(?: .+)?"#),
         "That Windows add-on or app connection isn't in the Mac version. I can use visible controls, not the bridge."),
        (Rule(#"(?:run|execute) .+ in (?:this|the current|the active) (?:window|tab|shell|terminal)(?: .+)?|(?:in (?:the|this) terminal )?(?:run|type) .+ (?:into|in) (?:the|my) terminal|(?:show me|walk me through|review) (?:what the agent changed|my changes|this branch.*)|which branch am i on|(?:what's|whats|what is) running on port .+|which dev servers .+|(?:how are my prs|what's new on my repo|why is the build red).*|tell me when (?:pr|pull request) .+|(?:build|test|lint) this project and .+"#),
         "Attached terminals and project integrations are Windows only. An approved Mac shell command runs separately in your home folder."),
        (Rule(#"(?:start |stop )?count(?:ing)? my hours|where did my time go.*|how long was i in .+|(?:search|find in) my .+ vault .+|(?:get me back|what have i copied|show me my clipboard history).*|(?:start a (?:tabata|pomodoro)|keep score for .+|track .+ as a habit|.+ my minecraft teammate .+|which lights are on|are any lights on|turn (?:on|off) the .+ lights|what is the temperature in the bedroom)"#),
         "That tracker or connected add-on is Windows only. It isn't running on this Mac.")
    ]

    static func notice(_ text: String) -> String? {
        if let why = Words.silentNotice(text) { return why }
        let said = Reflexes.civil(text)
        return groups.first { $0.0.full(said) != nil }?.1
    }
}
