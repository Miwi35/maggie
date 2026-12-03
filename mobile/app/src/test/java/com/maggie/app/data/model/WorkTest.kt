package com.maggie.app.data.model

import java.time.Instant
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class WorkTest {

    private val paris = ZoneId.of("Europe/Paris")
    private val now = Instant.parse("2026-12-03T10:00:00Z")

    private fun work(vararg done: Boolean) = Work(
        id = "w",
        steps = done.mapIndexed { i, d -> WorkStep("étape ${i + 1}", d) },
    )

    @Test
    fun `stepsLine counts the done steps`() {
        assertEquals("2 étapes sur 4", work(true, true, false, false).stepsLine())
        assertEquals("1 étape sur 2", work(true, false).stepsLine())
        assertEquals("0 étape sur 2", work(false, false).stepsLine())
        assertNull(work().stepsLine())
    }

    @Test
    fun `the steps detail names the done ones`() {
        assertEquals("2 sur 3 · étape 1, étape 2", work(true, true, false).stepsDetail())
        assertEquals("0 sur 1", work(false).stepsDetail())
    }

    @Test
    fun `the relative date says demain, hier or the day`() {
        assertEquals("demain 9:00", Work.upcomingLabel("2026-12-04T09:00:00+01:00", now, paris))
        assertEquals("aujourd'hui 14:30", Work.upcomingLabel("2026-12-03T14:30:00+01:00", now, paris))
        assertEquals("hier", Work.pastLabel("2026-12-02T08:00:00+01:00", now, paris))
        assertEquals("ven. 27 nov.", Work.pastLabel("2026-11-27T08:00:00+01:00", now, paris))
        assertNull(Work.pastLabel(null, now, paris))
    }

    @Test
    fun `the finished line ends with the question waiting only when there is one`() {
        val done = Work(id = "w", status = Work.STATUS_DONE, finishedAt = "2026-12-02T08:00:00+01:00", report = "Menus faits")
        assertEquals("hier · Menus faits", done.finishedLine(now, paris))
        assertEquals("hier · Menus faits · 1 question en attente", done.copy(question = "Quel jour ?").finishedLine(now, paris))
    }

    @Test
    fun `the activity falls back to the title`() {
        assertEquals("Courses", Work(id = "w", title = "Courses").activity)
        assertEquals("Je compare", Work(id = "w", title = "Courses", now = "Je compare").activity)
    }
}
