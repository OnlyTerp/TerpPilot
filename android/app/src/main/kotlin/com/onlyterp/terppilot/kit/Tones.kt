package com.onlyterp.terppilot.kit

import android.animation.ValueAnimator
import android.app.UiModeManager
import android.content.Context
import android.content.res.Configuration
import android.database.ContentObserver
import android.graphics.drawable.ColorDrawable
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.text.selection.LocalTextSelectionColors
import androidx.compose.foundation.text.selection.TextSelectionColors
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.Hyphens
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.LineHeightStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowInsetsControllerCompat
import terp.core.Look

/** Every colour that the app uses. TonesTest works out their contrast. */
@Immutable data class Tones(
    val dark: Boolean,
    val canvas: Color, val panel: Color, val ink: Color, val second: Color, val green: Color,
    val neutral: Color, val edge: Color, val hairline: Color, val chosen: Color,
    val ask: Color, val askFill: Color, val failed: Color, val failedFill: Color,
    val strong: Boolean = false,
) {
    /** The one main button of a page. The same day and night, by day with an edge, because lime on ivory can't be told apart. */
    val action get() = lime
    val onAction get() = deep
    val actionEdge get() = if (dark) Color.Transparent else green

    companion object {
        val lime = Color(0xFFB6FF3B); val deep = Color(0xFF0A0B09)
        val day = Tones(false, canvas = Color(0xFFF4F6EF), panel = Color.White, ink = Color(0xFF141810), second = Color(0xFF495344),
            green = Color(0xFF345F06), neutral = Color(0xFFE3E9DD), edge = Color(0xFF6C7566), hairline = Color(0xFFD9DFD3), chosen = Color(0xFFE4F6CC),
            ask = Color(0xFF804300), askFill = Color(0xFFFFF1D9), failed = Color(0xFF952C21), failedFill = Color(0xFFFFEAE6))
        val night = Tones(true, canvas = deep, panel = Color(0xFF191C17), ink = Color(0xFFF4F6F0), second = Color(0xFFBBC3B4),
            green = lime, neutral = Color(0xFF30362D), edge = Color(0xFF929D8A), hairline = Color(0xFF2A2F27), chosen = Color(0xFF2B3A12),
            ask = Color(0xFFFFB545), askFill = Color(0xFF2A2010), failed = Color(0xFFFFB4A8), failedFill = Color(0xFF351914))

        /** Black on white and white on black, and every card gets an edge that can be seen. */
        fun strong(of: Tones) = if (of.dark) of.copy(canvas = Color.Black, panel = Color.Black, ink = Color.White, second = Color(0xFFE2E8DC),
                edge = Color(0xFFC9D1C2), hairline = Color(0xFFC9D1C2), strong = true)
            else of.copy(canvas = Color.White, panel = Color.White, ink = Color.Black, second = Color(0xFF2B3327), green = Color(0xFF234200),
                edge = Color(0xFF3A4235), hairline = Color(0xFF3A4235), strong = true)

        /** The wallpaper may tint what is behind the words. A colour under which words would be hard to read is not taken. */
        fun tinted(of: Tones, canvas: Color, panel: Color, neutral: Color, chosen: Color): Tones {
            fun take(new: Color, old: Color): Color {
                val text = listOf(of.ink, of.second, of.green, of.ask, of.failed)
                return if (text.all { contrast(it, new) >= 4.5 } && contrast(of.edge, new) >= 3) new else old
            }
            return of.copy(canvas = take(canvas, of.canvas), panel = take(panel, of.panel),
                neutral = take(neutral, of.neutral), chosen = take(chosen, of.chosen))
        }

        fun contrast(a: Color, b: Color): Double {
            val (low, high) = listOf(a.luminance(), b.luminance()).sorted()
            return (high + .05) / (low + .05)
        }
    }
}

internal val LocalTones = staticCompositionLocalOf { Tones.night }
internal val tones: Tones @Composable @ReadOnlyComposable get() = LocalTones.current

/** Without a hyphen that nobody wrote: for exact words, for fields, and for lines that are made about equally long. */
internal val TextStyle.undivided get() = copy(hyphens = Hyphens.None)

/** For what a person, an app or a brain wrote: English stays in order on an Arabic page, and the other way round. */
@Composable @ReadOnlyComposable internal fun TextStyle.own(text: String): TextStyle =
    undivided.copy(textDirection = direction(text), textAlign = if (LocalLayoutDirection.current == LayoutDirection.Rtl) TextAlign.Right else TextAlign.Left)

/** Only signs and the digits 0 to 9, such as 84 ÷ 7: that runs from left to right on an Arabic page, too. Otherwise the first letter decides. */
internal fun direction(text: String) = if (sum(text)) TextDirection.Ltr else TextDirection.Content
/** The same inside of other text, and for a widget. */
internal fun level(text: String) = if (sum(text)) "\u2066$text\u2069" else text
internal fun sum(text: String) = text.any { it in '0'..'9' } && text.none { it.isLetter() || it.isDigit() && it !in '0'..'9' }

