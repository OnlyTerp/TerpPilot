package com.onlyterp.terppilot.services

import android.content.Context
import com.onlyterp.terppilot.R
import java.text.NumberFormat
import terp.core.Line
import terp.core.json

/** The phone's English answers also go into model prompts. Android formats only the copy for the person. */
internal enum class PhoneText(val id: Int, override val english: String, override val kinds: String = "") : Line.Template {
    // Files
    READ_FAILED(R.string.phone_read_failed, "I could not read what was saved on this phone."),
    SAVE_FAILED(R.string.phone_save_failed, "I could not save that. Check the free space on your phone."),
    REMOVE_FAILED(R.string.phone_remove_failed, "I could not remove that from this phone."),
    SAVE_KEY_FAILED(R.string.phone_save_key_failed, "I could not save the key. Please enter it again."),

    // Touch
    GESTURE_UNAVAILABLE(R.string.phone_gesture_unavailable, "I cannot make that gesture now."),
    BUBBLE_BLOCKS(R.string.phone_bubble_blocks, "The bubble is in the way."),
    SPOT_COVERED(R.string.phone_spot_covered, "That spot is covered or outside the window."),
    TOUCH_FAILED(R.string.phone_touch_failed, "I could not touch that spot."),
    TOUCH_UNSURE(R.string.phone_touch_unsure, "I could not tell whether that touch worked."),

    // Glass
    WINDOW_GONE(R.string.phone_window_gone, "That window is no longer in front."),
    CONTROL_CHANGED(R.string.phone_control_changed, "That control changed. Look again first."),
    OWN_SETTINGS(R.string.phone_own_settings, "I cannot use my own settings. Open another app first."),
    WAIT_FOR_PHONE(R.string.phone_wait_for_phone, "I need to wait for the phone to respond."),
    CHECK_WHOLE_WINDOW(R.string.phone_check_whole_window, "I could not check the whole window."),
    CHECK_WINDOW(R.string.phone_check_window, "I could not check the window."),
    WINDOW_CHANGED(R.string.phone_window_changed, "The window changed. Look again first."),
    CONTROL_GONE(R.string.phone_control_gone, "That control is no longer available."),
    PASSWORD_FIELDS(R.string.phone_password_fields, "I cannot use password fields."),
    ACTION_UNSURE(R.string.phone_action_unsure, "I could not tell whether that worked."),
    PRESS_CHANGED(R.string.phone_press_changed, "The screen changed during the press. I did not try again."),
    NOT_BUTTON(R.string.phone_not_button, "That is not a button."),
    BUTTON_BLOCKED(R.string.phone_button_blocked, "Something is in the way of that button."),
    SWITCH_DIRECTION(R.string.phone_switch_direction, "Tell me whether to switch it on or off."),
    SWITCH_UNSURE(R.string.phone_switch_unsure, "I could not check that switch."),
    NO_TEXT(R.string.phone_no_text, "I cannot put text there."),
    TAP_BOX(R.string.phone_tap_box, "Tap the text box first."),
    CURSOR_MISSING(R.string.phone_cursor_missing, "I could not find the cursor."),
    WRITE_DENIED(R.string.phone_write_denied, "That box would not let me write there."),
    NO_ENTER(R.string.phone_no_enter, "There is no Enter key for that box."),
    ENTER_UNSURE(R.string.phone_enter_unsure, "I could not check the Enter key."),
    KEY_DENIED(R.string.phone_key_denied, "The phone did not accept that key."),
    KEYBOARD_UNSURE(R.string.phone_keyboard_unsure, "I could not check whether the keyboard closed."),
    LIST_MISSING(R.string.phone_list_missing, "I could not find a list to scroll."),
    LIST_LOST(R.string.phone_list_lost, "I lost sight of that list."),
    SCROLL_DIRECTION(R.string.phone_scroll_direction, "The list cannot scroll that way."),
    SCROLL_DENIED(R.string.phone_scroll_denied, "The list would not scroll."),
    LIST_END_UNSURE(R.string.phone_list_end_unsure, "I scrolled, but I could not check the end of the list."),
    OWN_WINDOW(R.string.phone_own_window, "I cannot touch my own window."),
    CHECK_SPOT(R.string.phone_check_spot, "I cannot check that spot."),
    PAGE_CHANGED(R.string.phone_page_changed, "The page changed. Look again first."),
    CHECK_WEB_PAGE(R.string.phone_check_web_page, "I cannot check which web page is open here."),
    SHOW_ADDRESS(R.string.phone_show_address, "I cannot check which page is open. Show the address bar first."),
    CHECK_ADDRESS(R.string.phone_check_address, "I cannot check this web address."),

