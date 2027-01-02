import Foundation

/// Requests for Windows services that a Mac planner cannot see. Match the
/// user's command, never the contents of a window or a planner's reply.
enum WindowsOnly {
    private static let agent = #"(?:claude(?: code)?|codex|chat ?gpt|gemini|antigravity|hermes|omp|o m p|t3(?: code)?|t 3(?: code)?|tern)"#
    private static let groups: [(Rule, String)] = [
        (Rule(#"(?:(?:ask|have|tell|start) )?(?:terp ?pilot (?:to )?)?(?:keep checking in on|check in on|(?:start |keep )?(?:monitoring|monitor|watching|watch|tracking|track|overseeing)) (?:[\w']+ ){0,8}\#(agent) (?:agent )?(?:chats?|sessions?|threads?|conversations?)(?: .*)?"#),
         "Watching existing coding sessions is Windows only. I can watch for text in a visible window instead."),
        (Rule(#"what(?:'s| is|s) (?:waiting|in (?:the|my) queue)|do the (?:last|second|third|fourth) one first|(?:skip|move|remove) (?:the )?(?:next|second|last) (?:job|request|one) (?:in|from) (?:the|my) queue"#),
         "Spoken queue management is Windows only. On Mac requests wait in order; Stop clears the queue."),
        (Rule(#"(?:when .+ writes? (?:read|tell|show|notify) .+|(?:tell me|notify me) when .+ writes?|what did i miss in (?:the|my) notifications|(?:turn on|enable) read my notifications)"#),
         "The Windows notification reader isn't available on Mac. I can inspect a message you show me."),
        (Rule(#"(?:take|save|capture|make) (?:a )?(?:screen ?shot|screen capture|picture) of (?:just )?(?:this|that|the|my)(?: current| active| front)? window|screen ?shot (?:this|the current|the active) window"#),
         "Window-only capture by voice is Windows only. I didn't capture the whole desktop. On Mac press Shift–Command–4, then Space, and choose the window."),
        (Rule(#"(?:do|repeat) this for (?:everybody|everyone|every row|all the rows) (?:in|on) .+|what (?:have you learned|did you learn) from me|forget what you learned|whenever .+ comes up remind me .+"#),
         "Learning tasks or showing reminders from activity is Windows only. I can remember a fact or routine you give me."),
        (Rule(#"(?:give|hand|send|pass) (?:this|that|the) (?:error|log|project|bug|crash|stack trace) to \#(agent)(?: .+)?|have \#(agent) (?!as (?:a |my )?(?:research |background )?helper\b).+|(?:set up|start|make|create|build) (?:a |my )?new .+ (?:in|with|for) (?:roblox studio|unity|unreal(?: engine)?|godot)|(?:read|open|check) (?:the )?(?:last |latest )?(?:unity|unreal|godot)(?: editor)? (?:logs?|errors?)|which scenes use .+|(?:add|create) (?:a )?.+ button (?:and )?put it on .+|(?:set up|install|enable) (?:the )?(?:godot|roblox studio|blender) (?:bridge|helper)|(?:do i have|is there) anything (?:not pushed|unpushed)|(?:what|which) key is .+ on"#),
         "The project and game-editor bridges are Windows only. On Mac I can read visible errors or ask a new text-only helper, not give it your project."),
        (Rule(#"(?:i spent|i lent|keep track of when|make a checklist called|create a checklist called) .+|how much did i spend .+|who still has something of mine|.+ rounds of .+ (?:work|rest) .+|give .+ (?:seconds|minutes) each|start .+ my minecraft teammate(?: .+)?|go on with .+ book where we stopped.*|(?:how is|what is|what's|whats) (?:the )?(?:air quality|pollen count|uv index)(?: .+)?|will i need sunscreen.*"#),
         "That Windows add-on isn't available in the Mac app. I haven't saved or started anything."),
        (Rule(#"(?:(?:ask|have|get|tell) terp ?pilot (?:to )?)?(?:(?:until|till) i (?:say (?:to )?stop|stop you|tell you to stop) )?(?:watch|monitor|manage|handle|track|observe|supervise|follow|babysit|oversee|keep (?:an eye|a watch|watch|tabs|an eye out) (?:on|over|for)|(?:keep|continue|start|begin|go on) (?:to )?(?:watching|monitoring|tracking|observing|following|watch|monitor|track)|look after|check on|stay on top of|pay attention to|keep up with|let me know what happens in|set up monitoring for) (?:[\w']+ ){0,14}(?:sessions?|threads?|agent chats?|(?:chats?|conversations?|instances?|runs?) (?:in|with|of|on) \#(agent))(?: .*)?|(?:watch|monitor|manage|handle) (?:my )?\#(agent) (?:until|while|for project) .+"#),
         "Watching existing coding sessions is Windows only. I can watch for text in a visible window instead."),
        (Rule(#"(?:(?:tell|ask|message|give|write|prompt|use|send (?:this|that|it|a message) to) (?:my )?|(?:hey )?)\#(agent) (?!and \#(agent)\b)(?!as (?:a |my )?(?:research |background )?helper\b).+|(?:catch me up on|what did you (?:tell|send to)|what did|how is) (?:my )?\#(agent)(?: .*)?|(?:go|switch|take me|jump) to (?:the )?.+ (?:in (?:tern|t3(?: code)?)|thread)|(?:open|go to|switch to) the thread .+|(?:read|summari[sz]e) .+ agents'? chats?.*|who is waiting for me|what did the agents do .+"#),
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
        (Rule(#"(?:close|remove|deduplicate|clean up) (?:[\w']+ ){0,6}tabs(?: .+)?|close everything (?:except|but) .+|(?:how many|count|list|find|search|show) .*tabs .*(?:all|both|every) (?:my |the |browser )*windows?|(?:where did i see|which page did i read|search my (?:browsing|browser) history) .+"#),
         "Bulk tab cleanup, history lookup and counts across windows are Windows only. I can count tabs in the front window."),
        (Rule(#"(?:turn on|enable|start|use|turn off|disable|show) (?:the |my )?(?:magnifier|dwell clicking|switch access|mouse keys)|click when i (?:rest|stop moving|hold) (?:the |my )?(?:mouse|pointer|cursor).*|give me more time to speak|(?:show|teach) me how to .+ with the keyboard|spell (?:[a-z] ){2,}[a-z]"#),
         "That hands-free control is Windows only. Try ‘Show numbers’ or use macOS Accessibility settings."),
        (Rule(#"(?:what did i say (?:yes|no) to|show (?:me )?my (?:approvals|consent history)|how much of my plan have i used|how long have we been talking|(?:show|read|list) (?:me )?(?:all )?(?:the |my )?notifications)(?: .+)?|(?:back up|backup) .+ (?:daily|weekly|every .+)|.+ even (?:when|if) (?:terp ?pilot|you're|you are) (?:is )?closed"#),
         "That history, usage or background service is Windows only. On Mac, scheduled requests need TerpPilot running."),
        (Rule(#"(?:install|enable|disable|load|uninstall|turn on|turn off|start|stop|use|configure) (?:the )?.+ (?:add ?on|plugin|windows shortcut book)|(?:connect|link) (?:to )?(?:roblox studio|obs|godot|blender|tern|home assistant)|blender (?!render\b).+|(?:tell me|let me know|notify me) when i (?:respawn|die|level up)|(?:make|create|draw) (?:me )?(?:a )?(?:pie|bar|line) chart(?: .+)?"#),
         "That Windows add-on or app connection isn't in the Mac version. I can use visible controls, not the bridge."),
        (Rule(#"(?:run|execute) .+ in (?:this|the current|the active) (?:window|tab|shell|terminal)(?: .+)?|(?:in (?:the|this) terminal )?(?:run|type) .+ (?:into|in) (?:the|my) terminal|(?:show me|walk me through|review) (?:what the agent changed|my changes|this branch.*)|which branch am i on|(?:what's|whats|what is) running on port .+|which dev servers .+|(?:how are my prs|what's new on my repo|why is the build red).*|tell me when (?:pr|pull request) .+|(?:build|test|lint) this project and .+"#),
         "Attached terminals and project integrations are Windows only. An approved Mac shell command runs separately in your home folder."),
        (Rule(#"(?:start |stop )?count(?:ing)? my hours|where did my time go.*|how long was i in .+|(?:search|find in) my .+ vault .+|(?:get me back|what have i copied|show me my clipboard history).*|(?:start a (?:tabata|pomodoro)|keep score for .+|track .+ as a habit|.+ my minecraft teammate .+|which lights are on|are any lights on|turn (?:on|off) the .+ lights|what is the temperature in the bedroom)"#),
         "That tracker or connected add-on is Windows only. It isn't running on this Mac.")
    ]

    static func notice(_ text: String) -> String? {
        if let why = Words.silentNotice(text) { return why }
        let said = Reflexes.civil(text)
        // A visible “it says …” is a text watch, not an audio transcript.
        if Reflexes.waits(said) != nil { return nil }
        return groups.first { $0.0.full(said) != nil }?.1
    }
}
