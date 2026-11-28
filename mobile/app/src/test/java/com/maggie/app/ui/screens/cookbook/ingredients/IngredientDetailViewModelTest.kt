package com.maggie.app.ui.screens.cookbook.ingredients

import com.maggie.app.data.api.IngredientCreateRequest
import com.maggie.app.data.model.CookbookUnit
import com.maggie.app.data.model.Ingredient
import com.maggie.app.data.model.ProductCategory
import com.maggie.app.data.repository.IngredientRepository
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.JsonObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class IngredientDetailViewModelTest {
    private val repository = mockk<IngredientRepository>()
    private val abricot = Ingredient("1", "Abricot", CookbookUnit.PIECE, ProductCategory.PRODUCE, kcalPer100g = 48f)

    @Before
    fun setUp() {
        Dispatchers.setMain(StandardTestDispatcher())
        coEvery { repository.getIngredient("1") } returns Result.success(abricot)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun `load fills the draft`() = runTest {
        val viewModel = IngredientDetailViewModel("1", repository)
        advanceUntilIdle()

        assertEquals(abricot, viewModel.uiState.value.original)
        assertEquals(IngredientDraft.from(abricot), viewModel.uiState.value.draft)
        assertFalse(viewModel.uiState.value.isLoading)
    }

    @Test
    fun `save sends the patch and is done`() = runTest {
        coEvery { repository.updateIngredient("1", any()) } returns Result.success(abricot)
        val viewModel = IngredientDetailViewModel("1", repository)
        advanceUntilIdle()

        viewModel.edit { it.copy(kcal = "50") }
        viewModel.save()
        advanceUntilIdle()

        coVerify { repository.updateIngredient("1", match<JsonObject> { it.keys == setOf("kcalPer100g") }) }
        assertTrue(viewModel.uiState.value.done)
    }

    @Test
    fun `save failure keeps the sheet with an error`() = runTest {
        coEvery { repository.updateIngredient("1", any()) } returns Result.failure(IllegalStateException("Refusé"))
        val viewModel = IngredientDetailViewModel("1", repository)
        advanceUntilIdle()

        viewModel.edit { it.copy(name = "Abricot sec") }
        viewModel.save()
        advanceUntilIdle()

        assertFalse(viewModel.uiState.value.done)
        assertFalse(viewModel.uiState.value.saving)
        assertEquals("Refusé", viewModel.uiState.value.error)
    }

    @Test
    fun `create posts and is done`() = runTest {
        coEvery { repository.createIngredient(any()) } returns Result.success(abricot)
        val viewModel = IngredientDetailViewModel(null, repository)
        advanceUntilIdle()

        viewModel.save()
        assertNotNull(viewModel.uiState.value.error)

        viewModel.edit { it.copy(name = " Abricot ", defaultUnit = CookbookUnit.PIECE, kcal = "48,5") }
        viewModel.save()
        advanceUntilIdle()

        coVerify {
            repository.createIngredient(
                IngredientCreateRequest(name = "Abricot", defaultUnit = "piece", category = "other", kcalPer100g = 48.5f),
            )
        }
        assertTrue(viewModel.uiState.value.done)
    }

    @Test
    fun `delete removes and is done`() = runTest {
        coEvery { repository.deleteIngredient("1") } returns Result.success(Unit)
        val viewModel = IngredientDetailViewModel("1", repository)
        advanceUntilIdle()

        viewModel.delete()
        advanceUntilIdle()

        coVerify { repository.deleteIngredient("1") }
        assertTrue(viewModel.uiState.value.done)
    }
}