    // Apps
    APP_MISSING(R.string.phone_app_missing, "I could not find %1\$s on this phone.", "s"),
    SEARCH_UNKNOWN(R.string.phone_search_unknown, "I did not understand that search."),
    DIFFERENT_SEARCH(R.string.phone_different_search, "Please give me a different search."),
    APP_UNKNOWN(R.string.phone_app_unknown, "I could not match that app."),
    MUSIC_UNSURE(R.string.phone_music_unsure, "I asked the music app to play that. I cannot check what is playing."),
    OPEN_CLOCK_FAILED(R.string.phone_open_clock_failed, "I could not open Clock."),
    UNKNOWN_APP_COMMAND(R.string.phone_unknown_app_command, "I do not know that app command."),
    SEARCH_OPEN(R.string.phone_search_open, "%1\$s is open. Check the results there.", "s"),
    CAMERA_OPEN(R.string.phone_camera_open, "The camera is open. Use the shutter when you are ready."),
    EMAIL_OPEN(R.string.phone_email_open, "The email app is open. Check the draft. I did not send anything."),
    CONTACTS_OPEN(R.string.phone_contacts_open, "Contacts is open. Check the details before saving."),
    CLOCK_OPEN(R.string.phone_clock_open, "Clock is open."),
    STOPWATCH_OPEN(R.string.phone_stopwatch_open, "Clock is open. Choose Stopwatch there."),

