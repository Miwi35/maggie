package com.maggie.app.ui.screens.cookbook.ingredients

import com.maggie.app.data.model.CookbookUnit
import com.maggie.app.data.model.Ingredient
import com.maggie.app.data.model.ProductCategory
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class IngredientSheetTest {
    private val abricot = Ingredient(
        "1", "Abricot", CookbookUnit.PIECE, ProductCategory.PRODUCE,
        kcalPer100g = 48f, proteinPer100g = 1.4f, pieceWeightGrams = 40f,
    )

    @Test
    fun `patch holds only changed fields`() {
        val draft = IngredientDraft.from(abricot).copy(name = " Abricot sec ", kcal = "241,5", protein = "")

        val patch = ingredientPatch(abricot, draft)

        assertEquals(setOf("name", "kcalPer100g", "proteinPer100g"), patch.keys)
        assertEquals(JsonPrimitive("Abricot sec"), patch["name"])
        assertEquals(JsonPrimitive(241.5f), patch["kcalPer100g"])
        assertEquals(JsonNull, patch["proteinPer100g"])
    }

    @Test
    fun `patch empty when nothing changed`() {
        assertTrue(ingredientPatch(abricot, IngredientDraft.from(abricot)).isEmpty())
    }

    @Test
    fun `piece step never under 10`() {
        assertEquals(50f, pieceStep(40f, 1))
        assertEquals(10f, pieceStep(20f, -1))
        assertEquals(10f, pieceStep(10f, -1))
    }

    @Test
    fun `first step from an unknown weight lands on 100`() {
        assertEquals(100f, pieceStep(null, 1))
        assertEquals(100f, pieceStep(null, -1))
        assertEquals(110f, pieceStep(pieceStep(null, 1), 1))
    }

    @Test
    fun `patch omits piece weight left unknown`() {
        val sansPoids = abricot.copy(pieceWeightGrams = null)
        val draft = IngredientDraft.from(sansPoids).copy(name = "Abricot sec")

        assertEquals(setOf("name"), ingredientPatch(sansPoids, draft).keys)
    }

    @Test
    fun `decimal comma parses`() {
        assertEquals(1.2f, parseDecimal("1,2"))
        assertEquals(1.2f, parseDecimal(" 1.2 "))
        assertNull(parseDecimal(""))
        assertNull(parseDecimal("abc"))
    }
}
