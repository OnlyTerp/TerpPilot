package com.onlyterp.terppilot.draw

import android.content.Intent
import com.onlyterp.terppilot.services.directions
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import terp.core.Step

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class DirectionsTest {
    @Test fun explicitGuidanceAndPreviewUseDifferentIntents() {
        for ((how, mode) in listOf("drive" to "driving", "walk" to "walking", "bike" to "bicycling")) {
            val to = "Station & Park #4"
            val step = Step("do" to "navigate", "to" to to, "how" to how, "dir_action" to "navigate")
            val view = directions(step)
            assertNull(view.data!!.getQueryParameter("dir_action"))
            val direct = directions(step, true)
            assertEquals(Intent.ACTION_VIEW, direct.action)
            assertEquals("com.google.android.apps.maps", direct.getPackage())
            assertEquals("navigate", direct.data!!.getQueryParameter("dir_action"))
            assertEquals(mode, direct.data!!.getQueryParameter("travelmode"))
            assertEquals(to, direct.data!!.getQueryParameter("destination"))
        }
    }
}
