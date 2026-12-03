package com.maggie.app.ui.screens.work

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.maggie.app.data.model.Work
import com.maggie.app.data.repository.WorkRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.launch

data class WorkUiState(
    val active: List<Work> = emptyList(),
    val finished: List<Work> = emptyList(),
    val isLoading: Boolean = false,
    val error: String? = null,
)

/** Maggie › Travaux (MAG-1094): the works in progress as cards, the finished ones below, kept fresh by Mercure. */
class WorkViewModel(
    private val workRepository: WorkRepository,
) : ViewModel() {

    private val live = mutableMapOf<String, Work>()
    private val _uiState = MutableStateFlow(WorkUiState())
    val uiState: StateFlow<WorkUiState> = _uiState

    init {
        refresh()
        subscribe()
    }

    fun refresh() {
        viewModelScope.launch { load() }
    }

    private suspend fun load() {
        _uiState.value = _uiState.value.copy(isLoading = true, error = null)
        try {
            val active = workRepository.getActive().getOrThrow()
            val finished = workRepository.getFinished().getOrThrow()
            // What the stream said while the snapshot was in flight is fresher than the snapshot.
            _uiState.value = live.values.fold(WorkUiState(active = active, finished = finished), ::fold)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            _uiState.value = _uiState.value.copy(error = e.message, isLoading = false)
        }
    }

    private fun subscribe() {
        viewModelScope.launch {
            workRepository.observe()
                .catch { /* SSE reconnects automatically */ }
                .collect { apply(it) }
        }
    }

    private fun apply(work: Work) {
        live[work.id] = work
        _uiState.value = fold(_uiState.value, work)
    }

    /** A work in progress is a card; one that ended moves to the top of the finished ones. */
    private fun fold(state: WorkUiState, work: Work): WorkUiState {
        val active = state.active.filterNot { it.id == work.id }
        val finished = state.finished.filterNot { it.id == work.id }
        return if (work.isActive) {
            val known = state.active.any { it.id == work.id }
            state.copy(
                active = if (known) state.active.map { if (it.id == work.id) work else it } else active + work,
                finished = finished,
            )
        } else {
            state.copy(active = active, finished = listOf(work) + finished)
        }
    }

    /** « Arrêter »: the card leaves « En cours »; a 409 (already over) removes it without an error. */
    fun stop(id: String) {
        viewModelScope.launch {
            workRepository.stop(id)
                .onSuccess { stopped ->
                    if (stopped != null) {
                        apply(stopped)
                    } else {
                        _uiState.value = _uiState.value.copy(active = _uiState.value.active.filterNot { it.id == id })
                        workRepository.getFinished().onSuccess { _uiState.value = _uiState.value.copy(finished = it) }
                    }
                }
                .onFailure { _uiState.value = _uiState.value.copy(error = it.message) }
        }
    }
}