    // Controls
    READ_BATTERY(R.string.phone_read_battery, "I cannot read the battery level."),
    LOCK_FAILED(R.string.phone_lock_failed, "I could not lock the screen."),
    LOCK_UNSURE(R.string.phone_lock_unsure, "I cannot tell whether the screen locked."),
    UNKNOWN_COMMAND(R.string.phone_unknown_command, "I do not know that phone command."),
    NO_RESTORE(R.string.phone_no_restore, "There is no setting to restore."),
    SETTING_CHANGED(R.string.phone_setting_changed, "The setting changed, so I left it alone."),
    READ_VOLUME(R.string.phone_read_volume, "I cannot read the media volume."),
    FIXED_VOLUME(R.string.phone_fixed_volume, "This device has no adjustable media volume."),
    MUTE_UNSURE(R.string.phone_mute_unsure, "I could not confirm whether media is muted."),
    VOLUME_CHANGED(R.string.phone_volume_changed, "The volume changed, so I left it alone."),
    RESTORE_VOLUME_UNSURE(R.string.phone_restore_volume_unsure, "I could not confirm the old volume."),
    TRACK_UNSURE(R.string.phone_track_unsure, "I asked the player to change tracks. I cannot check the track."),
    PLAYBACK_UNSURE(R.string.phone_playback_unsure, "I could not confirm whether playback changed."),
    READ_BRIGHTNESS(R.string.phone_read_brightness, "I cannot read the brightness setting."),
    BRIGHTNESS_FAILED(R.string.phone_brightness_failed, "I could not change the brightness."),
    ADAPTIVE_FAILED(R.string.phone_adaptive_failed, "I could not change adaptive brightness."),
    LEVEL_RANGE(R.string.phone_level_range, "Choose a level from %1\$d to %2\$d.", "dd"),
    READ_DND(R.string.phone_read_dnd, "I cannot read Do Not Disturb."),
    ALLOW_DND(R.string.phone_allow_dnd, "In Settings, allow Do Not Disturb access for TerpPilot, then ask again."),
    READ_RINGER(R.string.phone_read_ringer, "I cannot read the ringer mode."),
    BATTERY(R.string.phone_battery, "Battery is at %1\$s.", "s"),
    CHARGING(R.string.phone_charging, "Battery is at %1\$s. It is charging.", "s"),
    FLASH_ON(R.string.phone_flash_on, "The flashlight is on."),
    FLASH_OFF(R.string.phone_flash_off, "The flashlight is off."),
    LOCKED(R.string.phone_locked, "The screen is locked."),
    RESTORED(R.string.phone_restored, "I restored the previous setting."),
    MUTED(R.string.phone_muted, "Media is muted."),
    VOLUME(R.string.phone_volume, "Media volume is %1\$s.", "s"),
    ALREADY_PLAYING(R.string.phone_already_playing, "Audio is already playing."),
    NO_MEDIA(R.string.phone_no_media, "No media is playing."),
    PLAYING(R.string.phone_playing, "Audio is playing."),
    STOPPED(R.string.phone_stopped, "Audio has stopped."),
    ALLOW_SETTINGS(R.string.phone_allow_settings, "In Settings, turn on Allow modifying system settings for TerpPilot, then ask again."),
    BRIGHTNESS(R.string.phone_brightness, "Brightness is %1\$s.", "s"),
    ADAPTIVE_OFF(R.string.phone_adaptive_off, "Brightness is %1\$s. Adaptive brightness is off.", "s"),
    DND_ON(R.string.phone_dnd_on, "Do Not Disturb is on."),
    DND_OFF(R.string.phone_dnd_off, "Do Not Disturb is off."),
    VIBRATE(R.string.phone_vibrate, "The phone is on vibrate."),
    SILENT(R.string.phone_silent, "The phone is on silent."),
    RING(R.string.phone_ring, "The ringer is on."),
    VOLUME_UNSURE(R.string.phone_volume_unsure, "I could not confirm the change to volume."),
    BRIGHTNESS_UNSURE(R.string.phone_brightness_unsure, "I could not confirm the change to brightness."),
    DND_UNSURE(R.string.phone_dnd_unsure, "I could not confirm the change to Do Not Disturb."),
    RINGER_UNSURE(R.string.phone_ringer_unsure, "I could not confirm the change to ringer mode."),

    // FormChecks
    OPEN_FAILED(R.string.phone_open_failed, "I could not open %1\$s on this phone.", "s"),
    DEFAULT_APP(R.string.phone_default_app, "Choose a default app for %1\$s first.", "s"),
    CLOCK_OPTIONS(R.string.phone_clock_options, "I cannot set those options. Please choose them in Clock."),
    OPEN_MUSIC(R.string.phone_open_music, "I could not open a music app on this phone."),
    DEFAULT_MUSIC(R.string.phone_default_music, "Choose a default music app first."),
    OPEN_CAMERA(R.string.phone_open_camera, "I could not open the camera on this phone."),
    DEFAULT_CAMERA(R.string.phone_default_camera, "Choose a default camera app first."),
    OPEN_EMAIL(R.string.phone_open_email, "I could not open an email app on this phone."),
    DEFAULT_EMAIL(R.string.phone_default_email, "Choose a default email app first."),
    OPEN_DIALLER(R.string.phone_open_dialler, "I could not open the dialler on this phone."),
    DEFAULT_DIALLER(R.string.phone_default_dialler, "Choose a default phone app first."),
    OPEN_TIMERS(R.string.phone_open_timers, "I could not open the timers in Clock on this phone."),
    DEFAULT_TIMERS(R.string.phone_default_timers, "Choose a default clock app for timers first."),

