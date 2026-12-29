package com.onlyterp.terppilot.ui

import android.Manifest.permission.POST_NOTIFICATIONS
import android.Manifest.permission.RECORD_AUDIO
import android.app.Activity
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.RequestPermission
import androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.semantics.*
import androidx.compose.ui.res.stringResource as words
import androidx.compose.ui.unit.dp
import androidx.core.content.edit
import com.onlyterp.terppilot.R.drawable as D
import com.onlyterp.terppilot.Microphone
import com.onlyterp.terppilot.Notices
import com.onlyterp.terppilot.R.string as S
import com.onlyterp.terppilot.hands.enabled
import com.onlyterp.terppilot.kit.*

internal enum class Grant(val title: Int, val id: String) {
    Access(S.leaves_access, "permissions.service"), Mic(S.leaves_microphone, "permissions.microphone"), Notices(S.leaves_notifications, "permissions.notifications"),
    Brightness(S.leaves_brightness, "permissions.brightness"), Quiet(S.leaves_quiet, "permissions.quiet")
}

internal enum class Route { Accessibility, AskMic, AskNotifications, App, Privacy, Notifications, Channel, Brightness, Quiet }

/** [channel] is the name of a disabled notification kind when some are still on. */
internal data class PermissionRow(val grant: Grant, val route: Route? = null, val state: Int = S.leaves_on, val hint: Int? = null, val channel: Int = 0) {
    val optional get() = grant == Grant.Brightness || grant == Grant.Quiet
    fun showHelp(api: Int, tried: Boolean) = tried && api >= 33 && grant == Grant.Access && state == S.leaves_off
    val button get() = when {
        optional -> S.leaves_open_android
        route == Route.App -> S.leaves_app_settings
        state == S.leaves_unconnected -> S.leaves_open_access
        else -> S.leaves_turn_on
    }
    /** Only Android can take back what is on. */
    val back get() = when (grant) { Grant.Access -> Route.Accessibility; Grant.Mic -> if (state == S.settings_blocked) Route.Privacy else Route.App; else -> Route.Notifications }
    val listening get() = channel == S.notice_channel_microphone
    @Composable fun now() = if (channel == 0 || listening) words(state) else words(S.leaves_permission_action, words(channel), words(state))
}

internal fun permissions(api: Int, connected: Boolean, enabled: Boolean, mic: Boolean, notices: Boolean,
    micBlocked: Boolean = false, noticesBlocked: Boolean = false, disabled: Set<Int> = emptySet(),
    brightness: Boolean = false, quiet: Boolean = false, muted: Boolean = false) = buildList {
    add(when {
        connected -> PermissionRow(Grant.Access)
        enabled -> PermissionRow(Grant.Access, Route.Accessibility, S.leaves_unconnected)
        else -> PermissionRow(Grant.Access, Route.Accessibility, S.leaves_off, S.leaves_need_access)
    })
    add(when {
        !mic -> PermissionRow(Grant.Mic, if (micBlocked) Route.App else Route.AskMic, S.leaves_off, S.leaves_can_type)
        muted -> PermissionRow(Grant.Mic, state = S.settings_blocked)
        else -> PermissionRow(Grant.Mic)
    })
    when {
        !notices || disabled.size == Notices.CHANNELS.size -> {
            val route = when {
                notices || api < 33 -> Route.Notifications
                noticesBlocked -> Route.App
                else -> Route.AskNotifications
            }
            add(PermissionRow(Grant.Notices, route, S.leaves_off, S.leaves_notice_hint))
        }
        disabled.isEmpty() -> add(PermissionRow(Grant.Notices, state = S.leaves_listening))
        else -> for ((_, channel) in Notices.CHANNELS) if (channel in disabled) {
            add(PermissionRow(Grant.Notices, Route.Channel, S.leaves_off, channel = channel))
        }
    }
    add(if (brightness) PermissionRow(Grant.Brightness, Route.Brightness) else PermissionRow(Grant.Brightness, Route.Brightness, S.leaves_brightness_off))
    add(if (quiet) PermissionRow(Grant.Quiet, Route.Quiet) else PermissionRow(Grant.Quiet, Route.Quiet, S.leaves_quiet_off))
}.sortedBy { it.route == null }

