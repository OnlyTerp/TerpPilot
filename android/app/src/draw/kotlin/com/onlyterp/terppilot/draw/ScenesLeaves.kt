package com.onlyterp.terppilot.draw

import android.app.AppOpsManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Intent
import android.content.pm.ResolveInfo
import android.content.pm.ServiceInfo
import android.os.Process
import android.speech.RecognitionService
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R.string as S
import androidx.compose.material3.LocalContentColor
import androidx.compose.runtime.*
import com.onlyterp.terppilot.Terp
import com.onlyterp.terppilot.kit.Dressed
import com.onlyterp.terppilot.kit.tones
import com.onlyterp.terppilot.ui.*
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowSpeechRecognizer
import terp.core.History
import terp.core.Settings
import terp.core.Settings.BrainKind.*
import terp.core.Status
import terp.core.brains.AddressProvider

private val local = Settings.All(welcomed = true)
private val cloud = local.copy(brain = ANTHROPIC, pictures = true)
private val sample = listOf("My tea is decaf.", "I park on level 3.")

/** The page has to be true beside its list too: [before] sets up the phone for both, and [after] takes that away again. */
@Composable private fun Detail(page: Page, notifications: Boolean = true, before: Pages.() -> Unit = {}, after: Pages.() -> Unit = {}, draw: @Composable (Pages) -> Unit) {
    val app = Terp.here
    val scope = rememberCoroutineScope()
    val ui = remember {
        Pages(app, mutableStateOf(listOf(Place(page).toString())), scope).apply {
            microphone = Microphone.allowed(app)
            notices = notifications
            before()
        }
    }
    DisposableEffect(ui) { onDispose { ui.after() } }
    Dressed(app.look.all) {
        CompositionLocalProvider(LocalContentColor provides tones.ink) {
            PagesView(ui) { if (it.page == page) draw(ui) else SettingsPage(ui) }
        }
    }
}

/** A phone that turns speech into text, by itself and with Android's service. */
@Suppress("DEPRECATION")
internal val ears: Terp.() -> Unit = {
    ShadowSpeechRecognizer.setIsOnDeviceRecognitionAvailable(true)
    shadowOf(packageManager).setResolveInfosForIntent(Intent(RecognitionService.SERVICE_INTERFACE), listOf(ResolveInfo().apply {
        serviceInfo = ServiceInfo().apply { packageName = "com.example.speech"; name = "Main" }
    }))
}

/** Android's own switch for the microphone. */
private fun Pages.shut(on: Boolean) = shadowOf(app.getSystemService(AppOpsManager::class.java))
    .setMode(AppOpsManager.OPSTR_RECORD_AUDIO, Process.myUid(), app.packageName, if (on) AppOpsManager.MODE_IGNORED else AppOpsManager.MODE_ALLOWED)

@Composable private fun Kinds(vararg off: String) = Detail(Page.Permissions,
    before = { off.forEach { app.getSystemService(NotificationManager::class.java).createNotificationChannel(NotificationChannel(it, it, NotificationManager.IMPORTANCE_NONE)) } },
    after = { off.forEach(app.getSystemService(NotificationManager::class.java)::deleteNotificationChannel) }) {
    PermissionSheet(it, permissions(36, true, true, true, true, disabled = Notices.CHANNELS.filter { (id) -> id in off }.map { (_, name) -> name }.toSet()), it.privacy().pictures) { _, _ -> }
}

/** "Reading…" shows after a third of a second on the real clock. The clock of the pictures is another. */
@Composable internal fun Late() = LaunchedEffect(Unit) { repeat(2) { withFrameNanos { } }; Thread.sleep(400) }

@Composable private fun Restricted(step: GreyStep) {
    Detail(Page.Permissions) {
        PermissionSheet(it, permissions(36, it.access, false, it.microphone, it.notices), it.privacy().pictures, triedAccess = true, firstStep = step) { _, _ -> }
    }
}

