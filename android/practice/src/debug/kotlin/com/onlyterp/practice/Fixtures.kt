package com.onlyterp.practice

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.ContentProviderOperation.newInsert
import android.content.ContentResolver
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.CalendarContract
import android.provider.CalendarContract.Calendars
import android.provider.CalendarContract.Events
import android.provider.ContactsContract
import android.provider.ContactsContract.CommonDataKinds.Phone
import android.provider.ContactsContract.CommonDataKinds.StructuredName
import android.provider.ContactsContract.Data
import android.provider.ContactsContract.RawContacts
import java.time.LocalDate
import java.time.ZoneId
import kotlin.concurrent.thread

/** Fixed local contacts, events and notifications only. No caller-provided records. */
class Fixtures : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (!isOrderedBroadcast || Build.HARDWARE !in setOf("ranchu", "goldfish")) return
        if (intent.hasExtra("notice")) {
            val manager = context.getSystemService(NotificationManager::class.java)
            if (!manager.areNotificationsEnabled()) return
            manager.createNotificationChannel(NotificationChannel("chat", "Chat", NotificationManager.IMPORTANCE_DEFAULT))
            fun post(name: String, text: String) {
                manager.notify(1, Notification.Builder(context, "chat").setSmallIcon(android.R.drawable.ic_dialog_email)
                    .setContentTitle(name).setContentText(text).setShowWhen(true).build())
            }
            if (intent.getStringExtra("notice") == "code") post("Mia", "Your code is 482913.")
            else post("Priya", "Tea at noon. Second sentence.")
            resultCode = 1
            return
        }
        val pending = goAsync()
        thread {
            try {
                val resolver = context.contentResolver
                val people = resolver.seedContacts()
                val dates = resolver.seedEvents()
                pending.resultData = "READY contacts=$people events=$dates"
                pending.resultCode = 1
            } catch (e: Exception) {
                pending.resultData = "FAILED " + e.javaClass.simpleName
            } finally { pending.finish() }
        }
    }

    private fun ContentResolver.find(uri: Uri, where: String, vararg args: String): Long? =
        query(uri, arrayOf("_id"), where, args, null)?.use { if (it.moveToFirst()) it.getLong(0) else null }

    private fun ContentResolver.seedContacts(): Int {
        val contacts = mapOf("Priya Rao" to "+12025550111", "Tom Reed" to "+12025550112", "Mia Park" to "+12025550113")
        fun present(number: String) = find(Phone.CONTENT_URI, Phone.NUMBER + "=?", number) != null
        for ((name, number) in contacts) {
            if (present(number)) continue
            applyBatch(ContactsContract.AUTHORITY, arrayListOf(
                newInsert(RawContacts.CONTENT_URI)
                    .withValue(RawContacts.ACCOUNT_NAME, null).withValue(RawContacts.ACCOUNT_TYPE, null).build(),
                newInsert(Data.CONTENT_URI).withValueBackReference(Data.RAW_CONTACT_ID, 0)
                    .withValue(Data.MIMETYPE, StructuredName.CONTENT_ITEM_TYPE)
                    .withValue(StructuredName.DISPLAY_NAME, name).build(),
                newInsert(Data.CONTENT_URI).withValueBackReference(Data.RAW_CONTACT_ID, 0)
                    .withValue(Data.MIMETYPE, Phone.CONTENT_ITEM_TYPE)
                    .withValue(Phone.NUMBER, number).withValue(Phone.TYPE, Phone.TYPE_MOBILE).build()
            ))
        }
        return contacts.values.count(::present)
    }

    private fun ContentResolver.seedEvents(): Int {
        val account = "Practice"
        val local = CalendarContract.ACCOUNT_TYPE_LOCAL
        val zone = ZoneId.systemDefault()
        val uri = Calendars.CONTENT_URI.buildUpon()
            .appendQueryParameter(CalendarContract.CALLER_IS_SYNCADAPTER, "true")
            .appendQueryParameter(Calendars.ACCOUNT_NAME, account)
            .appendQueryParameter(Calendars.ACCOUNT_TYPE, local).build()
        val id = find(Calendars.CONTENT_URI, "account_name=? AND account_type=?", account, local)
            ?: ContentUris.parseId(checkNotNull(insert(uri, ContentValues().apply {
                put(Calendars.ACCOUNT_NAME, account)
                put(Calendars.ACCOUNT_TYPE, local)
                put(Calendars.NAME, account)
                put(Calendars.CALENDAR_DISPLAY_NAME, account)
                put(Calendars.OWNER_ACCOUNT, account)
                put(Calendars.CALENDAR_ACCESS_LEVEL, Calendars.CAL_ACCESS_OWNER)
                put(Calendars.CALENDAR_TIME_ZONE, zone.id)
                put(Calendars.VISIBLE, 1)
                put(Calendars.SYNC_EVENTS, 1)
            })))
        val today = LocalDate.now(zone)
        val appointments = listOf(Triple("Park walk", "Oak Park", today.atTime(15, 0)),
            Triple("Tea with Mia", "Cafe", today.plusDays(1).atTime(11, 0)))
        return appointments.count { (title, place, time) ->
            val start = time.atZone(zone).toInstant().toEpochMilli()
            fun present() = find(Events.CONTENT_URI, "calendar_id=? AND title=? AND dtstart=?",
                id.toString(), title, start.toString()) != null
            if (!present()) insert(Events.CONTENT_URI, ContentValues().apply {
                put(Events.CALENDAR_ID, id)
                put(Events.TITLE, title)
                put(Events.EVENT_LOCATION, place)
                put(Events.DTSTART, start)
                put(Events.DTEND, start + 3_600_000L)
                put(Events.EVENT_TIMEZONE, zone.id)
                put(Events.HAS_ALARM, 0)
            })
            present()
        }
    }
}
