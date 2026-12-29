package terp.core

/**
 * Keep the output separate from the media. A device offered in Connect is not the active device.
 * Only a real Spotify window can supply controls or evidence, never an answer from the planner.
 */
internal class SpotifyRequest private constructor(
    val target: String, private val first: Boolean, private val routeOnly: Boolean,
) {
    data class Match(val row: Row, val name: String, val group: Boolean)

    private var tried: String? = null
    private var opened = false
    private var pressedPlay = false
    private var playable = false
    private var offered: String? = null
    private var selected: String? = null
    private var playlistPlaying = false

    private fun Seen.usable() = pack == PACKAGE && !partial && hidden == 0 && rows.none { it.secret }
    private fun Seen.safeRows() = rows.filter { !it.secret && !it.web && it.enabled }
    private fun Row.reading() = name.flat.lowercase()
    private fun Row.device() = reading().substringBefore(",").trim().removePrefix("connect to ")
        .replace(Regex("""\s*\+\s*(?=\d+$)"""), " +")
    private fun Row.grouped() = group.containsMatchIn(device())

    fun picker(page: Seen) = page.usable() &&
        (page.title.equals("Connect", true) || page.safeRows().any { it.reading() in headers }) &&
        page.safeRows().any { it.device() in phones || it.reading().startsWith("playing on ") ||
                it.reading().startsWith("connected to ") || it.selected == true }

    private fun candidate(page: Seen): Match? {
        if (!picker(page) || target.isBlank()) return null
        val visible = page.safeRows().filter { it.kind.pressable && !it.kind.holdsText && it.kind != Kind.CHECKBOX &&
            it.reading().substringAfter(",", "").trim() in suffixes }
        val exact = visible.filter { it.device() == target }
        val hits = exact.ifEmpty { visible.filter { it.grouped() && it.device().replace(group, "").trim() == target } }
        val row = hits.singleOrNull() ?: return null
        return Match(row, row.device(), row.grouped())
    }

    fun choose(page: Seen): Match? = if (tried == null && !active(page)) candidate(page) else null

    /** A grouped row can affect other people. Even a perfect name match needs an explicit review. */
    fun prompt(page: Seen, step: Step): Gate.Prompt? {
        if (step.act != "click" || !picker(page)) return null
        val to = choose(page)?.takeIf { it.row.id == step.id } ?: return null
        if (!to.group) return null
        return Gate.Prompt(listOf(Gate.Prompt.Part.Raw(
            "Play on the group “" + to.row.name.substringBefore(",").flat + "”? More than one speaker may play.")),
            Event.Hold.Action.PRESS)
    }

    fun opener(page: Seen): Row? {
        if (opened || !page.usable() || picker(page) || !readyToTransfer() || active(page) ||
            !(routeOnly || playing(page))) return null
        return page.safeRows().singleOrNull { !it.web && it.kind in setOf(Kind.ROW, Kind.BUTTON) &&
            it.reading() in setOf("connect to a device", "spotify connect", "select a device", "devices available") }
    }

    fun allows(page: Seen?, step: Step): Boolean {
        if (step.act == "settings" || step.act == "open" && step.string("app")?.lowercase() !in setOf("spotify", PACKAGE)) return false
        if (page == null || page.pack != PACKAGE) return step.act in setOf("open", "wait", "look", "mark")
        if (step.act in setOf("point", "hold")) return false
        if (step.act == "phone" && step.string("act") == "play" && (pressedPlay || playing(page))) return false
        if (picker(page)) return when (step.act) {
            "look", "wait", "mark", "scroll" -> true
            "click" -> choose(page)?.row?.id == step.id
            "key" -> step.string("keys") == "back"
            else -> false
        }
        if (step.act == "click") {
            val row = page.row(step.id) ?: return false
            if (row.grouped() || row.device() == target || row.reading() == "play" && (pressedPlay || playing(page))) return false
            val item = playlist(row)
            if (first && item != null && (offered == null || item != offered || selected != null)) return false
            if (first && row.reading() == "play" && selected == null) return false
        }
        return true
    }

    fun did(page: Seen?, step: Step) {
        if (step.act == "phone" && step.string("act") == "play") pressedPlay = true
        if (page == null || !page.usable() || step.act != "click") return
        val row = page.row(step.id) ?: return
        if (row.reading() == "play") pressedPlay = true
        if (opener(page)?.id == row.id) opened = true
        if (picker(page)) tried = row.device()
        else if (first && offered != null && playlist(row) == offered) selected = offered
    }

    private fun playing(page: Seen) = page.safeRows().any { it.reading() == "pause" ||
        it.reading().startsWith("pause, ") || it.reading().startsWith("now playing, ") ||
        it.reading().startsWith("playing on ") }

    fun observe(page: Seen?) {
        if (page == null || !page.usable()) return
        if (!picker(page)) playable = playing(page)
        if (!first) return
        if (offered == null) offered = page.safeRows().firstNotNullOfOrNull(::playlist)
        val expected = selected ?: return
        if (playing(page) && page.safeRows().any { it.reading() in setOf("playing from $expected",
            "playing from playlist $expected", "playing from playlist, $expected") ||
            it.selected == true && playlist(it) == expected }) playlistPlaying = true
    }

    fun readyToTransfer() = !first || playlistPlaying
    fun transferred() = tried != null
    fun active(page: Seen): Boolean {
        if (!page.usable()) return false
        val wanted = tried ?: target
        val picker = picker(page)
        val rows = page.safeRows()
        val outputs = rows.mapNotNull { row ->
            val text = row.reading()
            when {
                text.startsWith("playing on ") -> text.removePrefix("playing on ").substringBefore(",")
                text.startsWith("connected to ") -> text.removePrefix("connected to ").substringBefore(",")
                text.startsWith("current device, ") -> text.removePrefix("current device, ").substringBefore(",")
                picker && (row.selected == true && row.kind in setOf(Kind.ROW, Kind.BUTTON, Kind.RADIO) ||
                    text.substringAfter(", ", "") in current) -> row.device()
                else -> null
            }
        }.distinct()
        return outputs.singleOrNull() == wanted
    }

    fun verified(page: Seen?) = page != null && active(page) && (routeOnly || playing(page) ||
        picker(page) && playable && page.safeRows().none { it.reading() == "play" }) && (!first || playlistPlaying)
    fun result() = if (routeOnly) "Spotify is connected to " + (tried ?: target) + "."
        else "Spotify is playing on " + (tried ?: target) + "."
    fun uncertain() = if (first && !playlistPlaying)
        "I couldn’t verify the first playlist and the speaker. Check what’s playing in Spotify."
        else "I couldn’t confirm playback on $target. Check the active device in Spotify Connect."
    fun missing() = "Which Spotify Connect device should I use? Say its name as shown."
    fun instructions() = "\nVerify each requested part separately. Use Spotify Connect for audio output. " +
        "Target speaker: " + target.json + ". A device in the list is only available. Check which device is active. " +
        "Do not repeat play, change Bluetooth settings, invite people, or guess another device." +
        (if (first) " Select the first explicitly labelled playlist and check that it is playing. A Play button alone is insufficient." else "") +
        (if (tried != null) " A destination was already tapped. Do not tap it again." else "")

    companion object {
        const val PACKAGE = "com.spotify.music"
        // A home tile or a Play button cannot establish a personal listening rank.
        private val ranked = Regex("""(?i)(?:(?:please|can you|could you|would you)[, ]+)*(?:(?:open(?: up)?|launch) spotify[, ]+(?:and )?(?:then )?)?play (?:my |the )?(?:most[ -](?:played|listened[ -]to) (?:spotify )?playlist|(?:spotify )?playlist (?:i|i['’]ve) (?:played|listened to) (?:the )?most)(?: (?:this year|so far this year|of the year|of 20\d\d))?(?: (?:on|in|using) spotify)?[.!]?""")
        fun wantsRank(said: String) = said.length <= 320 && ranked.matches(said.flat)
        // With no title there is nothing to search for. Quoted titles still go to the player verbatim.
        private val unnamed = Regex("""(?i)(?:(?:please|can you|could you|would you)[, ]+)*(?:(?:open(?: up)?|launch) spotify[, ]+(?:and )?(?:then )?)?play (?:my |the |a )?playlist(?: (?:on|in|using) spotify)?[.!]?""")
        fun unnamedPlaylist(said: String) = said.length <= 320 && unnamed.matches(said.flat)
        private val titleAnswer = Regex("""(?i)(?:(?:it['’]s|it is|it['’]s actually|the playlist is) (?:called|named) |(?:called|named) )([\p{L}\p{N}][\p{L}\p{N} ’'-]{0,119})[.!]?""")
        fun playlistTitle(said: String, previous: String?): Step? {
            if (previous == null || !wantsRank(previous) && !unnamedPlaylist(previous)) return null
            val title = titleAnswer.matchEntire(said.flat)?.groupValues?.get(1) ?: return null
            if (Trust.answer(title) != null || excluded.containsMatchIn(title.lowercase()) ||
                Regex("""(?i)\b(cancel|stop|never mind|nevermind|then|and|instead)\b""").containsMatchIn(title)) return null
            return ReflexApps.read("play $title on Spotify")?.takeIf {
                it.string("player") == "spotify" && it.string("query") == title
            }
        }
        private val headers = setOf("connect", "spotify connect", "connect to a device", "select a device")
        private val phones = setOf("this phone", "this device")
        private val current = setOf("current device", "connected", "currently playing", "playing")
        private val suffixes = setOf("", "google cast", "spotify connect", "bluetooth", "speaker", "available", "speaker group", "group")
        private val group = Regex("""\s*\+\s*[1-9][0-9]*$""")
        private val says = Regex("""^(?:(?:please|can you|could you|would you|hey terppilot)[, ]+)*(?:open(?: up)? spotify|launch spotify|play|put|switch|move|transfer|connect|cast|stream|send (?:it|the music))\b""")
        private val out = Regex("""\b(?:on|over|to|through|in|using|via|at) (?:the |my )?(?=([\p{L}\p{N} +’'-]{1,64})$)""")
        private val called = Regex("""\b(?:speaker|device|group|speakers) (?:called|named) (?:the )?([\p{L}\p{N} +’'-]{1,50})$""")
        private val excluded = Regex("""\b(?:don['’]?t|do not|never|except|instead|without|not|or|unless|if)\b""")
        private val count = Regex("""\s+plus (one|two|three|four|[1-9]\d*)$""")
        private val firstPlaylist = Regex("""\b(?:first|top|suggested|recommended|presented|shown|offered|displayed|visible)\b""")

        private val titleRequest = Regex("""(?i)(?:(?:please|can you|could you|would you)[, ]+)*(?:(?:open(?: up)?|launch) spotify[, ]+(?:and )?(?:then )?)?play (?:my |the )?(?:playlist (?:(?:called|named) )?([\p{L}\p{N} ’'-]{1,80}?)|([\p{L}\p{N} ’'-]{1,80}?) playlist)(?: (?:on|in|using) spotify)?[.!]?""")
        private val nonTitle = Regex("""\b(?:playlist|speaker|device|spotify|second|third|last|latest|most|favourite|favorite|random|cancel|either|any|another|this|that|next|then|and|via|over|through|group|outside)\b""")
        fun namedPlaylist(said: String): NamedPlaylist? {
            if (said.length > 320 || !said.contains("playlist", true)) return null
            val match = titleRequest.matchEntire(said.flat) ?: return null
            val name = match.groupValues[1].ifEmpty { match.groupValues[2] }
            val plain = name.lowercase()
            if (firstPlaylist.containsMatchIn(plain) || excluded.containsMatchIn(plain) ||
                nonTitle.containsMatchIn(plain)) return null
            // Reject compound requests, player or speaker qualifiers and nonliteral media references.
            if (ReflexApps.read("play $name")?.string("query") != name) return null
            return NamedPlaylist(name)
        }

        private val follow = Regex("""(?i)^(?:it['’]?s |it is |I mean |use |choose |play it on )?(?:actually )?(?:called |named )?(?:the )?([\p{L}\p{N} +’'-]{1,40}?)(?: speaker)?(?:[, .]+(?:please )?remember (?:it|this|that))?[.!]?$""")
        fun reply(said: String, previous: String?): SpotifyRequest? {
            val original = previous?.let { read(it) } ?: return null
            val answer = follow.matchEntire(said.flat.removePrefix("Go back, "))?.groupValues?.get(1) ?: return null
            if (Trust.answer(answer) != null || excluded.containsMatchIn(answer.lowercase())) return null
            val corrected = read("Play this on the speaker called $answer") ?: return null
            return SpotifyRequest(corrected.target, original.first, original.routeOnly)
        }

        fun read(said: String, notes: List<String> = emptyList()): SpotifyRequest? {
            val text = said.flat.lowercase().trimEnd('.', '!')
            if (text.length !in 4..800 || !says.containsMatchIn(text) || excluded.containsMatchIn(text)) return null
            if ("playlist" !in text && !Regex("""\b(?:play|switch|move|transfer|cast|stream|connect|put|send)\b""").containsMatchIn(text)) return null
            val named = called.find(text)?.groupValues?.get(1)
            val tail = named ?: out.findAll(text).lastOrNull()?.groupValues?.get(1) ?: return null
            val label = tail.removeSuffix(" speakers").removeSuffix(" speaker").removeSuffix(" device").trim()
            if (label.isEmpty() || label in headers || label in phones || label in setOf("spotify", "speaker", "bluetooth", "here") ||
                label.split(" ").size > 6 || Regex("""\b(?:and|then|from|with|play|pause|open|press|spotify|search)\b""").containsMatchIn(label)) return null
            if (named == null && label == tail && "spotify" !in text && !text.startsWith("play it ") &&
                !text.startsWith("play this ") && !text.startsWith("switch ") && !text.startsWith("transfer ") &&
                !text.startsWith("move ")) return null
            val fact = Regex("""(?i)^(?:my |the )?""" + Regex.escape(label) + """ speaker is (?:called |named )?(.{1,48})$""")
            val aliases = if (named != null) emptyList() else notes.mapNotNull { fact.matchEntire(it.flat)?.groupValues?.get(1)?.lowercase() }.distinct()
            val raw = when (aliases.size) {
                0 -> label
                1 -> aliases.single()
                else -> return SpotifyRequest("", false, false) // require a fresh name on the picker
            }
            val target = count.replace(raw.removePrefix("the ").removeSuffix(" speaker")) { match ->
                val n = match.groupValues[1]
                " +" + (mapOf("one" to "1", "two" to "2", "three" to "3", "four" to "4")[n] ?: n)
            }.replace(Regex("""\s*\+\s*(?=\d+$)"""), " +")
            if (target.isBlank() || containsSecret(target)) return null
            val playlist = "playlist" in text && (firstPlaylist.containsMatchIn(text) || "the playlist" in text || "this playlist" in text)
            return SpotifyRequest(target, playlist, text.startsWith("transfer ") || text.startsWith("move ") || text.startsWith("switch "))
        }
    }
}