/** Whether somebody switched off this kind of notification by itself. */
internal fun NotificationManager.off(kind: String) = getNotificationChannel(kind)?.importance == NotificationManager.IMPORTANCE_NONE
private fun NotificationManager.disabled() = Notices.CHANNELS.filter { off(it.first) }.map { it.second }.toSet()
/** Android's page for exactly this kind. */
internal fun Context.kind(kind: String) = Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName).putExtra(Settings.EXTRA_CHANNEL_ID, kind)

@Composable internal fun Pages.permissionRows(activity: Activity): List<PermissionRow> {
    val manager = activity.getSystemService(NotificationManager::class.java)
    val api = Build.VERSION.SDK_INT
    val asked = requests
    fun blocked(permission: String) = asked.getBoolean(permission, false) && !activity.shouldShowRequestPermissionRationale(permission)
    val muted = muted()
    return remember(activity, refresh, decided, access, microphone, notices, muted) {
        permissions(api, access, !access && activity.enabled(), microphone, notices, blocked(RECORD_AUDIO),
            Build.VERSION.SDK_INT >= 33 && (blocked(POST_NOTIFICATIONS) || activity.checkSelfPermission(POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED),
            manager.disabled(),
            Settings.System.canWrite(activity), manager.isNotificationPolicyAccessGranted, muted)
    }
}

@Composable internal fun PermissionsPage(ui: Pages) {
    val activity = LocalActivity.current ?: return
    val rows = ui.permissionRows(activity)
    val api = Build.VERSION.SDK_INT
    val manager = activity.getSystemService(NotificationManager::class.java)
    val asked = ui.requests
    var triedAccess by rememberSaveable { mutableStateOf(false) }
    var pending by rememberSaveable { mutableStateOf<String?>(null) }
    val problem = words(S.leaves_cannot_open)
    val request = rememberLauncherForActivityResult(RequestPermission()) { granted ->
        val permission = pending
        pending = null
        if (permission != null) asked.edit {
            putBoolean(permission, !granted)
            if (permission == RECORD_AUDIO && granted) putBoolean(PREFERS, false)
        }
        ui.microphone = Microphone.allowed(activity)
        ui.notices = manager.areNotificationsEnabled()
        ui.refresh++
    }
    val accessibility = rememberLauncherForActivityResult(StartActivityForResult()) {
        triedAccess = true
        ui.refresh++
    }
    val app = remember(activity) { Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", activity.packageName, null)) }
    PermissionSheet(ui, rows, ui.privacy().pictures, triedAccess, api) { route, kind ->
        try {
            when (route) {
                Route.AskMic, Route.AskNotifications -> {
                    val permission = if (route == Route.AskMic) RECORD_AUDIO else if (Build.VERSION.SDK_INT >= 33) POST_NOTIFICATIONS else return@PermissionSheet
                    pending = permission
                    ui.aside()
                    request.launch(permission)
                }
                Route.Brightness -> activity.startActivity(Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS, Uri.fromParts("package", activity.packageName, null)))
                Route.Quiet -> activity.startActivity(Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS))
                Route.Accessibility -> accessibility.launch(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                Route.App -> activity.startActivity(app)
                // The switch for all apps is there. The page about TerpPilot would only say that the microphone is allowed.
                Route.Privacy -> try { activity.startActivity(Intent(Settings.ACTION_PRIVACY_SETTINGS)) } catch (_: RuntimeException) { activity.startActivity(app) }
                Route.Notifications -> activity.startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, activity.packageName))
                Route.Channel -> activity.startActivity(activity.kind(requireNotNull(kind)))
            }
        } catch (_: RuntimeException) {
            pending = null
            ui.show(problem, failed = true)
        }
    }
}

