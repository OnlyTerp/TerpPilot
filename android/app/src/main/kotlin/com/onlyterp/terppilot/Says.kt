package com.onlyterp.terppilot

import android.content.Context
import android.content.res.Configuration
import android.icu.text.MeasureFormat
import android.icu.util.Measure
import android.icu.util.MeasureUnit
import android.os.LocaleList
import android.text.format.DateFormat
import java.util.Calendar
import com.onlyterp.terppilot.services.PhoneText
import com.onlyterp.terppilot.services.PhoneValue
import java.util.Locale
import terp.core.Down
import terp.core.Line
import terp.core.Line.Key
import terp.core.Trouble
import terp.core.Unsure

/** Turns a core [Line] into the person's own language using Android resources. */
class Says(
    private val context: Context,
    /** Language tag chosen in the app (e.g. "de", "zh-CN"), or "" to follow Android's per-app or system language. */
    private val language: () -> String = { "" },
) : (Line) -> String {
    override fun invoke(line: Line): String {
        val local = localized()
        val resources = local.resources
        val args = line.args.map {
            when (it) {
                is Line -> invoke(it)
                is PhoneValue -> it.shown(local)
                is Line.Day -> it.value.getDisplayName(java.time.format.TextStyle.FULL, resources.configuration.locales[0])
                is Line.Time -> clock(local, it.value)
                is Line.Length -> length(resources, it)
                is Line.Weekly -> "${clock(local, it.time)} (${days(resources, it.days)})"
                is Line.Days -> days(resources, it.value)
                else -> it
            }
        }.toTypedArray()
        val id = resource(line.key)
        return when {
            line.key.plural -> resources.getQuantityString(id, args.first() as Int, *args)
            args.isEmpty() -> resources.getString(id)
            else -> resources.getString(id, *args)
        }
    }

    private fun clock(local: Context, time: java.time.LocalTime): String =
        DateFormat.getTimeFormat(local).format(Calendar.getInstance().apply { set(2000, Calendar.JANUARY, 1, time.hour, time.minute, 0) }.time)

    private fun length(resources: android.content.res.Resources, time: Line.Length): String {
        val units = mapOf("hour" to MeasureUnit.HOUR, "minute" to MeasureUnit.MINUTE, "second" to MeasureUnit.SECOND)
        return MeasureFormat.getInstance(resources.configuration.locales[0], MeasureFormat.FormatWidth.WIDE)
            .formatMeasures(*time.parts.map { (n, unit) -> Measure(n, units.getValue(unit)) }.toTypedArray())
    }

    private fun days(resources: android.content.res.Resources, days: Set<java.time.DayOfWeek>): String {
        val locale = resources.configuration.locales[0]
        return android.icu.text.ListFormatter.getInstance(locale).format(days.sorted().map { it.getDisplayName(java.time.format.TextStyle.SHORT_STANDALONE, locale) })
    }

    /** Format a core [Trouble], [Unsure] or [Down] in the chosen language, falling back to its plain message. */
    fun of(error: Throwable): String? = when (error) {
        is Trouble -> error.lines?.joinToString(" ", transform = ::invoke) ?: error.line?.let(::invoke) ?: error.message
        is Unsure -> error.line?.let(::invoke) ?: error.message
        is Down -> error.line?.let(::invoke) ?: error.message
        else -> error.message
    }

    /** Context configured for the language chosen in the app; extend here if per-app locale wiring changes. */
    private fun localized(): Context {
        val tag = language().trim()
        if (tag.isEmpty()) return context
        val locale = Locale.forLanguageTag(tag)
        if (locale.language.isEmpty()) return context
        val config = Configuration(context.resources.configuration)
        config.setLocales(LocaleList(locale))
        return context.createConfigurationContext(config)
    }

    companion object {
        fun resource(key: Line.Template): Int = when (key) {
            is PhoneText -> key.id
            is Key -> coreResource(key)
            else -> error("Unknown line ${key.name}")
        }

        private fun coreResource(key: Key): Int = when (key) {
            Key.HEAR_FAILED -> R.string.core_hear_failed
            Key.SHADE_FAILED -> R.string.core_shade_failed
            Key.SHADE_EMPTY -> R.string.core_shade_empty
            Key.SHADE_NO_MESSAGES -> R.string.core_shade_no_messages
            Key.SHADE_PREVIEW -> R.string.core_shade_preview
            Key.SHADE_TITLE -> R.string.core_shade_title
            Key.SHADE_HIDDEN -> R.string.core_shade_hidden
            Key.SHADE_CODE -> R.string.core_shade_code
            Key.SHADE_PRIVATE -> R.plurals.core_shade_private
            Key.SHADE_MORE -> R.plurals.core_shade_more
            Key.TIME_IN -> R.string.core_time_in
            Key.TIME_IN_DAY -> R.string.core_time_in_day
            Key.WHICH_CITY -> R.string.core_which_city
            Key.CUP_BOTH -> R.string.core_cup_both
            Key.WEEKEND_ALARM -> R.string.core_weekend_alarm
            Key.SWITCH_OFF_WHAT -> R.string.core_switch_off_what
            Key.TORCH_WHICH -> R.string.core_torch_which
            Key.NO_TIMED_MUTE -> R.string.core_no_timed_mute
            Key.NO_REMINDER_TOMORROW -> R.string.core_no_reminder_tomorrow
            Key.CANCEL_ALARM_YOURSELF -> R.string.core_cancel_alarm_yourself
            Key.REFUSE_SIGN_IN -> R.string.core_refuse_sign_in
            Key.SAY_YES_LAST_PAGE -> R.string.core_say_yes_last_page
            Key.HEARD_WORDS -> R.string.core_heard_words
            Key.NEED_YES_NO -> R.string.core_need_yes_no
            Key.COULD_NOT_TAKE_IN -> R.string.core_could_not_take_in
            Key.SOMETHING_WENT_WRONG -> R.string.core_something_went_wrong
            Key.STOPPED -> R.string.core_stopped
            Key.HISTORY_SAVE_FAILED -> R.string.core_history_save_failed
            Key.DONE_BEFORE_FINISHED -> R.string.core_done_before_finished
            Key.SPEAK_FAILED -> R.string.core_speak_failed
            Key.BUSY -> R.string.core_busy
            Key.NO_SIGN_IN_PAGE -> R.string.core_no_sign_in_page
            Key.UNLOCK_FIRST -> R.string.core_unlock_first
            Key.WHAT_TO_DO -> R.string.core_what_to_do
            Key.DECLINED_ALONE -> R.string.core_declined_alone
            Key.DECLINED_STOPPED -> R.string.core_declined_stopped
            Key.UNPROVEN_CHECK -> R.string.core_unproven_check
            Key.COULD_NOT_DO -> R.string.core_could_not_do
            Key.LOST_CONNECTION -> R.string.core_lost_connection
            Key.WAITING_GO_ON -> R.string.core_waiting_go_on
            Key.WAITED_STOPPED -> R.string.core_waited_stopped
            Key.WAITED_STOPPED_EARLIER -> R.string.core_waited_stopped_earlier
            Key.NUMBER_NOT_SHOWN -> R.string.core_number_not_shown
            Key.NUMBERS_CHANGED -> R.string.core_numbers_changed
            Key.UNCLEAR_LIST -> R.string.core_unclear_list
            Key.NO_MATCHING_APP -> R.string.core_no_matching_app
            Key.CANNOT_READ_SCREEN -> R.string.core_cannot_read_screen
            Key.NO_CONTROLS_TO_NUMBER -> R.string.core_no_controls_to_number
            Key.WHICH_NUMBER -> R.string.core_which_number
            Key.SKIPPED -> R.string.core_skipped
            Key.LIST_KEPT_CHANGING -> R.string.core_list_kept_changing
            Key.UNCLEAR_ITEM -> R.string.core_unclear_item
            Key.ITEM_ALREADY_SELECTED -> R.string.core_item_already_selected
            Key.CONFIRM_SELECTION_FAILED -> R.string.core_confirm_selection_failed
            Key.SELECTED_ITEM -> R.string.core_selected_item
            Key.ITEM_NOT_FOUND -> R.string.core_item_not_found
            Key.FOLDER_NOT_FOUND -> R.string.core_folder_not_found
            Key.CONFIRM_FILES_VIEW -> R.string.core_confirm_files_view
            Key.APP_SHOWING_FOLDER -> R.string.core_app_showing_folder
            Key.FILES_SHOWING_FOLDER -> R.string.core_files_showing_folder
            Key.CONFIRM_FILES_MENU -> R.string.core_confirm_files_menu
            Key.FILES_OTHER_CATEGORIES -> R.string.core_files_other_categories
            Key.SOMETHING_CHANGED_LOOK_AGAIN -> R.string.core_something_changed_look_again
            Key.NOTHING_TO_UNDO -> R.string.core_nothing_to_undo
            Key.UNDO_CHANGED -> R.string.core_undo_changed
            Key.OPEN_READABLE_SCREEN -> R.string.core_open_readable_screen
            Key.CHECK_WHOLE_SCREEN -> R.string.core_check_whole_screen
            Key.SCREEN_CHANGED_DROPPED_YES -> R.string.core_screen_changed_dropped_yes
            Key.DECLINED_SEND_DRAFT -> R.string.core_declined_send_draft
            Key.DECLINED_CALL_NUMBER -> R.string.core_declined_call_number
            Key.DECLINED_NEXT_DIALLER -> R.string.core_declined_next_dialler
            Key.DECLINED_NEXT_DRAFT -> R.string.core_declined_next_draft
            Key.DECLINED_OPEN_DIALLER -> R.string.core_declined_open_dialler
            Key.DECLINED_OPEN_DRAFT -> R.string.core_declined_open_draft
            Key.CANNOT_CHECK_SCREEN -> R.string.core_cannot_check_screen
            Key.CANNOT_USE_SCREEN -> R.string.core_cannot_use_screen
            Key.CANNOT_TAKE_PICTURE -> R.string.core_cannot_take_picture
            Key.CONTROL_NOT_LISTED -> R.string.core_control_not_listed
            Key.PASSWORD_FIELD -> R.string.core_password_field
            Key.CONTROL_DISABLED -> R.string.core_control_disabled
            Key.TAP_TEXT_BOX -> R.string.core_tap_text_box
            Key.NEED_NEW_PICTURE -> R.string.core_need_new_picture
            Key.ALREADY_TRIED_PRESS -> R.string.core_already_tried_press
            Key.PRIVATE_LIST_READ_FAILED -> R.string.core_private_list_read_failed
            Key.DIALOG_OPENED -> R.string.core_dialog_opened
            Key.SCREEN_SAYS -> R.string.core_screen_says
            Key.SCREEN_SAYS_CHECK -> R.string.core_screen_says_check
            Key.CHECK_WHAT_CHANGED -> R.string.core_check_what_changed
            Key.CHECK_WHAT_WRITTEN -> R.string.core_check_what_written
            Key.CHECK_SWITCH -> R.string.core_check_switch
            Key.CHOOSE_BRAIN -> R.string.core_choose_brain
            Key.CHECK_WITH_DONE -> R.string.core_check_with_done
            Key.CHECKS_NO_RESULT -> R.string.core_checks_no_result
            Key.TOO_MANY_STEPS -> R.string.core_too_many_steps
            Key.FINISH_ONE_ENDING -> R.string.core_finish_one_ending
            Key.UNKNOWN_INFO -> R.string.core_unknown_info
            Key.REPLY_TOO_LONG -> R.string.core_reply_too_long
            Key.NEED_VALID_FIELD -> R.string.core_need_valid_field
            Key.NEED_FIELD -> R.string.core_need_field
            Key.UNREADABLE_STEP -> R.string.core_unreadable_step
            Key.SPOT_NOT_FOUND -> R.string.core_spot_not_found
            Key.SCREEN_CHANGED_LOOK -> R.string.core_screen_changed_look
            Key.UNCERTAIN -> R.string.core_uncertain
            Key.UNCERTAIN_REST -> R.string.core_uncertain_rest
            Key.STEP_TRIED -> R.string.core_step_tried
            Key.UNCERTAIN_SCREEN_SAYS -> R.string.core_uncertain_screen_says
            Key.BRAIN_SILENT -> R.string.core_brain_silent
            Key.ASKS_REFUSED -> R.string.core_asks_refused
            Key.ASKS_NO_ANSWER -> R.string.core_asks_no_answer
            Key.DID_NOT_GET_TO -> R.string.core_did_not_get_to
            Key.QUOTED -> R.string.core_quoted
            Key.AND_PAIR -> R.string.core_and_pair
            Key.OR_PAIR -> R.string.core_or_pair
            Key.UNKNOWN_MUSIC_APP -> R.string.core_unknown_music_app
            Key.TIME_IS -> R.string.core_time_is
            Key.ABOUT_NUMBER -> R.string.core_about_number
            Key.NO_VOICE_RECORDER -> R.string.core_no_voice_recorder
            Key.APP_OPEN_NOT_RECORDING -> R.string.core_app_open_not_recording
            Key.OPEN_VAULT_YOURSELF -> R.string.core_open_vault_yourself
            Key.OPEN_THAT_APP_YOURSELF -> R.string.core_open_that_app_yourself
            Key.CLARIFY_WHICH_ONE -> R.string.core_clarify_which_one
            Key.CLARIFY_BAD_DATE -> R.string.core_clarify_bad_date
            Key.CLARIFY_APP -> R.string.core_clarify_app
            Key.CLARIFY_SAME_APP -> R.string.core_clarify_same_app
            Key.CLARIFY_MULTIPLE_APPS -> R.string.core_clarify_multiple_apps
            Key.CLARIFY_VOLUME -> R.string.core_clarify_volume
            Key.NO_KEEP_SECRETS -> R.string.core_no_keep_secrets
            Key.NOTHING_TO_REMEMBER -> R.string.core_nothing_to_remember
            Key.NOTES_UNREADABLE -> R.string.core_notes_unreadable
            Key.NOTES_LIMIT -> R.plurals.core_notes_limit
            Key.ROUTINE_NEEDS_BOTH -> R.string.core_routine_needs_both
            Key.ROUTINE_NAME_TAKEN -> R.string.core_routine_name_taken
            Key.ROUTINES_UNREADABLE -> R.string.core_routines_unreadable
            Key.NEED_APP_OR_SITE -> R.string.core_need_app_or_site
            Key.STAY_OUT_PASSWORDS -> R.string.core_stay_out_passwords
            Key.PRIVATE_STAY_OUT -> R.string.core_private_stay_out
            Key.PRIVATE_LIST_BROKEN -> R.string.core_private_list_broken
            Key.KEY_BACK -> R.string.core_key_back
            Key.KEY_HOME -> R.string.core_key_home
            Key.KEY_RECENTS -> R.string.core_key_recents
            Key.KEY_NOTIFICATIONS -> R.string.core_key_notifications
            Key.KEY_QUICK_SETTINGS -> R.string.core_key_quick_settings
            Key.KEY_ENTER -> R.string.core_key_enter
            Key.KEY_CLOSE_KEYBOARD -> R.string.core_key_close_keyboard
            Key.PAGE_WIFI -> R.string.core_page_wifi
            Key.PAGE_BLUETOOTH -> R.string.core_page_bluetooth
            Key.PAGE_BATTERY -> R.string.core_page_battery
            Key.PAGE_DISPLAY -> R.string.core_page_display
            Key.PAGE_SOUND -> R.string.core_page_sound
            Key.PAGE_APPS -> R.string.core_page_apps
            Key.PAGE_LOCATION -> R.string.core_page_location
            Key.PAGE_ACCESSIBILITY -> R.string.core_page_accessibility
            Key.PAGE_NOTIFICATIONS -> R.string.core_page_notifications
            Key.PAGE_STORAGE -> R.string.core_page_storage
            Key.PAGE_SECURITY -> R.string.core_page_security
            Key.PAGE_DEFAULT_APPS -> R.string.core_page_default_apps
            Key.PAGE_ABOUT -> R.string.core_page_about
            Key.PAGE_DATE -> R.string.core_page_date
            Key.PAGE_LANGUAGE -> R.string.core_page_language
            Key.PAGE_KEYBOARD -> R.string.core_page_keyboard
            Key.PAGE_PRIVACY -> R.string.core_page_privacy
            Key.PAGE_NETWORK -> R.string.core_page_network
            Key.PAGE_DATA -> R.string.core_page_data
            Key.PAGE_ACCOUNTS -> R.string.core_page_accounts
            Key.STEP_PRESSED -> R.string.core_step_pressed
            Key.STEP_PRESSED_CONTROL -> R.string.core_step_pressed_control
            Key.STEP_HELD -> R.string.core_step_held
            Key.STEP_HELD_CONTROL -> R.string.core_step_held_control
            Key.STEP_ADDED_TEXT -> R.string.core_step_added_text
            Key.STEP_ADDED_TEXT_IN -> R.string.core_step_added_text_in
            Key.STEP_WROTE_TEXT -> R.string.core_step_wrote_text
            Key.STEP_WROTE_TEXT_IN -> R.string.core_step_wrote_text_in
            Key.STEP_TYPED_TEXT -> R.string.core_step_typed_text
            Key.STEP_PRESSED_KEY_ANY -> R.string.core_step_pressed_key_any
            Key.STEP_SCROLLED_TOP -> R.string.core_step_scrolled_top
            Key.STEP_SCROLLED_BOTTOM -> R.string.core_step_scrolled_bottom
            Key.STEP_SCROLLED_DOWN -> R.string.core_step_scrolled_down
            Key.STEP_SCROLLED_UP -> R.string.core_step_scrolled_up
            Key.STEP_SCROLLED_LEFT -> R.string.core_step_scrolled_left
            Key.STEP_SCROLLED_RIGHT -> R.string.core_step_scrolled_right
            Key.STEP_SCROLLED_WAY -> R.string.core_step_scrolled_way
            Key.STEP_MARKED -> R.string.core_step_marked
            Key.STEP_MARKED_CONTROL -> R.string.core_step_marked_control
            Key.STEP_WAITED -> R.string.core_step_waited
            Key.STEP_HELD_SPOT -> R.string.core_step_held_spot
            Key.STEP_TAPPED -> R.string.core_step_tapped
            Key.STEP_TAPPED_SPOT -> R.string.core_step_tapped_spot
            Key.STEP_SWIPED -> R.string.core_step_swiped
            Key.STEP_SWIPED_SCREEN -> R.string.core_step_swiped_screen
            Key.STEP_VOLUME_SET -> R.string.core_step_volume_set
            Key.STEP_VOLUME_CHANGED -> R.string.core_step_volume_changed
            Key.STEP_BRIGHTNESS_SET -> R.string.core_step_brightness_set
            Key.STEP_BRIGHTNESS_CHANGED -> R.string.core_step_brightness_changed
            Key.STEP_VOLUME_UP -> R.string.core_step_volume_up
            Key.STEP_VOLUME_DOWN -> R.string.core_step_volume_down
            Key.STEP_MUTED -> R.string.core_step_muted
            Key.STEP_UNMUTED -> R.string.core_step_unmuted
            Key.STEP_VIBRATE -> R.string.core_step_vibrate
            Key.STEP_SILENT -> R.string.core_step_silent
            Key.STEP_RINGER_ON -> R.string.core_step_ringer_on
            Key.STEP_PLAY -> R.string.core_step_play
            Key.STEP_PAUSE -> R.string.core_step_pause
            Key.STEP_NEXT -> R.string.core_step_next
            Key.STEP_PREVIOUS -> R.string.core_step_previous
            Key.STEP_FLASHLIGHT_ON -> R.string.core_step_flashlight_on
            Key.STEP_FLASHLIGHT_OFF -> R.string.core_step_flashlight_off
            Key.STEP_DND_ON -> R.string.core_step_dnd_on
            Key.STEP_DND_OFF -> R.string.core_step_dnd_off
            Key.STEP_BRIGHTER -> R.string.core_step_brighter
            Key.STEP_DARKER -> R.string.core_step_darker
            Key.STEP_SCREENSHOT -> R.string.core_step_screenshot
            Key.STEP_LOCKED -> R.string.core_step_locked
            Key.STEP_BATTERY -> R.string.core_step_battery
            Key.STEP_USED_PHONE -> R.string.core_step_used_phone
            Key.STEP_TIMER_CANCELLED -> R.string.core_step_timer_cancelled
            Key.STEP_TIMER_SET -> R.string.core_step_timer_set
            Key.STEP_ALARM_SET -> R.string.core_step_alarm_set
            Key.STEP_ALARM_LATER -> R.string.core_step_alarm_later
            Key.STEP_REMEMBERED -> R.string.core_step_remembered
            Key.STEP_FORGOT -> R.string.core_step_forgot
            Key.STEP_ROUTINE_SAVED -> R.string.core_step_routine_saved
            Key.STEP_ROUTINE_SAVED_UNNAMED -> R.string.core_step_routine_saved_unnamed
            Key.STEP_PRIVATE_CHECKED -> R.string.core_step_private_checked
            Key.STEP_PRIVATE_REMOVED -> R.string.core_step_private_removed
            Key.STEP_PRIVATE_REMOVED_IT -> R.string.core_step_private_removed_it
            Key.STEP_PRIVATE_ADDED -> R.string.core_step_private_added
            Key.STEP_PRIVATE_ADDED_IT -> R.string.core_step_private_added_it
            Key.STEP_UNDO -> R.string.core_step_undo
            Key.STEP_OPENED -> R.string.core_step_opened
            Key.STEP_OPENED_APP -> R.string.core_step_opened_app
            Key.STEP_WENT_TO -> R.string.core_step_went_to
            Key.STEP_WENT_TO_PAGE -> R.string.core_step_went_to_page
            Key.STEP_NAVIGATE -> R.string.core_step_navigate
            Key.STEP_CALENDAR -> R.string.core_step_calendar
            Key.STEP_MESSAGES -> R.string.core_step_messages
            Key.STEP_DIALLER -> R.string.core_step_dialler
            Key.STEP_SETTINGS -> R.string.core_step_settings
            Key.STEP_SETTINGS_PAGE -> R.string.core_step_settings_page
            Key.STEP_READ_SCREEN -> R.string.core_step_read_screen
            Key.STEP_LOOKED_PICTURE -> R.string.core_step_looked_picture
            Key.STEP_FINISHED -> R.string.core_step_finished
            Key.STEP_ANSWERED -> R.string.core_step_answered
            Key.STEP_THOUGHT -> R.string.core_step_thought
            Key.STEP_ASKED -> R.string.core_step_asked
            Key.STEP_FAILED -> R.string.core_step_failed
            Key.STEP_UNREADABLE -> R.string.core_step_unreadable
            Key.STEP_ASKED_APP_OPEN -> R.string.core_step_asked_app_open
            Key.PLACE_OWN -> R.string.core_place_own
            Key.PLACE_THIS_APP -> R.string.core_place_this_app
            Key.PLACE_WITH_TITLE -> R.string.core_place_with_title
            Key.CONTROL_MARKED -> R.string.core_control_marked
            Key.CONTROL_UNNAMED_MARKED -> R.string.core_control_unnamed_marked
            Key.CONTROL_UNNAMED -> R.string.core_control_unnamed
            Key.CONTROL_LINK -> R.string.core_control_link
            Key.GATE_TEXT_FIELD -> R.string.core_gate_text_field
            Key.GATE_NAMED_FIELD -> R.string.core_gate_named_field
            Key.GATE_PARTIAL_WINDOW -> R.string.core_gate_partial_window
            Key.GATE_OPEN_URL -> R.string.core_gate_open_url
            Key.GATE_SEARCH -> R.string.core_gate_search
            Key.GATE_SEND_FORM -> R.string.core_gate_send_form
            Key.GATE_PRESS -> R.string.core_gate_press
            Key.GATE_LONG_PRESS -> R.string.core_gate_long_press
            Key.GATE_PRESS_ENTER_ON -> R.string.core_gate_press_enter_on
            Key.GATE_TURN_ON -> R.string.core_gate_turn_on
            Key.GATE_TURN_OFF -> R.string.core_gate_turn_off
            Key.GATE_SET -> R.string.core_gate_set
            Key.GATE_SET_LINK -> R.string.core_gate_set_link
            Key.GATE_USE_PASSWORD -> R.string.core_gate_use_password
            Key.GATE_ENTER_PASSWORD -> R.string.core_gate_enter_password
            Key.GATE_PRESS_ENTER -> R.string.core_gate_press_enter
            Key.GATE_PRESS_ENTER_BOX -> R.string.core_gate_press_enter_box
            Key.GATE_PRESS_ENTER_SEND -> R.string.core_gate_press_enter_send
            Key.GATE_PRESS_ENTER_SEND_BOX -> R.string.core_gate_press_enter_send_box
            Key.GATE_TYPE -> R.string.core_gate_type
            Key.GATE_REPLACE_CHARS -> R.plurals.core_gate_replace_chars
            Key.GATE_USE_UNIDENTIFIED -> R.string.core_gate_use_unidentified
            Key.GATE_TAP_AT -> R.string.core_gate_tap_at
            Key.GATE_LONG_PRESS_AT -> R.string.core_gate_long_press_at
            Key.GATE_SWIPE -> R.string.core_gate_swipe
            Key.GATE_TOUCH_PLACE -> R.string.core_gate_touch_place
            Key.GATE_TIMER_LABEL -> R.string.core_gate_timer_label
            Key.GATE_ALARM_LABEL -> R.string.core_gate_alarm_label
            Key.GATE_SCREENSHOT -> R.string.core_gate_screenshot
            Key.GATE_SCREENSHOT_APP -> R.string.core_gate_screenshot_app
            Key.GATE_SCREENSHOT_HERE -> R.string.core_gate_screenshot_here
            Key.GATE_PHONE_VOLUME -> R.string.core_gate_phone_volume
            Key.GATE_DIAL -> R.string.core_gate_dial
            Key.GATE_CALL -> R.string.core_gate_call
            Key.GATE_MESSAGE -> R.string.core_gate_message
            Key.GATE_EVENT -> R.string.core_gate_event
            Key.GATE_PRIVATE_OFF -> R.string.core_gate_private_off
            Key.GATE_PRIVATE_ON -> R.string.core_gate_private_on
            Key.GATE_FORGET -> R.string.core_gate_forget
            Key.GATE_REMEMBER -> R.string.core_gate_remember
            Key.GATE_ROUTINE -> R.string.core_gate_routine
            Key.GATE_NAVIGATE -> R.string.core_gate_navigate
            Key.GATE_EMAIL -> R.string.core_gate_email
            Key.GATE_CONTACT -> R.string.core_gate_contact
            Key.GATE_PAY -> R.string.core_gate_pay
            Key.GATE_BUY -> R.string.core_gate_buy
            Key.GATE_PURCHASE -> R.string.core_gate_purchase
            Key.GATE_PAYMENT -> R.string.core_gate_payment
            Key.GATE_INSTALL -> R.string.core_gate_install
            Key.GATE_UPDATE -> R.string.core_gate_update
            Key.GATE_UNINSTALL -> R.string.core_gate_uninstall
            Key.GATE_REMOVE -> R.string.core_gate_remove
            Key.GATE_DELETE -> R.string.core_gate_delete
            Key.WHY_REPLY -> R.string.core_why_reply
            Key.WHY_RECEIVER -> R.string.core_why_receiver
            Key.WHY_SHORTCUT -> R.string.core_why_shortcut
            Key.WHY_APP_CALL -> R.string.core_why_app_call
            Key.WHY_CALL -> R.string.core_why_call
            Key.WHY_SYSTEM_SEND -> R.string.core_why_system_send
            Key.WHY_ANSWER_CALL -> R.string.core_why_answer_call
            Key.WHY_REMOVE -> R.string.core_why_remove
            Key.WHY_MAY_SEND -> R.string.core_why_may_send
            Key.WHY_UNKNOWN_NAME -> R.string.core_why_unknown_name
            Key.WHY_ALSO_SAYS -> R.string.core_why_also_says
            Key.RULED_OUT_SEND -> R.string.core_ruled_out_send
            Key.RULED_OUT_POST -> R.string.core_ruled_out_post
            Key.RULED_OUT_SUBMIT -> R.string.core_ruled_out_submit
            Key.RULED_OUT_PUBLISH -> R.string.core_ruled_out_publish
            Key.RULED_OUT_SHARE -> R.string.core_ruled_out_share
            Key.RULED_OUT_REPLY -> R.string.core_ruled_out_reply
            Key.RULED_OUT_TWEET -> R.string.core_ruled_out_tweet
            Key.RULED_OUT_TEXT -> R.string.core_ruled_out_text
            Key.RULED_OUT_MESSAGE -> R.string.core_ruled_out_message
            Key.RULED_OUT_CALL -> R.string.core_ruled_out_call
            Key.RULED_OUT_DIAL -> R.string.core_ruled_out_dial
            Key.RULED_OUT_DELETE -> R.string.core_ruled_out_delete
            Key.RULED_OUT_REMOVE -> R.string.core_ruled_out_remove
            Key.RULED_OUT_ERASE -> R.string.core_ruled_out_erase
            Key.RULED_OUT_ARCHIVE -> R.string.core_ruled_out_archive
            Key.RULED_OUT_BUY -> R.string.core_ruled_out_buy
            Key.RULED_OUT_ORDER -> R.string.core_ruled_out_order
            Key.RULED_OUT_PAY -> R.string.core_ruled_out_pay
            Key.RULED_OUT_PURCHASE -> R.string.core_ruled_out_purchase
            Key.RULED_OUT_INSTALL -> R.string.core_ruled_out_install
            Key.RULED_OUT_UNINSTALL -> R.string.core_ruled_out_uninstall
            Key.RULED_OUT_UPDATE -> R.string.core_ruled_out_update
            Key.RULED_OUT_ALLOW -> R.string.core_ruled_out_allow
            Key.RULED_OUT_GRANT -> R.string.core_ruled_out_grant
            Key.RULED_OUT_SAVE -> R.string.core_ruled_out_save
            Key.RULED_OUT_CLOSE -> R.string.core_ruled_out_close
            Key.RULED_OUT_QUIT -> R.string.core_ruled_out_quit
            Key.RULED_OUT_FORGET -> R.string.core_ruled_out_forget
            Key.RULED_OUT_REMEMBER -> R.string.core_ruled_out_remember
            Key.RULED_OUT_OPEN -> R.string.core_ruled_out_open
            Key.RULED_OUT_CANCEL -> R.string.core_ruled_out_cancel
            Key.RULED_OUT_CHANGE -> R.string.core_ruled_out_change
            Key.ASKED_WHO_CALL -> R.string.core_asked_who_call
            Key.ASKED_WHO_TO -> R.string.core_asked_who_to
            Key.ASKED_WHICH -> R.string.core_asked_which
            Key.ASKED_WHAT_SEND -> R.string.core_asked_what_send
            Key.ASKED_WHAT_POST -> R.string.core_asked_what_post
            Key.ASKED_WHAT_SHARE -> R.string.core_asked_what_share
            Key.ASKED_WHAT_CALL -> R.string.core_asked_what_call
            Key.ASKED_WHAT_BUY -> R.string.core_asked_what_buy
            Key.ASKED_WHAT_PAY -> R.string.core_asked_what_pay
            Key.ASKED_WHAT_BOOK -> R.string.core_asked_what_book
            Key.ASKED_WHAT_DELETE -> R.string.core_asked_what_delete
            Key.ASKED_WHAT_INSTALL -> R.string.core_asked_what_install
            Key.ASKED_WHAT_ALLOW -> R.string.core_asked_what_allow
            Key.ASKED_WHAT_PRESS -> R.string.core_asked_what_press
            Key.ASKED_TOTAL -> R.string.core_asked_total
            Key.ASKED_CHECK_APP_PRESS -> R.string.core_asked_check_app_press
            Key.ASKED_CHECK_APP_DO -> R.string.core_asked_check_app_do
            Key.ASKED_CHECK_HERE_PRESS -> R.string.core_asked_check_here_press
            Key.ASKED_CHECK_HERE_DO -> R.string.core_asked_check_here_do
            Key.BRAIN_BAD_ADDRESS -> R.string.core_brain_bad_address
            Key.BRAIN_HTTPS_OUTSIDE -> R.string.core_brain_https_outside
            Key.BRAIN_HTTPS_KEY -> R.string.core_brain_https_key
            Key.BRAIN_SERVER_MOVED -> R.string.core_brain_server_moved
            Key.BRAIN_WEB_PAGE -> R.string.core_brain_web_page
            Key.BRAIN_CHECK_MODEL_ADDRESS -> R.string.core_brain_check_model_address
            Key.BRAIN_LOAD_MODEL -> R.string.core_brain_load_model
            Key.BRAIN_CHECK_KEY -> R.string.core_brain_check_key
            Key.BRAIN_PLAN_SIGN_IN -> R.string.core_brain_plan_sign_in
            Key.BRAIN_PLAN_SIGN_IN_FAILED -> R.string.core_brain_plan_sign_in_failed
            Key.BRAIN_PLAN_ACCOUNT -> R.string.core_brain_plan_account
            Key.BRAIN_PLAN_NOT_ALLOWED -> R.string.core_brain_plan_not_allowed
            Key.BRAIN_PLAN_LIMIT -> R.string.core_brain_plan_limit
            Key.BRAIN_REDIRECTED -> R.string.core_brain_redirected
            Key.BRAIN_ENTER_NEW_ADDRESS -> R.string.core_brain_enter_new_address
            Key.BRAIN_TOO_MANY_REDIRECTS -> R.string.core_brain_too_many_redirects
            Key.BRAIN_SSL -> R.string.core_brain_ssl
            Key.BRAIN_TIMEOUT -> R.string.core_brain_timeout
            Key.BRAIN_UNKNOWN_HOST -> R.string.core_brain_unknown_host
            Key.BRAIN_SOCKET -> R.string.core_brain_socket
            Key.BRAIN_MODEL_LANGUAGE -> R.string.core_brain_model_language
            Key.BRAIN_UNREACHABLE -> R.string.core_brain_unreachable
            Key.BRAIN_REPLY_TOO_LONG -> R.string.core_brain_reply_too_long
            Key.BRAIN_CREDIT -> R.string.core_brain_credit
            Key.BRAIN_OUT_OF_MEMORY -> R.string.core_brain_out_of_memory
            Key.BRAIN_FAILED_LOADING -> R.string.core_brain_failed_loading
            Key.BRAIN_STILL_LOADING -> R.string.core_brain_still_loading
            Key.BRAIN_OUT_OF_ROOM -> R.string.core_brain_out_of_room
            Key.BRAIN_CHECK_ADDRESS -> R.string.core_brain_check_address
            Key.BRAIN_CHOOSE_AVAILABLE -> R.string.core_brain_choose_available
            Key.BRAIN_BUSY -> R.string.core_brain_busy
            Key.BRAIN_CANNOT_HANDLE -> R.string.core_brain_cannot_handle
            Key.BRAIN_SERVER_PROBLEM -> R.string.core_brain_server_problem
            Key.BRAIN_CHOOSE_MODEL -> R.string.core_brain_choose_model
            Key.BRAIN_SLOW_START -> R.string.core_brain_slow_start
            Key.BRAIN_INTERRUPTED -> R.string.core_brain_interrupted
            Key.BRAIN_STREAMING -> R.string.core_brain_streaming
            Key.BRAIN_STOPPED_EARLY -> R.string.core_brain_stopped_early
            Key.BRAIN_NO_ANSWER -> R.string.core_brain_no_answer
            Key.BRAIN_REFUSED -> R.string.core_brain_refused
            Key.BRAIN_THOUGHTS_SEPARATE -> R.string.core_brain_thoughts_separate
            Key.BRAIN_UNFINISHED -> R.string.core_brain_unfinished
        }
    }
}