private fun playlist(row: Row): String? {
    if (row.web || row.secret || !row.enabled || !row.kind.pressable) return null
    val text = row.name.flat.lowercase()
    return when {
        text.startsWith("playlist, ") -> text.removePrefix("playlist, ")
        text.startsWith("play playlist ") -> text.removePrefix("play playlist ")
        text.endsWith(", playlist") -> text.removeSuffix(", playlist")
        else -> null
    }?.takeIf { it.isNotBlank() }
}

/** A library tile can open the playlist or start it. Never resume the unrelated mini-player. */
internal class NamedPlaylist(private val name: String) {
    private val title = name.lowercase()

    /** Search inside Spotify only when the library or home screen has no sign of the title. */
    fun search(page: Seen): Step? {
        if (!usable(page) || page.title.flat.lowercase() !in setOf("spotify", "your library", "home") ||
            page.rows.any { it.text().startsWith("playing from ") || title in it.text() }) return null
        val url = ReflexPlaces.search("search Spotify for “$name”") ?: return null
        if (ReflexApps.searchApp(url) != "Spotify") return null
        return Step("do" to "go", "url" to url)
    }

    fun usable(page: Seen) = page.pack == SpotifyRequest.PACKAGE && page.url.isBlank() && page.dialog == null &&
        !page.partial && page.hidden == 0 && page.rows.none { it.secret || it.web }

