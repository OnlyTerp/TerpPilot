package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.*
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.*

class PlanRenewalTokenTest {
    private class Saved(@Volatile var record: String?) : Keys {
        override fun get(name: String) = record
        override fun set(name: String, key: String?) { record = key }
    }

    private fun signedIn() = Saved("""{"host":"urn:uuid:1","client":"issued","subject":"me","scope":"$grant",
        "expires":3000,"access":"access0","refresh":"refresh0"}""")

    private fun renewal(access: String, refresh: JsonElement?) = buildJsonObject {
        put("access_token", access)
        put("token_type", "Bearer")
        put("expires_in", 3600)
        refresh?.let { put("refresh_token", it) }
    }

    @Test fun aRenewalWithoutANewRefreshTokenKeepsTheOldOne() = runBlocking {
        for (left in listOf(null, JsonNull, JsonPrimitive(""))) {
            var time = 4000L
            val used = mutableListOf<String?>()
            val saved = signedIn()
            val plan = ChatGptPlan(saved, { _, fields -> used += fields["refresh_token"]; renewal("access${used.size}", left) }) { time }
            assertEquals("access1", plan.access())
            assertEquals("still fresh", "access1", plan.access())
            assertTrue(plan.status().connected)
            time += 4000
            assertEquals("access2", plan.access())
            assertEquals(listOf<String?>("refresh0", "refresh0"), used)
        }
    }

    @Test fun aNewRefreshTokenStillReplacesTheOldOne() = runBlocking {
        var time = 4000L
        val used = mutableListOf<String?>()
        val plan = ChatGptPlan(signedIn(), { _, fields ->
            used += fields["refresh_token"]
            renewal("access${used.size}", JsonPrimitive("refresh${used.size}"))
        }) { time }
        plan.access()
        time += 4000
        plan.access()
        assertEquals(listOf<String?>("refresh0", "refresh1"), used)
    }

    @Test fun aRenewalWithoutAnAccessTokenIsStillRefused() = runBlocking {
        val saved = signedIn()
        val before = saved.record
        val plan = ChatGptPlan(saved, { _, _ -> renewal("", null) }) { 4000 }
        assertTrue(down { plan.access() }.contains("had a problem"))
        assertEquals(before, saved.record)
    }
}
