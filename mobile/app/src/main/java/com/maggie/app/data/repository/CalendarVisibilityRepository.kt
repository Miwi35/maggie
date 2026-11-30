package com.maggie.app.data.repository

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

/** What the owner unticked on the agenda: the bare ids of the hidden agendas and module lines, and the « Périodes » line. */
data class CalendarVisibility(val hidden: Set<String>, val showPeriods: Boolean)

interface CalendarVisibilityStore {
    /** `null` until a box was ever changed on this phone. */
    val visibility: Flow<CalendarVisibility?>

    suspend fun save(visibility: CalendarVisibility)
}

private val Context.calendarVisibilityDataStore: DataStore<Preferences> by preferencesDataStore(name = "calendar_visibility")

/** Kept on the device, not in the account's preferences (MAG-1071); what is hidden is stored, so a new agenda shows up ticked. */
class CalendarVisibilityRepository(private val context: Context) : CalendarVisibilityStore {

    private val hiddenKey = stringSetPreferencesKey("hidden")
    private val showPeriodsKey = booleanPreferencesKey("show_periods")

    override val visibility: Flow<CalendarVisibility?> = context.calendarVisibilityDataStore.data.map { prefs ->
        if (hiddenKey !in prefs && showPeriodsKey !in prefs) null
        else CalendarVisibility(prefs[hiddenKey] ?: emptySet(), prefs[showPeriodsKey] ?: true)
    }

    override suspend fun save(visibility: CalendarVisibility) {
        context.calendarVisibilityDataStore.edit {
            it[hiddenKey] = visibility.hidden
            it[showPeriodsKey] = visibility.showPeriods
        }
    }
}
