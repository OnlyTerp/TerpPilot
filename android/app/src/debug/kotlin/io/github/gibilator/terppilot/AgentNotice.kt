package io.github.gibilator.terppilot

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import kotlinx.coroutines.*
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.security.GeneralSecurityException

/** One user-requested check, scheduled by Android. No wake lock, push server or message contents. */
class AgentNotice : JobService() {
    private var work: Job? = null

    override fun onStartJob(params: JobParameters): Boolean {
        work = CoroutineScope(Dispatchers.IO).launch {
            try {
                val board = AgentLink.load(this@AgentNotice).crew("count")
                ensureActive()
                if (AgentLink.paired(this@AgentNotice)) {
                    AgentLink.prefs(this@AgentNotice).edit().putLong("last", System.currentTimeMillis()).apply()
                    update(this@AgentNotice, board)
                }
            } catch (e: PcError) {
                if (e.status == 401) enable(this@AgentNotice, false)
            } catch (_: IOException) {
                // Do not turn loss of Wi-Fi into a new notice.
            } catch (_: GeneralSecurityException) {
                enable(this@AgentNotice, false)
            } catch (_: JSONException) {
                enable(this@AgentNotice, false)
            } finally {
                if (isActive) jobFinished(params, false)
            }
        }
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean { work?.cancel(); return false }

    companion object {
        private const val ID = 47625
        private const val CHANNEL = "agent-waits"
        fun enabled(c: Context) = c.getSystemService(JobScheduler::class.java).getPendingJob(ID) != null

        fun enable(c: Context, on: Boolean) {
            val jobs = c.getSystemService(JobScheduler::class.java)
            if (on && AgentLink.paired(c)) {
                val channel = NotificationChannel(CHANNEL, "Waiting agents", NotificationManager.IMPORTANCE_LOW).apply {
                    setSound(null, null); enableVibration(false); lockscreenVisibility = Notification.VISIBILITY_SECRET
                }
                c.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
                jobs.schedule(JobInfo.Builder(ID, ComponentName(c, AgentNotice::class.java))
                    .setPeriodic(15 * 60 * 1000L).build())
            } else {
                jobs.cancel(ID)
                c.getSystemService(NotificationManager::class.java).cancel(ID)
                AgentLink.prefs(c).edit().remove("waiting").apply()
            }
        }

        @Synchronized fun update(c: Context, board: JSONObject) {
            if (!enabled(c) || !AgentLink.paired(c)) return
            val count = if (board.has("waiting")) board.getInt("waiting") else {
                val rows = board.getJSONArray("rows")
                (0 until rows.length()).count {
                    val row = rows.getJSONObject(it)
                    row.getString("state") == "waiting" && !row.optBoolean("sent")
                }
            }
            val prefs = AgentLink.prefs(c)
            val manager = c.getSystemService(NotificationManager::class.java)
            if (count == 0 && board.optBoolean("partial")) return
            if (count == prefs.getInt("waiting", 0)) return
            if (count == 0) manager.cancel(ID) else {
                if (Build.VERSION.SDK_INT >= 33 && c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
                val open = PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java)
                    .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP), PendingIntent.FLAG_IMMUTABLE)
                manager.notify(ID, Notification.Builder(c, CHANNEL).setSmallIcon(R.drawable.voice)
                    .setContentTitle("TerpPilot").setContentText(if (count == 1) "One agent needs you" else "$count agents need you")
                    .setContentIntent(open).setAutoCancel(true).setOnlyAlertOnce(true).setLocalOnly(true)
                    .setVisibility(Notification.VISIBILITY_SECRET).build())
            }
            prefs.edit().putInt("waiting", count).apply()
        }
    }
}
