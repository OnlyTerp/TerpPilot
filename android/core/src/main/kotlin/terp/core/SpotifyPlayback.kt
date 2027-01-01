package terp.core

import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.withTimeoutOrNull

/** What the player proves after a play request. Only PLAYING confirms playback. */
enum class SpotifyPlayback { PLAYING, DUPLICATE, FOUND, PAUSED, UNKNOWN }

private val spaces = Regex("\\s+")
private fun String.normalized() = trim().lowercase().replace(spaces, " ")
private val playlistSource = Regex("""playing from playlist[,:]? (.+)""")

// The playlist and its Pause button can stay visible throughout an ad break.
private val advert = Regex("""(?i)\b(?:ad|ads|advert|advertisements?|adverts|sponsored|ad break|publicidad|werbung|publicité|anuncio|annuncio|propaganda)\b""")
private val adControl = Regex("""(?i)(?:^|[_:/])(?:ads?|advert|advertisement|sponsored)(?:[_:/]|$)""")

private fun Row.advertising() = adControl.containsMatchIn(code) ||
    listOf(label, value, hint).any { advert.containsMatchIn(it) }

/** A selected result can just be saved to the library. Require playback words on the exact title. */
internal fun spotifyMatch(query: String, rows: List<Row>, active: Boolean): SpotifyPlayback {
    val wanted = query.normalized()
    if (wanted.isBlank() || wanted.length > 120 || containsSecret(query) || rows.any { it.secret || it.web || it.advertising() })
        return SpotifyPlayback.UNKNOWN
    val items = rows.filter { it.enabled && it.url.isBlank() && it.kind in setOf(Kind.TEXT, Kind.BUTTON, Kind.ROW) }
    val labels = items.map { it.label.normalized() }
    val names = setOf(wanted, "$wanted, playlist", "playlist, $wanted",
        "$wanted, playlist, spotify, made for you", "$wanted, playlist • spotify • made for you")
    val exact = labels.count { it in names }
    val matches = when {
        exact > 1 -> SpotifyPlayback.DUPLICATE
        exact == 1 -> SpotifyPlayback.FOUND
        else -> SpotifyPlayback.UNKNOWN
    }
    // Spotify exposes its player separately from search results. A Play button there means
    // that another app's audio must not make this request look successful.
    val controls = items.filter { it.code == "play_pause_button" }
    val control = controls.singleOrNull()?.label?.normalized()
    if (control == "play") return SpotifyPlayback.PAUSED
    if (!active || labels.any { it == "paused" || it.startsWith("paused, ") } ||
        controls.isNotEmpty() && control != "pause") return matches
    val title = items.singleOrNull { it.code == "track_info_view_title" }?.label?.normalized()
    if (title == wanted && control == "pause") return SpotifyPlayback.PLAYING
    // Only explicit playlist controls and sources identify the playlist, not ordinary results.
    val sources = labels.filter { it.startsWith("playing from ") }
    val sourceTitles = sources.mapNotNull { playlistSource.matchEntire(it)?.groupValues?.get(1) }
    val playlists = sourceTitles.toMutableSet()
    items.forEachIndexed { index, item ->
        val label = labels[index]
        if (item.kind == Kind.BUTTON && label.startsWith("pause playlist "))
            playlists.add(label.removePrefix("pause playlist "))
    }
    if (playlists.size > 1) return SpotifyPlayback.UNKNOWN
    val sourceMatches = sources.size == 1 && sourceTitles.singleOrNull() == wanted
    if (sources.isNotEmpty() && !sourceMatches) return matches
    val pause = items.count { (it.kind == Kind.BUTTON || it.code == "play_pause_button") && it.label.normalized() == "pause" }
    val named = items.count {
        val text = it.label.normalized()
        it.kind == Kind.BUTTON && text in setOf("pause playlist $wanted", "pause $wanted", "pause, $wanted") ||
            text in names && it.value.normalized() in setOf("playing", "now playing", "currently playing") ||
            names.any { name -> text == "$name, playing" || text == "playing, $name" || text == "$name, now playing" ||
                text == "now playing, $name" || text == "currently playing, $name" || text == "$name, currently playing" }
    }
    // A track can be playing inside a playlist with a different name.
    if (named == 1 || sourceMatches && pause == 1) return SpotifyPlayback.PLAYING
    return matches
}

/** Dispatch once through the platform's regular player. Never trust a launch as proof. */
internal suspend fun Services.playSpotify(phone: Phone, step: Step, source: Screen?, privateApps: Closed?): Services.Reply {
    val query = step.string("query")?.takeIf { it.isNotBlank() } ?: throw Trouble(Line(Line.Key.UNKNOWN_MUSIC_APP))
    reply(step, source)
    currentCoroutineContext().ensureActive()
    val playing = phone.spotifyPlayback(query, privateApps, ::musicActive)
    currentCoroutineContext().ensureActive()
    if (playing != SpotifyPlayback.PLAYING || phone.locked) throw Unsure(Line(Line.Key.SPOTIFY_UNCONFIRMED))
    return Services.Reply(Line(Line.Key.SPOTIFY_PLAYING))
}

/** Call after dispatching to Spotify. Never launch an app, repeat a command, or tap a result.
 * [active] is the platform audio signal. It is necessary but cannot identify a track by itself. */
internal suspend fun Phone.spotifyPlayback(query: String, privateApps: Closed? = null, active: () -> Boolean): SpotifyPlayback {
    fun Screen.available() = !locked && pack == "com.spotify.music" && closed == null &&
        !isBrowser && url.isBlank() && dialog == null && !partial &&
        privateApps?.coverLine(app, pack, title) == null && !advert.containsMatchIn(title)
    if (query.isBlank() || query.length > 120 || containsSecret(query)) return SpotifyPlayback.UNKNOWN
    return withTimeoutOrNull(1500L) {
        var last = SpotifyPlayback.UNKNOWN
        var previousKey: Int? = null
        repeat(5) { attempt ->
            if (attempt > 0) delay(150)
            currentCoroutineContext().ensureActive()
            val match = try {
                runInterruptible {
                    if (locked) return@runInterruptible null
                    val page = current()?.takeIf { it.available() } ?: return@runInterruptible null
                    val key = page.key
                    page.readAll()
                    if (page.key != key || !page.available()) return@runInterruptible null
                    val state = spotifyMatch(query, page.rows, active())
                    if (current()?.let { it.key == key && it.available() } != true) return@runInterruptible null
                    key to state
                }
            } catch (_: Trouble) {
                null
            } ?: return@withTimeoutOrNull SpotifyPlayback.UNKNOWN
            val (key, state) = match
            if (state == SpotifyPlayback.PLAYING && last == state && previousKey == key)
                return@withTimeoutOrNull state
            previousKey = key
            last = state
        }
        if (last == SpotifyPlayback.PLAYING) SpotifyPlayback.UNKNOWN else last
    } ?: SpotifyPlayback.UNKNOWN
}
