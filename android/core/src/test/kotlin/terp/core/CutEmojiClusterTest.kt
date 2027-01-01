package terp.core

import org.junit.Assert.*
import org.junit.Test

class CutEmojiClusterTest {
    @Test fun aShortLabelNeverShowsOnlyPartOfAnEmoji() {
        for (sign in listOf("👍🏽", "👩‍💻", "❤️", "1️⃣")) {
            for (limit in 2..sign.length + 1) {
                assertEquals("A…", "A${sign}xyz".cut(limit))
            }
            assertEquals("A${sign}…", "A${sign}xyz".cut(sign.length + 2))
        }
    }
}
