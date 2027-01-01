package terp.core

/** The screen and the phone are one object so each test can change a single thing mid-request. */
open class FakePhone(
    override var rows: List<Row> = emptyList(),
    override var app: String = "Notes",
    override var pack: String = "example.notes",
) : Phone, Screen, Services {
    override var key = 1
    override var title = app
    override var url = ""
    override var isBrowser = false
    override var selection: String? = null
    override var partial = false
    override var closed: String? = null
    override var dialog: List<String>? = null
    override var locked = false
    override var width = 1080
    override var height = 1920
    override var keyboardOpen = false
    var focus: Int? = null
    var installed = listOf(AppInfo(app, pack))
    var front: Screen? = this
    var photo: ByteArray? = null
    /** What a screenshot for the gallery gets while [photo] is not allowed. */
    var kept: ByteArray? = null
    var details = ""
    var clipboard = ""
    var reads = 0
    var pictures = 0
    val did = mutableListOf<String>()
    val served = mutableListOf<Step>()
    var onRead: FakePhone.() -> Unit = {}
    var onPress: FakePhone.(Row) -> Unit = { r ->
        if (r.kind == Kind.CHECKBOX) replace(r.copy(selected = r.selected != true))
        if (r.kind.holdsText) focus = r.id
    }
    var onKey: FakePhone.(PhoneKey) -> Unit = {}
    var onDismiss: FakePhone.(Row) -> Unit = { r -> rows = rows.filterNot { it.id == r.id } }
    var onDraw: FakePhone.(List<List<Pair<Int, Int>>>) -> Unit = { photo = photo?.let { it + 1.toByte() } }
    var onPixels: FakePhone.(ByteArray, Box) -> Screen.PixelPatch? = { _, _ -> null }
    var onServe: FakePhone.(Step) -> String = { "" }

    fun replace(r: Row) { rows = rows.map { if (it.id == r.id) r else it } }
    override fun current() = front.takeUnless { locked }
    override fun apps() = installed
    override suspend fun open(app: String): Screen {
        did += "open $app"
        this.app = app
        key++
        return this
    }
    override suspend fun go(url: String): Screen {
        did += "go $url"
        this.url = url
        isBrowser = true
        return this
    }

    override fun read() { reads++; onRead() }
    override fun focused() = row(focus)
    override fun press(row: Row) { did += "press ${row.label}"; onPress(row) }
    override fun hold(row: Row) { did += "hold ${row.label}" }
    override fun set(row: Row, value: String, add: Boolean) {
        did += "set ${row.label}"
        if (row.kind == Kind.CHECKBOX) replace(row.copy(selected = value.toBoolean()))
        else {
            replace(row.copy(value = if (add) row.value + value else value))
            focus = row.id
        }
    }
    override fun type(text: String) {
        val r = focused() ?: throw Trouble("No cursor.")
        did += "type"
        replace(r.copy(value = r.value + text))
    }
    override fun paste(row: Row?) {
        val r = row ?: focused() ?: throw Trouble("No cursor.")
        if (!r.kind.holdsText) throw Trouble("Not a text box.")
        if (clipboard.isEmpty()) throw Trouble("Clipboard is empty.")
        did += if (row != null) "paste ${r.label}" else "paste"
        replace(r.copy(value = r.value + clipboard))
        focus = r.id
    }
    override fun key(key: PhoneKey) { did += "key ${key.word}"; onKey(key) }
    override fun scroll(way: Way, row: Row?) { did += "scroll ${way.word}" }
    override fun dismiss(row: Row) { did += "dismiss ${row.label}"; onDismiss(row) }
    override fun tap(x: Int, y: Int, long: Boolean) { did += "tap $x $y $long" }
    override fun swipe(fromX: Int, fromY: Int, toX: Int, toY: Int, ms: Long) {
        did += "swipe $fromX $fromY $toX $toY"
    }
    override fun draw(strokes: List<List<Pair<Int, Int>>>) {
        did += "draw ${strokes.size}"
        onDraw(strokes)
    }
    override suspend fun picture(keep: Boolean): ByteArray? { pictures++; return if (keep) kept ?: photo else photo }
    override fun pixels(image: ByteArray, box: Box) = onPixels(image, box)
    override fun facts() = details
    override suspend fun serve(step: Step, screen: Screen?): String {
        served += step
        return onServe(step)
    }
}