    private fun Row.text() = name.flat.lowercase()
    private fun entries(page: Seen) = page.rows.filter { playlist(it) == title }
    fun ambiguous(page: Seen) = entries(page).size > 1
    fun entry(page: Seen): Row? = if (!usable(page) || playing(page)) null else entries(page).singleOrNull()
        ?.takeIf { it.kind in setOf(Kind.ROW, Kind.BUTTON) && it.url.isBlank() && !it.holds }

    fun playing(page: Seen): Boolean {
        if (!usable(page)) return false
        val sources = page.rows.filter { it.text().startsWith("playing from ") }
        val source = sources.singleOrNull() ?: return false
        return source.kind == Kind.TEXT && source.enabled && source.text() in setOf("playing from playlist $title", "playing from playlist, $title") &&
            page.rows.count { it.enabled && it.kind == Kind.BUTTON && it.text() == "pause" } == 1
    }

    fun play(page: Seen): Row? {
        if (!usable(page) || page.title.flat.lowercase() != title) return null
        val rows = page.rows
        if (rows.count { it.kind == Kind.TEXT && it.text() == title } != 1 ||
            rows.any { it.text().startsWith("paused") || it.text().startsWith("now playing") ||
                it.text().startsWith("playing from ") || it.text() == "pause" || playlist(it) != null }) return null
        return rows.singleOrNull { it.kind == Kind.BUTTON && it.text() == "play" }
            ?.takeIf { button ->
                val preceding = rows.getOrNull(rows.indexOf(button) - 1)
                button.enabled && button.url.isBlank() && !button.holds && preceding?.kind == Kind.TEXT &&
                    (preceding.text() == "playlist" || preceding.text().startsWith("playlist ·"))
            }
    }
}
