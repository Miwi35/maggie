package com.maggie.app.ui.screens.fullcalendar

import com.maggie.app.data.model.Period
import java.time.LocalDate

/** One period on one week row of the Month view: [startCol]..[startCol] + [span] - 1 (Monday = 0), below the day numbers on [lane]. */
data class PeriodBar(
    val period: Period,
    val startCol: Int,
    val span: Int,
    val lane: Int,
    /** The period began before this week: square corner on the left. */
    val openStart: Boolean,
    /** The period goes on after this week: square corner on the right. */
    val openEnd: Boolean,
) {
    /** The name is written when the bar covers at least two days. */
    val showsName: Boolean get() = span >= 2
}

/** The bars of the week starting on [weekStart]: one per period touching it, each on the lowest free lane, apart from the events' slots. */
fun monthPeriodBars(periods: List<Period>, weekStart: LocalDate): List<PeriodBar> {
    val weekEnd = weekStart.plusDays(6)
    val ranges = periods.mapNotNull { period ->
        val first = period.firstDay ?: return@mapNotNull null
        val last = maxOf(period.lastDay ?: first, first)
        if (first > weekEnd || last < weekStart) null else Triple(period, first, last)
    }.sortedWith(
        compareBy<Triple<Period, LocalDate, LocalDate>> { it.second }
            .thenByDescending { it.third.toEpochDay() }
            .thenBy { it.first.name },
    )
    val occupied = mutableMapOf<Int, MutableSet<Int>>()
    return ranges.map { (period, first, last) ->
        val startCol = (maxOf(first, weekStart).toEpochDay() - weekStart.toEpochDay()).toInt()
        val endCol = (minOf(last, weekEnd).toEpochDay() - weekStart.toEpochDay()).toInt()
        var lane = 0
        while ((startCol..endCol).any { occupied[it]?.contains(lane) == true }) lane++
        (startCol..endCol).forEach { occupied.getOrPut(it) { mutableSetOf() }.add(lane) }
        PeriodBar(period, startCol, endCol - startCol + 1, lane, openStart = first < weekStart, openEnd = last > weekEnd)
    }
}
