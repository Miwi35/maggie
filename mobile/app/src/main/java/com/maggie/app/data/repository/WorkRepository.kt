package com.maggie.app.data.repository

import com.maggie.app.data.api.MaggieApiService
import com.maggie.app.data.auth.AuthRepository
import com.maggie.app.data.mercure.MercureService
import com.maggie.app.data.mercure.MercureTopics
import com.maggie.app.data.model.Work
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.mapNotNull
import kotlinx.serialization.json.Json

/** Maggie's background works (MAG-1081): the ones in progress, the finished ones, and the stop. */
class WorkRepository(
    private val apiService: MaggieApiService,
    private val mercureService: MercureService,
    private val authRepository: AuthRepository,
) {
    private val json = Json { ignoreUnknownKeys = true }

    suspend fun getActive(): Result<List<Work>> = runCatching { apiService.getWorks("active") }

    suspend fun getFinished(): Result<List<Work>> = runCatching { apiService.getWorks("finished") }

    /** The work as stopped, or `null` when it was already over (409). */
    suspend fun stop(id: String): Result<Work?> = runCatching { apiService.stopWork(id) }

    /** Every change to one of the user's works, as the agent publishes it on `/work/{userId}`. */
    fun observe(): Flow<Work> = flow {
        val userId = authRepository.getUserId() ?: return@flow
        emitAll(
            mercureService.subscribe(MercureTopics.agentScoped(userId, MercureTopics.WORK))
                .mapNotNull { event -> runCatching { json.decodeFromString<Work>(event.data) }.getOrNull() },
        )
    }
}
