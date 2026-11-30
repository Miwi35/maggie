package com.maggie.app.ui.screens.cookbook.ingredients

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.maggie.app.data.model.CookbookUnit
import com.maggie.app.data.model.Ingredient
import com.maggie.app.data.model.ProductCategory
import com.maggie.app.screentest.ScreenRule
import com.maggie.app.ui.UiTags
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The ingredient sheet (MAG-1058): its source row, the « Sans valeurs » card, the piece weight, the deletion. */
@RunWith(AndroidJUnit4::class)
class IngredientDetailScreenTest {

    @get:Rule
    val compose = ScreenRule()

    private val ciqual = Ingredient(
        "1", "Abricot", CookbookUnit.PIECE, ProductCategory.PRODUCE,
        kcalPer100g = 48f, pieceWeightGrams = 40f, ciqualAlimCode = "13001",
    )
    private val bare = Ingredient("2", "Sel", CookbookUnit.G, ProductCategory.CONDIMENT)

    private fun show(
        ingredient: Ingredient?,
        onDelete: () -> Unit = {},
        onEdit: ((IngredientDraft) -> IngredientDraft) -> Unit = {},
    ) {
        compose.setContent {
            IngredientDetailScreen(
                state = IngredientDetailUiState(
                    original = ingredient,
                    draft = ingredient?.let(IngredientDraft::from) ?: IngredientDraft(),
                ),
                onEdit = onEdit,
                onSave = {},
                onDelete = onDelete,
                onBack = {},
            )
        }
    }

    @Test
    fun `ciqual ingredient shows the source row`() {
        show(ciqual)

        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_SOURCE).assertIsDisplayed()
        compose.onNodeWithText("Ciqual").assertIsDisplayed()
        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_KCAL).assertIsDisplayed()
    }

    @Test
    fun `ingredient without values shows the orange card instead of the grid`() {
        show(bare)

        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_NO_VALUES).assertIsDisplayed()
        compose.onNodeWithText("Non compté dans les recettes").assertIsDisplayed()
        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_KCAL).assertDoesNotExist()
        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_SOURCE).assertDoesNotExist()
    }

    @Test
    fun `piece weight only for the piece unit`() {
        var edited: IngredientDraft? = null
        show(ciqual, onEdit = { edited = it(IngredientDraft.from(ciqual)) })

        compose.onNodeWithText("1 pièce ≈ 40 g").assertIsDisplayed()
        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_PIECE_PLUS).performClick()
        assertEquals(50f, edited?.pieceWeightGrams)
    }

    @Test
    fun `unknown piece weight reads non renseigné`() {
        var edited: IngredientDraft? = null
        val sansPoids = ciqual.copy(pieceWeightGrams = null)
        show(sansPoids, onEdit = { edited = it(IngredientDraft.from(sansPoids)) })

        compose.onNodeWithText("Non renseigné").assertIsDisplayed()
        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_PIECE_PLUS).performClick()
        assertEquals(100f, edited?.pieceWeightGrams)
    }

    @Test
    fun `no piece weight for another unit`() {
        show(bare)

        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_PIECE).assertDoesNotExist()
    }

    @Test
    fun `delete asks for confirmation`() {
        var deleted = false
        show(ciqual, onDelete = { deleted = true })

        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_MENU).performClick()
        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_DELETE).performClick()
        assertTrue(!deleted)
        compose.onNodeWithText("Supprimer « Abricot » ?").assertIsDisplayed()

        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_DELETE_CONFIRM).performClick()
        assertTrue(deleted)
    }

    @Test
    fun `creation opens empty with no menu`() {
        show(null)

        compose.onNodeWithText("Nouvel ingrédient").assertIsDisplayed()
        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_MENU).assertDoesNotExist()
        compose.onNodeWithTag(UiTags.INGREDIENT_SHEET_KCAL).assertIsDisplayed()
    }
}
