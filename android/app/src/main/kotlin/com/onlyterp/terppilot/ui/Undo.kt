package com.onlyterp.terppilot.ui

import terp.core.Look
import terp.core.Settings

private fun <T> back(now: T, before: T, after: T) = if (before == after) now else before

/** Of a list only what was put in or taken out. */
private fun back(now: Set<String>, before: Set<String>, after: Set<String>) = now - (after - before) + (before - after)

/** Takes back what changed from [before] to [after]. What was changed since then stays, such as a bubble that somebody moved meanwhile. */
internal fun Look.All.back(before: Look.All, after: Look.All) = copy(
    theme = back(theme, before.theme, after.theme),
    wallpaper = back(wallpaper, before.wallpaper, after.wallpaper),
    strong = back(strong, before.strong, after.strong),
    menus = back(menus, before.menus, after.menus),
    right = back(right, before.right, after.right),
    height = back(height, before.height, after.height),
    size = back(size, before.size, after.size),
    fade = back(fade, before.fade, after.fade),
    tuck = back(tuck, before.tuck, after.tuck),
    away = back(away, before.away, after.away),
    sounds = back(sounds, before.sounds, after.sounds),
    answers = back(answers, before.answers, after.answers),
    names = back(names, before.names, after.names),
    hidden = back(hidden, before.hidden, after.hidden),
    step = back(step, before.step, after.step),
    showBubble = back(showBubble, before.showBubble, after.showBubble),
)

internal fun Settings.All.back(before: Settings.All, after: Settings.All) = copy(
    brain = back(brain, before.brain, after.brain),
    planEffort = back(planEffort, before.planEffort, after.planEffort),
    planFast = back(planFast, before.planFast, after.planFast),
    planLevels = back(planLevels, before.planLevels, after.planLevels),
    second = back(second, before.second, after.second),
    handsFree = back(handsFree, before.handsFree, after.handsFree),
    earsModel = back(earsModel, before.earsModel, after.earsModel),
    address = back(address, before.address, after.address),
    model = back(model, before.model, after.model),
    sees = back(sees, before.sees, after.sees),
    pictures = back(pictures, before.pictures, after.pictures),
    nearEars = back(nearEars, before.nearEars, after.nearEars),
    earsAddress = back(earsAddress, before.earsAddress, after.earsAddress),
    voiceAddress = back(voiceAddress, before.voiceAddress, after.voiceAddress),
    speaks = back(speaks, before.speaks, after.speaks),
    language = back(language, before.language, after.language),
    historyDays = back(historyDays, before.historyDays, after.historyDays),
    welcomed = back(welcomed, before.welcomed, after.welcomed),
)
