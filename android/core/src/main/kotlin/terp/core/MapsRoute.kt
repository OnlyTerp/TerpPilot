package terp.core

import java.net.URI
import java.net.URISyntaxException
import java.net.URLDecoder

/** Maps may ignore a directions field it does not know, and the route would silently lose a stop or a restriction. */
internal object MapsRoute {
    private val fields = setOf("api", "origin", "origin_place_id", "destination", "destination_place_id", "travelmode",
        "waypoints", "waypoint_place_ids", "dir_action", "avoid")
    private val modes = setOf("driving", "walking", "bicycling", "transit")
    private val avoidable = setOf("tolls", "highways", "ferries")
    private const val MAX_STOPS = 9

    /** What is wrong with a Google Maps directions link, or null. Other addresses are not judged. The reason never repeats the link. */
    fun problem(url: String): String? {
        val uri = try { URI(url) } catch (_: URISyntaxException) { return null }
        if (!uri.scheme.equals("https", ignoreCase = true) || !uri.host.equals("www.google.com", ignoreCase = true) ||
            uri.port !in setOf(-1, 443) || uri.rawPath != "/maps/dir/") return null
        val given = uri.rawQuery.orEmpty().split('&').filter { it.isNotEmpty() }
            .map { decode(it.substringBefore('=')) to decode(it.substringAfter('=', "")) }
        if (("api" to "1") !in given) return null

        if (given.any { it.first !in fields }) return "The Maps link has an unknown field. Use only ${fields.joinToString()}."
        val route = given.toMap()
        if (route.size != given.size) return "The Maps link repeats a field. Give each field once."
        if (route["destination"].isNullOrBlank()) return "The Maps link needs a destination."
        if (route["travelmode"]?.let { it !in modes } == true) return "The Maps link needs one travelmode of ${modes.joinToString()}."
        if (route["avoid"]?.split(',')?.all { it in avoidable } == false)
            return "The Maps link can only avoid ${avoidable.joinToString()}, with commas between them."
        val stops = route["waypoints"]?.split('|').orEmpty()
        if (stops.any { it.isBlank() }) return "The Maps link has an empty stop in waypoints."
        if (stops.size > MAX_STOPS) return "The Maps link can have at most $MAX_STOPS stops in waypoints."
        return null
    }

    private fun decode(text: String): String = URLDecoder.decode(text, "UTF-8")
}