@Composable internal fun PermissionSheet(ui: Pages, rows: List<PermissionRow>, pictures: Int,
    triedAccess: Boolean = false, api: Int = Build.VERSION.SDK_INT, firstStep: GreyStep = GreyStep.Message, launch: (Route, String?) -> Unit) = Sheet(ui, words(S.leaves_permissions)) {
    fun open(route: Route) = launch(route, null)
    Body(words(S.leaves_allows), Modifier.found(ui, "permissions.access"))
    var returning by rememberSaveable { mutableStateOf<Grant?>(null) }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        val typing = ui.prefersTyping()
        for (row in rows) if (!row.optional && row.route != null && row.route != Route.Channel) key(row.grant) {
            if (typing && row.grant == Grant.Mic) Card(Modifier.found(ui, row.grant.id)) {
                val title = words(row.grant.title)
                Column(Modifier.semantics(mergeDescendants = true) {}) {
                    Text(title, style = Type.row, color = tones.ink)
                    Body(words(S.leaves_typing))
                }
                val button = words(row.button)
                val description = words(S.leaves_permission_action, button, title)
                Press(button, modifier = Modifier.fillMaxWidth().semantics { contentDescription = description }, high = 48.dp) {
                    returning = row.grant
                    open(row.route)
                }
            } else Missing(ui, row) { returning = row.grant; open(row.route) }
            if (row.showHelp(api, triedAccess)) RestrictedHelp(firstStep, ::open)
        }
        val on = rows.filter { !it.optional && it.route == null }
        if (on.isNotEmpty()) Rows(*on.map<PermissionRow, @Composable () -> Unit> { row -> {
            val focus = landing()
            LaunchedEffect(row.grant, returning) {
                if (returning == row.grant) { focus.take(); returning = null }
            }
            val title = words(row.grant.title)
            val state = words(row.state)
            val shut = row.state == S.settings_blocked
            @Composable fun Status() {
                if (shut) Sign(D.s_mic_off, tones.ask)
                else Sign(D.s_check, tones.green, modifier = Modifier.border(2.dp, tones.green, androidx.compose.foundation.shape.CircleShape).padding(3.dp), size = 18.dp)
            }
            BoxWithConstraints(Modifier.fillMaxWidth().found(ui, row.grant.id).then(focus.here).keyFrame().clickable(onClickLabel = words(S.leaves_open_android), role = Role.Button) {
                returning = row.grant
                open(row.back)
            }.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }.heightIn(min = 72.dp).padding(horizontal = 16.dp, vertical = 12.dp)) {
                val arrow = roomy || large || shut || maxOf(longest(title, Type.row), longest(state, Type.body) + 44.dp) + 41.dp <= maxWidth
                Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(16.dp), besideFirst(Type.row)) {
                    if (roomy) Status()
                    Opening(title, arrow, gap = 0.dp) {
                        if (shut && roomy) Body(words(S.leaves_mic_shut), color = tones.ask)
                        if (roomy) BoxWithConstraints { Body(facts(state)) } else Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            FirstLine(Type.body) { Status() }
                            Column { if (shut) Body(words(S.leaves_mic_shut), color = tones.ask); BoxWithConstraints { Body(facts(state)) } }
                        }
                        if (row.grant == Grant.Mic && !shut) Body(words(S.leaves_mic_how))
                    }
                }
            }
        } }.toTypedArray(), signs = roomy)
    }
    // Under its own heading, and last: what follows a heading reads as part of it.
    val disabled = rows.filter { it.route == Route.Channel }
    if (disabled.isNotEmpty()) Column(Modifier.found(ui, Grant.Notices.id), Arrangement.spacedBy(8.dp)) {
        Group(words(S.leaves_notifications))
        Rows(*Notices.CHANNELS.map<Pair<String, Int>, @Composable () -> Unit> { (id, name) -> {
            val title = when (id) {
                Notices.MICROPHONE -> S.notice_listening
                Notices.WORK -> S.notice_working
                else -> name
            }
            val off = disabled.any { it.channel == name }
            Line(words(title), words(if (off) S.leaves_off else S.leaves_on), care = off, does = words(S.leaves_open_android),
                modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite }) { launch(Route.Channel, id) }
        } }.toTypedArray(), signs = false)
    }
    Group(words(S.leaves_optional))
    Rows(*rows.filter { it.optional }.map<PermissionRow, @Composable () -> Unit> { row -> {
        val title = words(row.grant.title)
        val focus = remember(row.grant) { FocusRequester() }
        LaunchedEffect(row.grant, returning) {
            if (returning == row.grant && row.state == S.leaves_on) { focus.requestFocus(); returning = null }
        }
        Column(Modifier.fillMaxWidth().found(ui, row.grant.id).padding(horizontal = 16.dp, vertical = 12.dp), Arrangement.spacedBy(8.dp)) {
            Column(Modifier.focusRequester(focus).keyFrame().focusable().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                Text(title, style = Type.row, color = tones.ink)
                BoxWithConstraints { Body(facts(words(row.state))) }
            }
            row.route?.let { route ->
                val button = words(row.button)
                val description = words(S.leaves_permission_action, button, title)
                Press(button, modifier = Modifier.fillMaxWidth().semantics { contentDescription = description }, high = 48.dp) {
                    returning = row.grant
                    open(route)
                }
            }
        }
    } }.toTypedArray(), signs = false)
    Group(words(S.leaves_switches))
    Rows({ Line(words(S.leaves_pictures), words(pictures), D.s_picture, modifier = Modifier.found(ui, "permissions.pictures")) { ui.open(Page.Thinking) } })
}