    // PhoneServices
    UNLOCK_ACCESS(R.string.phone_unlock_access, "Unlock the phone and turn on TerpPilot in Accessibility first."),
    ROUTINE_UNSURE(R.string.phone_routine_unsure, "I could not check the saved routine."),
    DENIED(R.string.phone_denied, "Android did not allow that here."),
    ACTION_UNKNOWN(R.string.phone_action_unknown, "I could not check what happened on this phone."),
    NOTE_MISSING(R.string.phone_note_missing, "I could not find that note."),
    NOTES_UNSURE(R.string.phone_notes_unsure, "I could not check the saved notes."),
    PRIVATE_MISSING(R.string.phone_private_missing, "I could not find that exact name on your private list."),
    PRIVATE_UNSURE(R.string.phone_private_unsure, "I could not check the private list."),
    NAME_APP_SITE(R.string.phone_name_app_site, "Please name the app or site."),
    NAME_SITE(R.string.phone_name_site, "Please name the site."),
    FIELD_REQUIRED(R.string.phone_field_required, "I need a value for %1\$s.", "s"),
    ROUTINE_SAVED(R.string.phone_routine_saved, "I saved the routine."),
    REMEMBERED(R.string.phone_remembered, "I will remember that."),
    FORGOTTEN(R.string.phone_forgotten, "I forgot that note."),
    PRIVATE_ENTRY(R.string.phone_private_entry, "Private entry"),
    PRIVATE_EMPTY(R.string.phone_private_empty, "I stay out of the password managers and authenticators I know."),
    PRIVATE_LIST(R.string.phone_private_list, "I stay out of the password managers and authenticators I know. You also chose %1\$s.", "s"),
    PRIVATE_REMOVED(R.string.phone_private_removed, "I removed that name from your private list."),
    PRIVATE_ADDED(R.string.phone_private_added, "I added that to your private list."),
    SETTINGS_OPEN(R.string.phone_settings_open, "Settings is open."),
    SETTINGS_PAGE_OPEN(R.string.phone_settings_page_open, "“%1\$s” is open in Settings.", "s"),
    MAPS_OPEN(R.string.phone_maps_open, "Maps is open. Check the route there."),
    DIALLER_OPEN(R.string.phone_dialler_open, "The dialler is open. I did not call."),
    MESSAGES_OPEN(R.string.phone_messages_open, "Messages is open. Check the draft. I did not send anything."),
    CALENDAR_OPEN(R.string.phone_calendar_open, "Calendar is open. Check the details before saving."),
    NEXT_ALARM(R.string.phone_next_alarm, "The next alarm is at %1\$s.", "s"),
    ALARM_DAYS(R.string.phone_alarm_days, "The next alarm is at %1\$s. Check its days in Clock: %2\$s.", "ss"),
    ALARM_WHEN(R.string.phone_alarm_when, "The next alarm is set for %1\$s.", "s"),
    ALARM_CHECK(R.string.phone_alarm_check, "I cannot see a next alarm. Check Alarms in Clock."),
    BLUETOOTH_ON(R.string.phone_bluetooth_on, "Bluetooth is on."),
    BLUETOOTH_OFF(R.string.phone_bluetooth_off, "Bluetooth is off."),
    BLUETOOTH_CHECK(R.string.phone_bluetooth_check, "I cannot check Bluetooth here. Look for Bluetooth in Quick Settings."),
    TIMER_CHECK(R.string.phone_timer_check, "I cannot read the time left. Check Timers in Clock."),

    // Pictures
    FLASH_MISSING(R.string.phone_flash_missing, "I could not find a flashlight on this phone."),
    FLASH_CHANGED(R.string.phone_flash_changed, "The flashlight changed, so I left it alone."),
    FLASH_BUSY(R.string.phone_flash_busy, "The flashlight is unavailable. Close the camera and try again."),
    FLASH_UNSURE(R.string.phone_flash_unsure, "I could not check the flashlight."),
    SCREENSHOT_FAILED(R.string.phone_screenshot_failed, "I could not save the screenshot."),
    SCREENSHOT_SPACE(R.string.phone_screenshot_space, "I could not save the screenshot. Check your free space."),
    SCREENSHOT_SAVED(R.string.phone_screenshot_saved, "I saved the screenshot in Pictures, under Screenshots."),
    // Terp
    SETTINGS_CHANGED(R.string.phone_settings_changed, "Settings changed. Please ask again."),
    NEED_SERVER(R.string.phone_need_server, "Enter a server address in Settings first."),