/** Sizes of the words. Nothing is smaller than 14. */
internal object Type {
    // Every line is as high as it says, the first and the last one, too. So two texts under each other have the same rhythm as the lines of one.
    private fun size(size: Int, line: Int, weight: FontWeight = FontWeight.Normal) = TextStyle(fontSize = size.sp, lineHeight = line.sp, fontWeight = weight,
        lineHeightStyle = LineHeightStyle(LineHeightStyle.Alignment.Center, LineHeightStyle.Trim.None),
        // Japanese has no spaces. A line should end between two phrases and not inside a word.
        lineBreak = LineBreak.Simple.copy(wordBreak = LineBreak.WordBreak.Phrase),
        // Only a word that is longer than a whole line is divided. Without this it breaks after any letter, and without a hyphen.
        hyphens = Hyphens.Auto)
    val big = size(32, 40, FontWeight.Bold)
    val page = size(26, 34, FontWeight.Bold)
    val group = size(18, 24, FontWeight.SemiBold)
    private val medium = size(18, 24, FontWeight.Medium)
    private val strong = medium.copy(fontWeight = FontWeight.SemiBold)
    /** Android's Arabic letters have no weight between normal and bold, and the title of a row must not be thinner than what stands below it. */
    val row get() = if (java.util.Locale.getDefault().language == "ar") strong else medium
    val quote = size(24, 32, FontWeight.SemiBold)
    val said = size(20, 28)
    val body = size(16, 24)
    val button = size(16, 22, FontWeight.SemiBold)
    val small = size(14, 20, FontWeight.Medium)
}

/** The colours for a look. [night] is what the phone itself has now. */
internal fun tonesOf(context: Context, look: Look.All, night: Boolean, phoneContrast: Boolean = wantsContrast(context)): Tones {
    val dark = when (look.theme) { Look.Theme.PHONE -> night; Look.Theme.DARK -> true; Look.Theme.LIGHT -> false }
    val plain = if (dark) Tones.night else Tones.day
    return when {
        look.strong || phoneContrast -> Tones.strong(plain)
        look.wallpaper && Build.VERSION.SDK_INT >= 31 ->
            (if (dark) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)).let {
                Tones.tinted(plain, it.surface, it.surfaceContainer, it.surfaceContainerHighest, it.secondaryContainer) }
        else -> plain
    }
}

/** The window behind the pages, and the signs in Android's bars. Call it before the first page is drawn: the phone may be light while the app is dark. */
internal fun ComponentActivity.dress(look: Look.All) {
    enableEdgeToEdge(navigationBarStyle = SystemBarStyle.auto(0, 0))
    window.isNavigationBarContrastEnforced = false     // the bar below draws its own ground
    dress(tonesOf(this, look, resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES))
}

internal fun ComponentActivity.dress(t: Tones) {
    window.setBackgroundDrawable(ColorDrawable(t.canvas.toArgb()))
    // The clock and the battery above the page have to be seen by day, too.
    WindowInsetsControllerCompat(window, window.decorView).run { isAppearanceLightStatusBars = !t.dark; isAppearanceLightNavigationBars = !t.dark }
}

/** The look for a page. Without [look] it follows the phone. */
@Composable internal fun Dressed(look: Look.All = Look.All(), phoneContrast: Boolean = wantsContrast(LocalContext.current), content: @Composable () -> Unit) {
    val context = LocalContext.current
    val night = isSystemInDarkTheme()
    val shown = remember(context, night, look.theme, look.strong || phoneContrast, look.wallpaper) { tonesOf(context, look, night, phoneContrast) }
    // Material's own parts, such as the text field, ask here.
    val scheme = remember(shown) { with(shown) {
        (if (dark) darkColorScheme() else lightColorScheme()).copy(primary = green, onPrimary = if (dark) Tones.deep else Color.White,
            surface = canvas, background = canvas, onSurface = ink, onBackground = ink, surfaceVariant = neutral, onSurfaceVariant = second,
            outline = edge, outlineVariant = hairline, error = failed, errorContainer = failedFill, onErrorContainer = failed,
            primaryContainer = chosen, onPrimaryContainer = ink, secondaryContainer = chosen, onSecondaryContainer = ink,
            surfaceContainer = panel, surfaceContainerHigh = panel, surfaceContainerHighest = neutral, surfaceContainerLow = panel, surfaceContainerLowest = panel)
    } }
    CompositionLocalProvider(LocalTones provides shown, LocalTextSelectionColors provides TextSelectionColors(shown.green, shown.green.copy(.3f))) {
        MaterialTheme(scheme) { ProvideTextStyle(Type.body.copy(color = shown.ink), content) }
    }
}

/** The phone's own wish for more contrast. Android tells apps about it from 14 on; the older switch for text is a good sign, too. */
internal fun wantsContrast(context: Context): Boolean =
    Build.VERSION.SDK_INT >= 34 && (context.getSystemService(UiModeManager::class.java)?.contrast ?: 0f) >= .5f ||
        runCatching { Settings.Secure.getInt(context.contentResolver, "high_text_contrast_enabled", 0) == 1 }.getOrDefault(false)

/** No travelling, no pulsing: the person switched animations off, or saves power. It changes while a page is open, too. */
@Composable internal fun still(): Boolean {
    val context = LocalContext.current
    fun now() = Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f ||
        Build.VERSION.SDK_INT >= 33 && !ValueAnimator.areAnimatorsEnabled()
    var still by remember(context) { mutableStateOf(now()) }
    DisposableEffect(context) {
        val observer = object : ContentObserver(Handler(Looper.getMainLooper())) { override fun onChange(selfChange: Boolean) { still = now() } }
        context.contentResolver.registerContentObserver(Settings.Global.getUriFor(Settings.Global.ANIMATOR_DURATION_SCALE), false, observer)
        // Saving power stops animations without touching the setting.
        val power = if (Build.VERSION.SDK_INT >= 33) ValueAnimator.DurationScaleChangeListener { still = now() }.also(ValueAnimator::registerDurationScaleChangeListener) else null
        still = now()
        onDispose {
            context.contentResolver.unregisterContentObserver(observer)
            if (Build.VERSION.SDK_INT >= 33) power?.let(ValueAnimator::unregisterDurationScaleChangeListener)
        }
    }
    return still
}
