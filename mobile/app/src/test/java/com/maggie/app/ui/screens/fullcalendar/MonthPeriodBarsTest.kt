package com.maggie.app.ui.screens.fullcalendar

import com.maggie.app.data.model.Period
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class MonthPeriodBarsTest {

    private val week1 = LocalDate.of(2026, 11, 23)
    private val week2 = week1.plusWeeks(1)

    private fun days(id: String, first: LocalDate, lastIncluded: LocalDate) =
        Period(id = id, name = id, allDay = true, startDate = first.toString(), endDate = lastIncluded.plusDays(1).toString())

    @Test
    fun `a period crossing a week edge gives two open bars`() {
        val period = days("garde", week1.plusDays(5), week2.plusDays(1))

        val first = monthPeriodBars(listOf(period), week1).single()
        val second = monthPeriodBars(listOf(period), week2).single()

        assertEquals(5, first.startCol)
        assertEquals(2, first.span)
        assertFalse(first.openStart)
        assertTrue(first.openEnd)
        assertEquals(0, second.startCol)
        assertEquals(2, second.span)
        assertTrue(second.openStart)
        assertFalse(second.openEnd)
    }

    @Test
    fun `overlapping periods take two lanes`() {
        val a = days("a", week1, week1.plusDays(3))
        val b = days("b", week1.plusDays(2), week1.plusDays(4))
        val c = days("c", week1.plusDays(5), week1.plusDays(6))

        val bars = monthPeriodBars(listOf(b, a, c), week1).associateBy { it.period.id }

        assertEquals(0, bars.getValue("a").lane)
        assertEquals(1, bars.getValue("b").lane)
        assertEquals(0, bars.getValue("c").lane)
    }

    @Test
    fun `an all-day period keeps its excluded end`() {
        val period = Period(id = "p", name = "p", allDay = true, startDate = week1.toString(), endDate = week1.plusDays(2).toString())

        val bar = monthPeriodBars(listOf(period), week1).single()

        assertEquals(2, bar.span)
        assertTrue(bar.showsName)
    }

    @Test
    fun `a one-day period is a bar of one cell without a name`() {
        val bar = monthPeriodBars(listOf(days("d", week1.plusDays(1), week1.plusDays(1))), week1).single()

        assertEquals(1, bar.span)
        assertFalse(bar.showsName)
    }

    @Test
    fun `a timed period covers its start and end days`() {
        val period = Period(id = "t", name = "t", startAt = "2026-11-24T09:00:00Z", endAt = "2026-11-26T15:00:00Z")

        val bar = monthPeriodBars(listOf(period), week1).single()

        assertEquals(1, bar.startCol)
        assertEquals(3, bar.span)
    }

    @Test
    fun `a period outside the week gives no bar`() {
        assertTrue(monthPeriodBars(listOf(days("x", week2, week2.plusDays(1))), week1).isEmpty())
    }

    @Test
    fun `period ending sunday morning and periods starting sunday sit on their days`() {
        val monday = LocalDate.of(2026, 11, 30)
        val laure = Period(id = "laure", name = "Garde Laure", startAt = "2026-11-27T15:00:00Z", endAt = "2026-12-06T07:00:00Z")
        val voyage = Period(id = "voyage", name = "Voyage à Martinique", allDay = true, startDate = "2026-12-06", endDate = "2026-12-20")
        val ael = Period(id = "ael", name = "Garde Ael", startAt = "2026-12-06T07:00:00Z", endAt = "2026-12-22T07:00:00Z")

        val bars = monthPeriodBars(listOf(laure, voyage, ael), monday).associateBy { it.period.id }

        assertEquals(0, bars.getValue("laure").startCol)
        assertEquals(7, bars.getValue("laure").span)
        assertTrue(bars.getValue("laure").openStart)
        assertFalse(bars.getValue("laure").openEnd)
        listOf("voyage", "ael").forEach {
            assertEquals(6, bars.getValue(it).startCol)
            assertEquals(1, bars.getValue(it).span)
            assertFalse(bars.getValue(it).openStart)
            assertTrue(bars.getValue(it).openEnd)
        }
        assertEquals(3, bars.values.map { it.lane }.toSet().size)
    }
}