    // Hands
    LOCKED_WAIT(R.string.phone_locked_wait, "The phone locked while I was waiting."),
    OPEN_UNSURE(R.string.phone_open_unsure, "I could not tell whether it opened."),
    NEED_ACCESS(R.string.phone_need_access, "Turn on TerpPilot in Accessibility first."),
    APP_NOT_FOUND(R.string.phone_app_not_found, "I could not find that app on this phone."),
    APP_OPEN_FAILED(R.string.phone_app_open_failed, "I could not open that app."),
    WEB_BLOCKED(R.string.phone_web_blocked, "I cannot open that web address."),
    WEB_SCHEME(R.string.phone_web_scheme, "I need a web address that starts with https:// or http://."),
    NEED_BROWSER(R.string.phone_need_browser, "Choose a browser first."),
    OPEN_UNAVAILABLE(R.string.phone_open_unavailable, "I could not open that on this phone."),
    APP_LEFT(R.string.phone_app_left, "The app did not stay in front."),
    PLAY_SERVICES(R.string.phone_play_services, "Google Play services opened instead."),
    NEED_PERMISSIONS(R.string.phone_need_permissions, "Android needs you to check permissions first."),
    BROWSER_UNSURE(R.string.phone_browser_unsure, "I could not check the browser page."),

    // Forms
    PAGE_MISSING(R.string.phone_page_missing, "I could not find that page."),
    SETTINGS_UNSURE(R.string.phone_settings_unsure, "I could not confirm that Settings page opened."),
    UNKNOWN_PAGE(R.string.phone_unknown_page, "I do not know that Settings page."),
    ONE_NUMBER(R.string.phone_one_number, "Please give me one phone number."),
    NUMBER_UNSURE(R.string.phone_number_unsure, "I could not check the number. I did not call."),
    DEFAULT_MESSAGES(R.string.phone_default_messages, "Choose a default messaging app first."),
    PICK_RECIPIENT(R.string.phone_pick_recipient, "Choose the recipient in Messages. I did not send anything."),
    DRAFT_UNSURE(R.string.phone_draft_unsure, "I could not check the draft and recipient. I did not send anything."),
    EVENT_UNSURE(R.string.phone_event_unsure, "I could not check the event form. I did not save it."),
    DRAFT_RECIPIENT(R.string.phone_draft_recipient, "Messages is open with your text. Check who it is for. I did not send anything."),
    DIRECTIONS(R.string.phone_directions, "I can ask for directions by car, on foot, by bike or by public transport."),
    EVENT_TIME(R.string.phone_event_time, "I need a date and local time for the event."),
    CLOCK_CHANGE(R.string.phone_clock_change, "That time changes with the clocks. Please choose another time."),
    EVENT_YEAR(R.string.phone_event_year, "Please check the year."),
    EVENT_ORDER(R.string.phone_event_order, "The event needs to end after it starts."),
    CANCEL_TIMER(R.string.phone_cancel_timer, "Please cancel the timer in Clock. I cannot safely select it by name."),
    TIMER_RANGE(R.string.phone_timer_range, "Choose a timer from one second to %1\$s hours.", "s"),
    TIMER_RUNNING(R.string.phone_timer_running, "The timer is running: %1\$s.", "s"),
    TIMER_UNSURE(R.string.phone_timer_unsure, "I asked Clock to start the timer. I cannot check whether it is running."),
    TIME_EXAMPLE(R.string.phone_time_example, "Use a time like %1\$s.", "s"),
    ALARM_UNSURE(R.string.phone_alarm_unsure, "I asked Clock to set the alarm. I cannot check whether it was saved."),

    // Aloud
    ON_CALL(R.string.phone_on_call, "You are on a call, so I did not read this aloud."),
    AUDIO_LOST(R.string.phone_audio_lost, "Something else needed the sound, so I stopped reading aloud."),
    UNPLUGGED(R.string.phone_unplugged, "Your headphones were disconnected, so I stopped reading aloud."),
    SPEAK_INCOMPLETE(R.string.phone_speak_incomplete, "I could not finish speaking."),