internal val leavesScenes = listOf(
    Scene("LeavesLocal", Page.Leaves, fill = ears),
    Scene("LeavesClaude", Page.Leaves, fill = ears, settings = cloud.copy(pictures = false)),
    Scene("LeavesPictures", Page.Leaves, fill = ears, settings = cloud),
    Scene("LeavesAndroid", Page.Leaves, fill = ears, settings = local.copy(nearEars = false)),
    Scene("LeavesProvider", Page.Leaves, fill = ears, settings = local.copy(brain = ADDRESS, model = "example", address = AddressProvider.OPENROUTER.address)),
    Scene("LeavesRouterWait", Page.Leaves, fill = ears, connected = false, settings = local.copy(brain = ADDRESS, model = "example", address = AddressProvider.OPENROUTER.address, sees = true, pictures = true)),
    Scene("LeavesOpen", Page.Leaves, fill = ears, settings = local.copy(brain = ADDRESS, model = "example", address = "https://example.com/v1"), alone = { Detail(Page.Leaves) {
        PrivacySheet(it, it.privacy(), expanded = remember { mutableIntStateOf(S.leaves_requests) })
    } }),
    Scene("LeavesOpenAudio", Page.Leaves, fill = ears, settings = local.copy(nearEars = false, earsAddress = "https://example.com"), alone = { Detail(Page.Leaves) {
        PrivacySheet(it, it.privacy(), expanded = remember { mutableIntStateOf(S.leaves_voice) })
    } }),
    Scene("LeavesServers", Page.Leaves, fill = ears, settings = local.copy(brain = ADDRESS, model = "example", address = "http://192.168.1.20:8080/v1", sees = true, pictures = true,
        nearEars = false, earsAddress = "https://example.com/hear", voiceAddress = "https://example.com/talk")),
    Scene("LeavesThree", Page.Leaves, fill = ears, settings = cloud.copy(nearEars = false, earsAddress = "https://speech.example.com", voiceAddress = "https://voice.example.com")),
    Scene("LeavesWaitingAudio", Page.Leaves, fill = ears, connected = false, settings = cloud.copy(nearEars = false, earsAddress = "https://speech.example.com")),
    Scene("LeavesAudio", Page.Leaves, fill = ears, settings = local.copy(nearEars = false, earsAddress = "https://example.com", speaks = false)),
    Scene("LeavesSpeaking", Page.Leaves, fill = ears, settings = local.copy(voiceAddress = "https://example.com", historyDays = 0)),
    Scene("LeavesAsked", Page.Leaves, fill = ears, settings = local.copy(speaks = false, voiceAddress = "https://example.com")),
    Scene("LeavesLongServer", Page.Leaves, fill = ears, settings = local.copy(brain = ADDRESS, model = "example", sees = true, pictures = true,
        address = "https://language-models.living-room-computer.example.com:8443/openai/compatible/v1")),
    Scene("LeavesDisconnected", Page.Leaves, fill = ears, connected = false, microphone = false, settings = cloud),
    Scene("LeavesMuted", Page.Leaves, fill = ears, microphone = false, settings = local.copy(nearEars = false, earsAddress = "https://speech.example.com")),
    Scene("LeavesPhoneMuted", Page.Leaves, fill = ears, settings = local.copy(nearEars = false, earsAddress = "https://speech.example.com"), alone = {
        Detail(Page.Leaves, before = { shut(true) }, after = { shut(false) }) { LeavesPage(it) }
    }),
    Scene("LeavesMicAllowed", Page.Permissions, alone = { Detail(Page.Permissions, before = { shut(true) }, after = { shut(false) }) {
        PermissionSheet(it, permissions(36, true, true, true, true, muted = true), it.privacy().pictures) { _, _ -> }
    } }),
    Scene("LeavesKeyOnly", Page.Leaves, fill = ears, alone = { Detail(Page.Leaves) { PrivacySheet(it, it.privacy(), saved = true) } }),
    Scene("LeavesNoKey", Page.Leaves, settings = local.copy(brain = ADDRESS, model = "example", address = AddressProvider.OPENAI.address, sees = true, pictures = true), fill = { ears(); noKey() }),
    Scene("LeavesSavedAddress", Page.Leaves, fill = ears, settings = local.copy(address = "https://example.com/v1")),
    Scene("LeavesOlder", Page.Leaves, fill = ears, alone = { Detail(Page.Leaves) { PrivacySheet(it, privacyLines(local, true, true, 30)) } }),
    Scene("LeavesTyping", Page.Permissions, microphone = false, alone = {
        Detail(Page.Permissions, before = { requests.edit().putBoolean(PREFERS, true).commit() }, after = { requests.edit().remove(PREFERS).commit() }) { PermissionsPage(it) }
    }),
    Scene("LeavesPermissions", Page.Permissions, microphone = false),
    Scene("LeavesOptional", Page.Permissions, alone = { Detail(Page.Permissions) {
        PermissionSheet(it, permissions(36, true, true, true, true), it.privacy().pictures) { _, _ -> }
    } }),
    Scene("LeavesGranted", Page.Permissions, settings = cloud),
    Scene("LeavesMissing", Page.Permissions, connected = false, microphone = false),
    Scene("LeavesBlocked", Page.Permissions, connected = false, microphone = false, alone = { Detail(Page.Permissions, notifications = false) {
        PermissionSheet(it, permissions(36, false, true, false, false, micBlocked = true, noticesBlocked = true), it.privacy().pictures) { _, _ -> }
    } }),
    Scene("LeavesOneOff", Page.Permissions, alone = { Kinds(Notices.QUESTIONS) }),
    Scene("LeavesTwoOff", Page.Permissions, alone = { Kinds(Notices.MICROPHONE, Notices.WORK) }),
    Scene("LeavesRestricted", Page.Permissions, connected = false, alone = { Restricted(GreyStep.Message) }),
    Scene("LeavesAllow", Page.Permissions, connected = false, alone = { Restricted(GreyStep.Allow) }),
    Scene("LeavesEnable", Page.Permissions, connected = false, alone = { Restricted(GreyStep.Enable) }),
    Scene("LeavesOlderPermissions", Page.Permissions, alone = { Detail(Page.Permissions, notifications = false) {
        PermissionSheet(it, permissions(30, true, true, true, false, brightness = true, quiet = true), privacyLines(local, true, true, 30).pictures) { _, _ -> }
    } }),
    Scene("LeavesStorage", Page.Storage),
    Scene("LeavesStorageSome", Page.Storage, fill = { history.add(History.Entry(System.currentTimeMillis(), "Open the calculator", Status.DONE, "Done.", emptyList())) }),
    Scene("LeavesNoHistory", Page.Storage, fill = { store.write("history", "broken") }, alone = { Detail(Page.Storage) { Sheet(it, it.app.getString(com.onlyterp.terppilot.R.string.leaves_storage)) { HistoryTrouble(it, false, {}) {} } } }),
    Scene("LeavesOff", Page.Storage, settings = local.copy(historyDays = 0)),
    Scene("LeavesShorter", Page.Storage, alone = { Detail(Page.Storage) { Sheet(it, it.app.getString(com.onlyterp.terppilot.R.string.leaves_storage)) {
        HistoryQuestion(Shorter(30, 7, 12), {}, {})
    } } }),
    Scene("LeavesMemory", Page.Memory, settings = cloud, fill = { sample.forEach(notes::add) }),
    Scene("LeavesMemoryOff", Page.Memory, settings = cloud.copy(historyDays = 0), fill = { sample.forEach(notes::add) }),
    Scene("LeavesEmpty", Page.Memory),
    Scene("LeavesEmptyBrain", Page.Memory, settings = cloud),
    Scene("LeavesEmptyOffline", Page.Memory, settings = cloud, connected = false),
    Scene("LeavesLong", Page.Memory, fill = { notes.add("السيارة في الطابق 3."); notes.add("Donaudampfschifffahrtsgesellschaftskapitän"); notes.add("I meet Priya, Tom and Mia for tea on the first Friday of every month.") }),
    Scene("LeavesDamaged", Page.Memory, fill = { store.write("notes", "broken") }),
    Scene("LeavesUnreadable", Page.Memory, fill = { store.write("notes", "broken") }, alone = { Detail(Page.Memory) { MemorySheet(it, SavedNotes.Failed, false, {}, {}, {}) } }),
    Scene("LeavesLoading", Page.Memory, fill = { sample.forEach(notes::add) }, alone = { Detail(Page.Memory) { Late(); MemorySheet(it, SavedNotes.Loading, false, {}, {}, {}) } }),
    Scene("LeavesForget", Page.Memory, fill = { sample.forEach(notes::add) }, alone = { Detail(Page.Memory) { MemorySheet(it, SavedNotes.Ready(sample), true, {}, {}, {}) } }),
    Scene("LeavesReplace", Page.Memory, fill = { store.write("notes", "broken") }, alone = { Detail(Page.Memory) { MemorySheet(it, SavedNotes.Damaged, true, {}, {}, {}) } })
)
