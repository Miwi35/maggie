package com.maggie.app.ui.screens.cookbook.ingredients

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.maggie.app.data.api.IngredientCreateRequest
import com.maggie.app.data.model.Ingredient
import com.maggie.app.data.repository.IngredientRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** The ingredient sheet: [original] is null while creating; [done] says the sheet can close, the list refreshed. */
data class IngredientDetailUiState(
    val original: Ingredient? = null,
    val draft: IngredientDraft = IngredientDraft(),
    val isLoading: Boolean = false,
    val saving: Boolean = false,
    val error: String? = null,
    val done: Boolean = false,
)

/** [ingredientId] null creates a new ingredient. */
class IngredientDetailViewModel(
    private val ingredientId: String?,
    private val ingredientRepository: IngredientRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(IngredientDetailUiState(isLoading = ingredientId != null))
    val uiState: StateFlow<IngredientDetailUiState> = _uiState

    init {
        load()
    }

    fun load() {
        val id = ingredientId ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            ingredientRepository.getIngredient(id)
                .onSuccess { ingredient ->
                    _uiState.update { it.copy(original = ingredient, draft = IngredientDraft.from(ingredient), isLoading = false) }
                }
                .onFailure { e -> _uiState.update { it.copy(isLoading = false, error = e.message ?: "Le chargement a échoué.") } }
        }
    }

    fun edit(transform: (IngredientDraft) -> IngredientDraft) {
        _uiState.update { it.copy(draft = transform(it.draft), error = null) }
    }

    fun save() {
        val state = _uiState.value
        if (state.saving || state.isLoading) return
        state.draft.problem()?.let { problem ->
            _uiState.update { it.copy(error = problem) }
            return
        }
        val original = state.original
        if (original != null && ingredientPatch(original, state.draft).isEmpty()) {
            _uiState.update { it.copy(done = true) }
            return
        }
        if (original == null && ingredientId != null) return
        _uiState.update { it.copy(saving = true, error = null) }
        viewModelScope.launch {
            val result = if (original != null) {
                ingredientRepository.updateIngredient(original.id, ingredientPatch(original, state.draft))
            } else {
                ingredientRepository.createIngredient(state.draft.toCreateRequest())
            }
            result
                .onSuccess { _uiState.update { it.copy(saving = false, done = true) } }
                .onFailure { e -> _uiState.update { it.copy(saving = false, error = e.message ?: "L'enregistrement a échoué.") } }
        }
    }

    fun delete() {
        val id = _uiState.value.original?.id ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(saving = true, error = null) }
            ingredientRepository.deleteIngredient(id)
                .onSuccess { _uiState.update { it.copy(saving = false, done = true) } }
                .onFailure { e -> _uiState.update { it.copy(saving = false, error = e.message ?: "La suppression a échoué.") } }
        }
    }
}

private fun IngredientDraft.toCreateRequest() = IngredientCreateRequest(
    name = name.trim(),
    defaultUnit = defaultUnit?.let { wireName(it) },
    category = wireName(category),
    kcalPer100g = parseDecimal(kcal),
    proteinPer100g = parseDecimal(protein),
    carbsPer100g = parseDecimal(carbs),
    fatPer100g = parseDecimal(fat),
    pieceWeightGrams = pieceWeightGrams,
)
