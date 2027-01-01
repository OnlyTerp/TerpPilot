package terp.core

/** A title search cannot pick "the first playlist" or route audio to a speaker. "Chill playlist" is still a good search. */
internal object SpotifyRequest {
    private val playlist = Regex("""(?i)^(?:an?|any|some|the)(?: (?:first|second|third|last|latest|newest|next|top|most)\b.*)? playlists?\b|\bplaylists? (?:called|named)\b""")
    private val output = Regex("""(?i)\b(?:on|over|through|using|via|in|to|at) +[^,]*\b(?:speakers?|devices?|groups?|headphones?|headsets?|earbuds?|earphones?)\b""")

    fun needsSelection(request: String): Boolean {
        if (!request.startsWith("play ", ignoreCase = true)) return false
        val title = request.drop(5).trimStart()
        // A quoted title may itself describe a playlist or a speaker.
        val outside = when (title.firstOrNull()) {
            '"' -> title.substringAfterLast('"')
            '“' -> title.substringAfterLast('”')
            '\'' -> title.substringAfterLast('\'')
            '‘' -> title.substringAfterLast('’')
            else -> title
        }
        return output.containsMatchIn(outside) || playlist.containsMatchIn(outside)
    }
}
