package com.maggie.app.ui.screens.cookbook.ingredients

import com.maggie.app.data.model.CookbookUnit
import com.maggie.app.data.model.Ingredient
import com.maggie.app.data.model.ProductCategory
import com.maggie.app.data.model.formatQuantity
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.encodeToJsonElement
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

const val DEFAULT_PIECE_GRAMS = 100f
const val PIECE_STEP_GRAMS = 10f

/** What the ingredient sheet holds while the owner types; the four values stay text so « 1, » is not rounded. */
data class IngredientDraft(
    val name: String = "",
    val category: ProductCategory = ProductCategory.OTHER,
    val defaultUnit: CookbookUnit? = null,
    val pieceWeightGrams: Float? = null,
    val kcal: String = "",
    val protein: String = "",
    val carbs: String = "",
    val fat: String = "",
    val ciqualAlimCode: String? = null,
) {
    /** The sentence to show when the sheet cannot be saved as it is, null when it can. */
    fun problem(): String? = when {
        name.isBlank() -> "Le nom de l'ingrédient est obligatoire."
        listOf(kcal, protein, carbs, fat).any { it.isNotBlank() && parseDecimal(it) == null } ->
            "Une valeur nutritionnelle n'est pas un nombre."
        else -> null
    }

    companion object {
        fun from(ingredient: Ingredient) = IngredientDraft(
            name = ingredient.name,
            category = ingredient.category,
            defaultUnit = ingredient.defaultUnit,
            pieceWeightGrams = ingredient.pieceWeightGrams,
            kcal = ingredient.kcalPer100g.asText(),
            protein = ingredient.proteinPer100g.asText(),
            carbs = ingredient.carbsPer100g.asText(),
            fat = ingredient.fatPer100g.asText(),
            ciqualAlimCode = ingredient.ciqualAlimCode,
        )
    }
}

private fun Float?.asText(): String = this?.let { formatQuantity(it) }.orEmpty()

/** « 1,2 » and « 1.2 » both: the French keyboard types a comma. Null when blank or not a number. */
fun parseDecimal(text: String): Float? = text.trim().replace(',', '.').toFloatOrNull()

/** One more or one less step of ten grams for a piece, never under ten; an unknown weight lands on 100 g at the first step, either way. */
fun pieceStep(grams: Float?, delta: Int): Float =
    if (grams == null) DEFAULT_PIECE_GRAMS else (grams + delta * PIECE_STEP_GRAMS).coerceAtLeast(PIECE_STEP_GRAMS)

private inline fun <reified T : Any> encode(value: T?): JsonElement =
    if (value == null) JsonNull else Json.encodeToJsonElement(value)

/** The API's spelling of an enum value (`piece`, `produce`…). */
internal inline fun <reified T : Enum<T>> wireName(value: T): String = Json.encodeToJsonElement(value).jsonPrimitive.content

/** The merge-patch that turns [before] into [draft]: only the fields that changed, in the API's spelling. */
fun ingredientPatch(before: Ingredient, draft: IngredientDraft): JsonObject = buildJsonObject {
    if (draft.name.trim() != before.name) put("name", draft.name.trim())
    if (draft.category != before.category) put("category", encode(draft.category))
    if (draft.defaultUnit != before.defaultUnit) put("defaultUnit", encode(draft.defaultUnit))
    if (draft.pieceWeightGrams != before.pieceWeightGrams) put("pieceWeightGrams", draft.pieceWeightGrams)
    if (parseDecimal(draft.kcal) != before.kcalPer100g) put("kcalPer100g", parseDecimal(draft.kcal))
    if (parseDecimal(draft.protein) != before.proteinPer100g) put("proteinPer100g", parseDecimal(draft.protein))
    if (parseDecimal(draft.carbs) != before.carbsPer100g) put("carbsPer100g", parseDecimal(draft.carbs))
    if (parseDecimal(draft.fat) != before.fatPer100g) put("fatPer100g", parseDecimal(draft.fat))
}
