package terp.core

import org.junit.Assert.assertEquals
import org.junit.Test

class SystemAppSynonymsTest {
    private val google = AppInfo("Dialer", "com.google.android.dialer")
    private val samsung = AppInfo("Phone", "com.samsung.android.dialer")

    @Test fun phoneFindsGoogleDialer() {
        assertEquals(listOf(google), Words.apps("Phone", listOf(google)))
    }

    @Test fun dialerFindsSamsungPhone() {
        assertEquals(listOf(samsung), Words.apps("Dialer", listOf(samsung)))
    }

    @Test fun smsAndTextsFindGoogleMessages() {
        val apps = listOf(AppInfo("Messages", "com.google.android.apps.messaging"))
        assertEquals(apps, Words.apps("SMS", apps))
        assertEquals(apps, Words.apps("Texts", apps))
    }

    @Test fun localPhoneLabelWinsOverDialerSynonym() {
        val phone = AppInfo("Phone", "com.custom.voip")
        assertEquals(listOf(phone), Words.apps("Phone", listOf(google, phone)))
    }

    @Test fun diallerKeepsBothSystemDialersForClarificationWithoutADefault() {
        val thirdParty = AppInfo("Dialer", "com.custom.dialer")
        assertEquals(listOf(google, samsung), Words.apps("Dialler", listOf(google, thirdParty, samsung)))
    }
}
