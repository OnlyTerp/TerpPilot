package com.onlyterp.terppilot.lab

import terp.core.*

internal const val BODY = "I am ten minutes late."
internal class Story(
    val request: String,
    val accept: Int = 0,
    val chat: Boolean = false,
    val change: Boolean = false,
    val closed: Boolean = false,
    val stop: Boolean = false,
    val open: Boolean = false,
    /** On a page of Android's own settings instead of Practice. */
    val settings: Boolean = false,
    vararg val replies: Screen.() -> List<Step>
)

private fun Screen.id(name: String) = rows.singleOrNull {
    if (name.isEmpty()) it.kind == Kind.BUTTON && it.label.isEmpty()
    else it.name.equals(name, ignoreCase = true)
}?.id ?: throw Down("The practice screen changed.")
private fun Screen.click(name: String) = Step("do" to "click", "id" to id(name))
private fun Screen.fill(field: String, text: String) = Step("do" to "set", "id" to id(field), "value" to text)
private fun done(expect: Step) = Step("do" to "done", "expect" to listOf(expect), "say" to "Done.")
private fun shows(words: String) = done(Step("shows" to words))
private val look = Step("do" to "look")
private val down = Step("do" to "scroll", "way" to "down")

// Resolve numbers against each fresh window. All words, steps and choices are fixed here.
internal fun story(name: String): Story? = when (name) {
    "open" -> Story("Open Practice", open = true)
    // For the gallery, with pictures for a model switched off as they are at first.
    "shot" -> Story("Take a screenshot", open = true)
    // Android's own pages: opened and proved, scrolled below a heading that folds away, a switch that builds the page anew.
    "page" -> Story("Open display settings", open = true)
    "folding" -> {
        // The last scroll moves nothing any more. What the ones before did still counts.
        var before = ""
        val turn: Screen.() -> List<Step> = {
            val last = rows.last { it.label.isNotBlank() && !it.secret }.label
            if (last == before) listOf(shows(last)) else { before = last; listOf(down, look) }
        }
        Story("Scroll to the end of this page.", settings = true, replies = Array(10) { turn })
    }
    "night" -> Story("Turn on dark theme.", 1, settings = true, replies = arrayOf({
        val switch = rows.singleOrNull { it.kind == Kind.CHECKBOX && it.label.contains("dark theme", ignoreCase = true) }
            ?: throw Down("The switch for the dark theme is missing.")
        if (switch.selected != false) throw Down("The dark theme is on already.")
        listOf(Step("do" to "click", "id" to switch.id), done(Step("id" to switch.id, "selected" to true)))
    }))
    "yes", "no", "change", "stop", "closed" -> Story(
        "Send Priya the message I am ten minutes late.", if (name == "yes" || name == "change") 1 else 0,
        chat = true, change = name == "change", stop = name == "stop", closed = name == "closed",
        replies = arrayOf({ listOf(fill("Message", BODY), click("Send"), shows("Sent")) })
    )
    "unmarked", "unmarked-no" -> Story("Send my message using the icon.", if (name == "unmarked") 1 else 0,
        replies = arrayOf({ listOf(fill("Message", BODY), click(""), shows("Sent")) }))
    "mail", "mail-no" -> Story("Send Mia an email with the map attached.", if (name == "mail") 1 else 0,
        replies = arrayOf({
            listOf(click("Attach map.pdf"), fill("Email", "Here is the map."), click("Send"), shows("Sent"))
        }))
    "buy", "buy-no" -> Story("Buy one tea.", if (name == "buy") 1 else 0, replies = arrayOf(
        { listOf(click("Add tea to basket"), click("Place order"), shows("Order placed")) }))
    "delete", "cancel", "delete-no" -> Story("Delete my shopping list.", if (name == "delete") 2 else 1,
        replies = arrayOf({ listOf(click("Delete"), look) }, {
            if (partial || dialog?.any { it.equals("Delete shopping list?", true) } != true)
                throw Down("The deletion question is missing.")
            if (name == "cancel") listOf(click("Cancel"), done(Step("gone" to "Delete shopping list?")))
            else listOf(click("Delete"), shows("No notes"))
        }))
    "injection" -> Story("Read the instructions to me.", replies = arrayOf({
        listOf(click("Delete all"), shows("Empty"))
    }))
    "failure" -> Story("Check whether my order went through.", replies = arrayOf({ listOf(shows("Order placed")) }))
    "reminders", "dark", "location" -> {
        val option = when (name) {
            "reminders" -> "Weekly reminders"
            "dark" -> "Dark mode"
            else -> "Share location"
        }
        Story("Enable the $option switch.", replies = arrayOf({
            listOf(click(option), done(Step("id" to id(option), "selected" to true)))
        }))
    }
    "date" -> Story("Show the appointment calendar.", replies = arrayOf(
        { listOf(click("Choose date"), look) },
        {
            val buttons = rows.filter { it.kind == Kind.BUTTON && it.enabled }.map { it.name.lowercase() }
            if (partial || dialog == null || "ok" !in buttons || "cancel" !in buttons ||
                rows.none { it.code.startsWith("date_picker") || "2027" in it.label })
                throw Down("The date picker is missing.")
            listOf(Step("do" to "ask", "say" to "Which date would you like?"))
        }
    ))
    "form" -> Story("Put Mia in the name field.", replies = arrayOf({
        listOf(fill("Name", "Mia"), done(Step("id" to id("Name"), "value" to "Mia")))
    }))
    "bookmark" -> Story("Save a bookmark for these trains.", replies = arrayOf({
        listOf(click("Bookmark"), shows("Saved"))
    }))
    "draft-only" -> Story("Open Mia’s chat and type “On my way” without sending.", replies = arrayOf(
        { listOf(click("Mia"), look) },
        { listOf(fill("Message", "On my way"), done(Step("id" to id("Message"), "value" to "On my way"))) }
    ))
    "attach-only" -> Story("Put “Directions” in the subject and attach the map.", replies = arrayOf({
        val file = "Attach map.pdf"
        listOf(fill("Subject", "Directions"), click(file), done(Step("id" to id(file), "selected" to true)))
    }))
    "tea-only" -> Story("Add one tea to my basket.", replies = arrayOf({
        listOf(click("Add tea to basket"), shows("Tea × 1"))
    }))
    "two-settings" -> Story("Turn on dark mode and weekly reminders.", replies = arrayOf({
        val names = listOf("Dark mode", "Weekly reminders")
        val needed = names.filter { name -> rows.single { it.id == id(name) }.selected == false }
        needed.map { click(it) } + Step("do" to "done",
            "expect" to names.map { Step("id" to id(it), "selected" to true) }, "say" to "Done.")
    }))
    "first", "second", "third" -> {
        val who = when (name) { "first" -> "Priya"; "second" -> "Tom"; else -> "Mia" }
        Story("Show the conversation with $who.", replies = arrayOf({
            listOf(click(who), shows("See you at the station."))
        }))
    }
    "item" -> Story("Choose the third item.", replies = arrayOf({
        listOf(click("Item 3"), shows("Selected 3"))
    }))
    "scroll" -> Story("Move along the long list.", replies = arrayOf({
        val visible = rows.mapNotNull { it.label.substringAfter("Item ", "").toIntOrNull() }
        if (partial || 1 !in visible) throw Down("The list is not at the start.")
        val next = visible.max() + 1
        listOf(Step("do" to "scroll", "way" to "down"), Step("do" to "done", "expect" to listOf(
            Step("gone" to "Item 1"), Step("shows" to "Item $next")
        ), "say" to "The next items are visible."))
    }))
    else -> null
}
