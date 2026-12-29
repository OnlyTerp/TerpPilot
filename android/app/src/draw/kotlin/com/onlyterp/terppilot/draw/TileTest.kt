package com.onlyterp.terppilot.draw

import android.Manifest
import android.app.Application
import android.app.PendingIntent
import android.service.quicksettings.TileService
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.widgets.Destination
import com.onlyterp.terppilot.widgets.TalkTile
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowSpeechRecognizer
import org.robolectric.util.ReflectionHelpers
import terp.core.Settings
import java.lang.reflect.Proxy

/** The tile in Quick Settings: a tap does what stands there, also when something changed since. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class TileTest {
    private val app get() = Terp.here

    @Test fun aTapOpensWhatTheTileSays() {
        Stage.clock(); Stage.set(Look(dpi = 160))
        app.settings.all = Settings.All(welcomed = true)
        shadowOf(app as Application).grantPermissions(Manifest.permission.RECORD_AUDIO)
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
        Stage.connected(false)
        val tile = Robolectric.buildService(TalkTile::class.java).create().get()
        fun says(id: Int) = assertEquals(app.getString(id), tile.qsTile.subtitle)
        // Android's side of the tile. It gets what a tap opens.
        var sent: PendingIntent? = null
        val android = Class.forName("android.service.quicksettings.IQSService")
        ReflectionHelpers.setField(TileService::class.java, tile, "mService", Proxy.newProxyInstance(android.classLoader, arrayOf(android)) { _, call, with ->
            if (call.name == "startActivity") sent = with.filterIsInstance<PendingIntent>().single()
            null
        })
        fun opens(): String? { sent = null; tile.onClick(); Stage.settle(); return sent?.let { shadowOf(it).savedIntent.action } }
        tile.onStartListening(); Stage.settle()
        says(S.widgets_connect)
        // Android connects the bubble while the panel is open: the tile says so.
        Stage.connected(true); Stage.settle()
        says(S.widgets_talk)
        assertEquals(Destination.Talk.name, opens())
        // It connects, but the tile could not say it any more. Then nobody asked for the microphone.
        Stage.connected(false); Stage.settle()
        says(S.widgets_connect)
        tile.onStopListening()
        Stage.connected(true); Stage.settle()
        assertEquals(Destination.Connect.name, opens())
        // Android's own switch in the same panel closes the microphone. The tile changes while one looks at it, and a tap types.
        tile.onStartListening(); Stage.settle()
        says(S.widgets_talk)
        Stage.switchedOff(true)
        says(S.widgets_type)
        assertEquals(Destination.Type.name, opens())
        Stage.switchedOff(false)
        says(S.widgets_talk)
        assertEquals(Destination.Talk.name, opens())
        // Without speech recognition the microphone is of no use.
        ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(false)
        tile.onStartListening(); Stage.settle()
        says(S.home_talk_setup)
        assertEquals(Destination.Speech.name, opens())
    }
}
