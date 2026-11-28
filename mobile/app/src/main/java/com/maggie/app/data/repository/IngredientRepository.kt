package com.maggie.app.data.repository

import com.maggie.app.data.api.IngredientCreateRequest
import com.maggie.app.data.api.MaggieApiService
import com.maggie.app.data.model.Ingredient
import kotlinx.serialization.json.JsonObject

class IngredientRepository(
    private val apiService: MaggieApiService,
) {
    suspend fun getIngredients(): Result<List<Ingredient>> = runCatching {
        apiService.getIngredients()
    }

    suspend fun createIngredient(request: IngredientCreateRequest): Result<Ingredient> = runCatching {
        apiService.createIngredient(request)
    }

    suspend fun getIngredient(id: String): Result<Ingredient> = runCatching {
        apiService.getIngredient(id)
    }

    suspend fun updateIngredient(id: String, fields: JsonObject): Result<Ingredient> = runCatching {
        apiService.updateIngredient(id, fields)
    }

    suspend fun deleteIngredient(id: String): Result<Unit> = runCatching {
        apiService.deleteIngredient(id)
    }
}