    // Listening
    LISTEN_DENIED(R.string.phone_listen_denied, "I cannot listen here. Open TerpPilot and try again."),
    MIC_PERMISSION(R.string.phone_mic_permission, "Allow TerpPilot to use the microphone in Settings first."),
    MIC_BUSY(R.string.phone_mic_busy, "The microphone is busy. Try again in a moment."),
    SWITCHED_OFF(R.string.phone_switched_off, "TerpPilot was switched off."),
    CALL_INTERRUPTED(R.string.phone_call_interrupted, "A call came in, so I stopped listening."),
    READER_SPEAKS(R.string.phone_reader_speaks, "Your screen reader is still speaking."),

    // PhoneVoice
    NO_VOICE(R.string.phone_no_voice, "I could not speak. Check the installed voices on this phone."),
    INSTALL_VOICE(R.string.phone_install_voice, "Install a voice for this language on your phone first."),

    // Sentence
    OFFLINE_MISSING(R.string.phone_offline_missing, "This phone cannot recognise speech offline. Try typing instead."),
    UNHEARD(R.string.phone_unheard, "I could not hear that. Try again or type your request."),
    RECOGNITION_STOPPED(R.string.phone_recognition_stopped, "Speech recognition stopped. Try again or type your request."),
    NOT_UNDERSTOOD(R.string.phone_not_understood, "I did not understand that. Please say it again."),
    ALLOW_MIC(R.string.phone_allow_mic, "Allow TerpPilot to use the microphone, then try again."),
    INSTALL_RECOGNITION(R.string.phone_install_recognition, "Install speech recognition for this language on your phone, or try typing."),
    RECOGNITION_BUSY(R.string.phone_recognition_busy, "Speech recognition is busy. Try again in a moment."),
    MIC_UNAVAILABLE(R.string.phone_mic_unavailable, "I could not use the microphone. Another app may be using it."),
    RECOGNITION_NETWORK(R.string.phone_recognition_network, "I could not reach speech recognition. Check your connection or type your request."),
    REQUEST_INCOMPLETE(R.string.phone_request_incomplete, "I did not hear the whole request. Please try again."),

    // Server
    BAD_SPEECH_REPLY(R.string.phone_bad_speech_reply, "I could not use the server’s reply."),
    SPEECH_UNREACHABLE(R.string.phone_speech_unreachable, "I could not reach your speech server. Check its address and try again."),
    SPEECH_MOVED(R.string.phone_speech_moved, "Your speech server moved. Check its address in Settings."),
    SPEECH_FAILED(R.string.phone_speech_failed, "Your speech server could not do that. Check its address and what it supports."),

    // ServerEars
    RECORD_FAILED(R.string.phone_record_failed, "I could not use the microphone. Try typing instead."),
    RECORD_TOO_LONG(R.string.phone_record_too_long, "I did not hear the end of that. Try a shorter request."),
    MIC_TAKEN(R.string.phone_mic_taken, "The microphone went silent. Another app may be using it. Try again in a moment."),
    ALREADY_LISTENING(R.string.phone_already_listening, "I am already listening."),
    CHOOSE_SPEECH(R.string.phone_choose_speech, "Choose a server that listens in Settings first."),
    SPEECH_CHANGED(R.string.phone_speech_changed, "The speech settings changed. Please try again."),

    // ServerVoice
    BAD_AUDIO(R.string.phone_bad_audio, "Your server that speaks did not send a playable recording."),
}

internal class PhoneValue(private val english: String, val shown: (Context) -> String) : Line.Argument {
    override fun toString() = english
}

internal fun integer(value: Int) = PhoneValue(value.toString()) { context ->
    NumberFormat.getIntegerInstance(context.resources.configuration.locales[0]).format(value)
}

internal fun percent(level: Int) = PhoneValue("$level%") { context ->
    NumberFormat.getPercentInstance(context.resources.configuration.locales[0]).format(level / 100.0)
}

internal fun privateNames(names: List<String?>): PhoneValue {
    fun display(hidden: String) = names.joinToString { (it ?: hidden).json }
    return PhoneValue(display(PhoneText.PRIVATE_ENTRY.english)) { display(it.getString(PhoneText.PRIVATE_ENTRY.id)) }
}