internal enum class GreyStep(val title: Int) {
    Message(S.leaves_grey_first), Allow(S.leaves_grey_second), Enable(S.leaves_grey_third)
}

@Composable private fun RestrictedHelp(firstStep: GreyStep, open: (Route) -> Unit) {
    // A return from Android settings says nothing about which option the person saw.
    var step by rememberSaveable { mutableStateOf(firstStep) }
    val focus = remember { FocusRequester() }
    var moved by remember { mutableStateOf(false) }
    fun go(next: GreyStep) {
        moved = true
        step = next
    }
    LaunchedEffect(step) { if (moved) focus.requestFocus() }
    Notice(words(S.leaves_restricted), words(S.leaves_restricted_help), more = {
        Text(words(step.title), Modifier.focusRequester(focus).keyFrame().focusable().semantics {
            heading()
            liveRegion = LiveRegionMode.Polite
        }, style = Type.group, color = tones.ink)
        when (step) {
            GreyStep.Message -> {
                Body(words(S.leaves_grey_message))
                Press(words(S.leaves_open_access)) { open(Route.Accessibility) }
                Press(words(S.leaves_saw_message), Kind.PLAIN) { go(GreyStep.Allow) }
            }
            GreyStep.Allow -> {
                Body(words(S.leaves_grey_pin))
                Body(words(S.leaves_grey_dots))
                Press(words(S.leaves_app_info)) { open(Route.App) }
                Press(words(S.leaves_allowed), Kind.PLAIN) { go(GreyStep.Enable) }
                Press(words(S.leaves_no_dots), Kind.PLAIN) { go(GreyStep.Message) }
            }
            GreyStep.Enable -> {
                Press(words(S.leaves_open_access)) { open(Route.Accessibility) }
                Press(words(S.leaves_still_grey), Kind.PLAIN) { go(GreyStep.Message) }
            }
        }
    })
}

@Composable private fun Missing(ui: Pages, row: PermissionRow, click: () -> Unit) {
    val t = tones
    val title = words(row.grant.title)
    val button = words(row.button)
    val description = words(S.leaves_permission_action, button, title)
    Column(Modifier.fillMaxWidth().found(ui, row.grant.id).background(t.askFill, cardShape)
        .border(if (t.strong) 2.dp else 1.dp, t.ask, cardShape).padding(16.dp), Arrangement.spacedBy(12.dp)) {
        // In large text the sign stands before "Off", so that the name has the whole width.
        val sign = if (row.grant == Grant.Mic) D.s_mic_off else D.s_warn
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            if (!large) FirstLine(Type.group) { Sign(sign, t.ask) }
            Column(Modifier.weight(1f).semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                Text(title, color = t.ink, style = Type.group)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (large) FirstLine(Type.button) { Sign(sign, t.ask) }
                    Text(row.now(), color = t.ask, style = Type.button)
                }
                row.hint?.let { Text(words(it), color = t.second, style = Type.body) }
            }
        }
        Press(button, modifier = Modifier.fillMaxWidth().semantics { contentDescription = description }, high = 48.dp, click = click)
    }
}
