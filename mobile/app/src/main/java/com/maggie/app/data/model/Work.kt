package com.maggie.app.data.model

import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlinx.serialization.Serializable

@Serializable
data class WorkStep(
    val label: String = "",
    val done: Boolean = false,
)

/**
 * A complex request Maggie runs in the background (`agent/app/db/work_model.py`, MAG-1081): the
 * activity line of the chat and the cards of Maggie › Travaux read it.
 */
@Serializable
data class Work(
    val id: String,
    val title: String = "",
    val status: String = STATUS_RUNNING,
    val now: String? = null,
    val steps: List<WorkStep> = emptyList(),
    val waitingFor: String? = null,
    val nextCheck: String? = null,
    val report: String? = null,
    val question: String? = null,
    val answerMessageId: String? = null,
    val createdAt: String? = null,
    val finishedAt: String? = null,
) {
    val isActive: Boolean get() = status == STATUS_RUNNING || status == STATUS_WAITING
    val isWaiting: Boolean get() = status == STATUS_WAITING

    /** « 2 étapes sur 4 », or `null` when the work has no steps yet. */
    fun stepsLine(): String? {
        if (steps.isEmpty()) return null
        val done = steps.count { it.done }
        return "$done ${if (done > 1) "étapes" else "étape"} sur ${steps.size}"
    }

    /** « menus faits, liste faite »: the labels of the steps that are done. */
    fun doneLabels(): String = steps.filter { it.done }.joinToString(", ") { it.label }

    /** « 2 sur 4 · menus faits, liste faite », or `null` without steps. */
    fun stepsDetail(): String? {
        if (steps.isEmpty()) return null
        val done = steps.count { it.done }
        return listOf("$done sur ${steps.size}", doneLabels()).filter { it.isNotBlank() }.joinToString(" · ")
    }

    /** « hier · {report} · 1 question en attente »: the last part only when the work left a question. */
    fun finishedLine(now: Instant = Instant.now(), zone: ZoneId = PARIS): String =
        listOfNotNull(
            pastLabel(finishedAt, now, zone),
            report?.takeIf { it.isNotBlank() },
            "1 question en attente".takeIf { !question.isNullOrBlank() },
        ).joinToString(" · ")

    /** The first line of the activity line: what Maggie is doing, the title as a fallback. */
    val activity: String get() = now?.takeIf { it.isNotBlank() } ?: title

    companion object {
        const val STATUS_RUNNING = "running"
        const val STATUS_WAITING = "waiting"
        const val STATUS_DONE = "done"
        const val STATUS_STOPPED = "stopped"
        const val STATUS_FAILED = "failed"

        private val PARIS = ZoneId.of("Europe/Paris")
        private val FRENCH = Locale.FRENCH
        private val DAY = DateTimeFormatter.ofPattern("EEE d MMM", FRENCH)
        private val HOUR = DateTimeFormatter.ofPattern("H:mm", FRENCH)

        /** « demain 9:00 », « aujourd'hui 14:30 » or « ven. 27 nov. 9:00 ». */
        fun upcomingLabel(iso: String?, now: Instant = Instant.now(), zone: ZoneId = PARIS): String? {
            val at = parse(iso) ?: return null
            val local = at.atZone(zone)
            return "${dayLabel(local.toLocalDate().toEpochDay() - now.atZone(zone).toLocalDate().toEpochDay(), local)} ${HOUR.format(local)}"
        }

        /** « hier », « aujourd'hui » or « ven. 27 nov. ». */
        fun pastLabel(iso: String?, now: Instant = Instant.now(), zone: ZoneId = PARIS): String? {
            val at = parse(iso) ?: return null
            val local = at.atZone(zone)
            return dayLabel(local.toLocalDate().toEpochDay() - now.atZone(zone).toLocalDate().toEpochDay(), local)
        }

        private fun dayLabel(offset: Long, local: java.time.ZonedDateTime): String = when (offset) {
            0L -> "aujourd'hui"
            1L -> "demain"
            -1L -> "hier"
            else -> DAY.format(local)
        }

        private fun parse(iso: String?): Instant? =
            iso?.let { runCatching { java.time.OffsetDateTime.parse(it).toInstant() }.getOrNull() }
    }
}
