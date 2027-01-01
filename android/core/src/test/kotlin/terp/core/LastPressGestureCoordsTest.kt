package terp.core

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class LastPressGestureCoordsTest {
    private class Prepared(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        override val sees = true
        val asked = mutableListOf<String>()
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String {
            asked += text
            return replies.getOrElse(asked.lastIndex) { """{"do":"fail","say":"Stopped."}""" }.also(onText)
        }
        override fun fresh() {}
    }

    private fun canvasPhone(
        onTap: FakePhone.(Int, Int, Boolean) -> Unit = { _, _, _ -> },
        onSwipe: FakePhone.(Int, Int, Int, Int) -> Unit = { _, _, _, _ -> },
    ) = object : FakePhone(listOf(Row(1, Kind.TEXT, "Canvas")), "Draw", "example.draw") {
        override fun tap(x: Int, y: Int, long: Boolean) {
            super.tap(x, y, long)
            onTap(x, y, long)
        }

        override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) {
            super.swipe(fromX, fromY, toX, toY, ms)
            onSwipe(fromX, fromY, toX, toY)
        }
    }.apply { photo = byteArrayOf(1) }

    @Test fun pointAtDifferentCoordinatesAfterMissIsAllowed() = runBlocking {
        val phone = canvasPhone(onTap = { x, y, _ ->
            if (x == 540 && y == 1152) rows += Row(2, Kind.TEXT, "Target hit")
        })
        val holds = mutableListOf<Event.Hold>()
        val brain = Prepared(
            """{"do":"see"}""",
            """{"do":"point","x":100,"y":200,"on":"Canvas"}{"do":"see"}""",
            """{"do":"point","x":500,"y":600,"on":"Canvas"}{"do":"done","expect":[{"shows":"Target hit"}]}""",
        )

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run("hit the target on the canvas")
        }
        assertEquals(Status.DONE, result.status)
        assertEquals(2, holds.size)
        assertEquals(listOf("tap 108 384 false", "tap 540 1152 false"), phone.did)
    }

    @Test fun pointAtExactSameCoordinatesAfterMissIsBlocked() = runBlocking {
        val phone = canvasPhone()
        val holds = mutableListOf<Event.Hold>()
        val brain = Prepared(
            """{"do":"see"}""",
            """{"do":"point","x":100,"y":200,"on":"Canvas"}{"do":"see"}""",
            """{"do":"point","x":100,"y":200,"on":"Canvas"}{"do":"done","expect":[{"shows":"Target hit"}]}""",
            """{"do":"fail","say":"Duplicate point blocked."}""",
        )

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run("hit the target on the canvas")
        }
        assertEquals(Status.FAIL, result.status)
        assertEquals(1, holds.size)
        assertEquals(listOf("tap 108 384 false"), phone.did)
        assertTrue(brain.asked.last(), Line.Key.ALREADY_TRIED_PRESS.english in brain.asked.last())
    }

    @Test fun pointLongPressAtSameSpotDistinguishedFromTap() = runBlocking {
        val phone = canvasPhone(onTap = { x, y, long ->
            if (x == 108 && y == 384 && long) rows += Row(2, Kind.TEXT, "Menu opened")
        })
        val holds = mutableListOf<Event.Hold>()
        val brain = Prepared(
            """{"do":"see"}""",
            """{"do":"point","x":100,"y":200,"on":"Canvas"}{"do":"see"}""",
            """{"do":"point","x":100,"y":200,"how":"hold","on":"Canvas"}{"do":"done","expect":[{"shows":"Menu opened"}]}""",
        )

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run("activate the canvas menu")
        }
        assertEquals(Status.DONE, result.status)
        assertEquals(2, holds.size)
        assertEquals(Event.Hold.Action.TAP, holds[0].action)
        assertEquals(Event.Hold.Action.HOLD, holds[1].action)
        assertEquals(listOf("tap 108 384 false", "tap 108 384 true"), phone.did)
    }

    @Test fun swipeWithDifferentEndpointsIsAllowed() = runBlocking {
        val phone = canvasPhone(onSwipe = { _, _, _, toY ->
            if (toY == 1536) rows += Row(2, Kind.TEXT, "Swiped")
        })
        val holds = mutableListOf<Event.Hold>()
        val brain = Prepared(
            """{"do":"see"}""",
            """{"do":"swipe","from":[100,500],"to":[900,500],"on":"Canvas"}{"do":"see"}""",
            """{"do":"swipe","from":[100,500],"to":[900,800],"on":"Canvas"}{"do":"done","expect":[{"shows":"Swiped"}]}""",
        )

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run("drag across the canvas")
        }
        assertEquals(Status.DONE, result.status)
        assertEquals(2, holds.size)
        assertEquals(listOf("swipe 108 960 972 960", "swipe 108 960 972 1536"), phone.did)
    }

    @Test fun identicalSwipeOnUnchangedPageIsBlocked() = runBlocking {
        val phone = canvasPhone()
        val holds = mutableListOf<Event.Hold>()
        val brain = Prepared(
            """{"do":"see"}""",
            """{"do":"swipe","from":[100,500],"to":[900,500],"on":"Canvas"}{"do":"see"}""",
            """{"do":"swipe","from":[100,500],"to":[900,500],"on":"Canvas"}{"do":"done","expect":[{"shows":"Swiped"}]}""",
            """{"do":"fail","say":"Duplicate swipe blocked."}""",
        )

        val result = withTimeout(5000) {
            Pilot(phone, phone, { brain }, { null }, { holds += it; true }).run("drag across the canvas")
        }
        assertEquals(Status.FAIL, result.status)
        assertEquals(1, holds.size)
        assertEquals(listOf("swipe 108 960 972 960"), phone.did)
        assertTrue(brain.asked.last(), Line.Key.ALREADY_TRIED_PRESS.english in brain.asked.last())
    }
}
