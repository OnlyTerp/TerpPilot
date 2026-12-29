package com.onlyterp.terppilot

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import kotlinx.coroutines.*

/** Expire history even when nobody opens the app. Android can defer the daily run. */
class HistoryCleanup : JobService() {
    private var work: Job? = null

    override fun onStartJob(params: JobParameters): Boolean {
        work = CoroutineScope(Dispatchers.Main).launch {
            val retry = withContext(Dispatchers.IO) {
                runCatching { Terp.here.history.removeExpired() }.isFailure
            }
            jobFinished(params, retry)
        }
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean {
        work?.cancel()
        return true
    }

    companion object {
        private const val JOB = 1

        @Synchronized fun schedule(app: Terp) {
            val jobs = app.getSystemService(JobScheduler::class.java)
            val pending = jobs.getPendingJob(JOB)
            if (app.history.days == 0) {
                if (pending != null) jobs.cancel(JOB)
            } else if (pending == null) {
                val job = JobInfo.Builder(JOB, ComponentName(app, HistoryCleanup::class.java))
                    .setPeriodic(86_400_000L)
                    .setPersisted(true)
                    .build()
                jobs.schedule(job)
            }
        }
    }
}
