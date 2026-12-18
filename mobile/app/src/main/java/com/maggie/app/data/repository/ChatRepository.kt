package com.maggie.app.data.repository

import android.util.Log
import com.maggie.app.data.api.ChatImage
import com.maggie.app.data.api.MaggieApiService
import com.maggie.app.data.local.dao.ChatMessageDao
import com.maggie.app.data.local.entity.ChatMessageEntity
import com.maggie.app.data.model.AgUiEvent
import com.maggie.app.data.model.ChatMessage
import com.maggie.app.data.model.QuestionBlock
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class ChatRepository(
    private val apiService: MaggieApiService,
    private val chatMessageDao: ChatMessageDao,
) {
    /** Reactive stream of all persisted chat messages. */
    fun observeMessages(): Flow<List<ChatMessage>> =
        chatMessageDao.observeAll().map { entities ->
            entities.map { it.toModel() }
        }

    /** Sync messages from the server (incremental: only fetch after latest local). */
    suspend fun syncMessages() {
        try {
            val latestTimestamp = chatMessageDao.getLatestTimestamp()
            val messages = apiService.getMessages(afterDate = latestTimestamp)
            if (messages.isNotEmpty()) {
                chatMessageDao.upsertAll(messages.map { ChatMessageEntity.fromModel(it) })
            }
        } catch (e: Exception) {
            Log.w(TAG, "Failed to sync messages: ${e.message}")
        }
    }

    /**
     * Send a user message to the agent. Returns the persisted messages (user + assistant).
     *
     * [screenContext] is the screen the assistant was summoned from (MAG-30): it goes in
     * its own field, so what the agent stores and returns is the question alone. [image]
     * is the screenshot that goes with it, for this turn only (MAG-214).
     */
    suspend fun sendMessage(
        content: String,
        screenContext: String? = null,
        image: ChatImage? = null,
        spoken: Boolean = false,
        inCar: Boolean = false,
        images: List<ChatImage>? = null,
    ): List<ChatMessage> {
        val response = apiService.sendChat(
            message = content,
            screenContext = screenContext,
            image = image,
            images = images,
            spoken = spoken,
            inCar = inCar,
        )
        if (response.messages.isNotEmpty()) {
            chatMessageDao.upsertAll(response.messages.map { ChatMessageEntity.fromModel(it) })
        }
        return response.messages
    }

    /**
     * What the server stored since [after], kept locally too. Throws when the server cannot be reached.
     *
     * The way back to an answer the call lost: the agent stores it whether or not the phone was still listening.
     */
    suspend fun fetchMessagesAfter(after: String?): List<ChatMessage> {
        val messages = if (after != null) apiService.getMessages(afterDate = after) else apiService.getMessagesPaginated()
        if (messages.isNotEmpty()) {
            chatMessageDao.upsertAll(messages.map { ChatMessageEntity.fromModel(it) })
        }
        return messages
    }

    /** Upsert a message received from Mercure into local storage. */
    suspend fun handleMercureMessage(message: ChatMessage) {
        chatMessageDao.upsert(ChatMessageEntity.fromModel(message))
    }

    suspend fun answerQuestion(id: String, choices: List<String>, channel: String): Result<QuestionBlock> =
        runCatching { apiService.answerQuestion(id, choices, channel) }

    /** Tells the server the digest of [messageId] was opened (MAG-808); idempotent, throws when it cannot be reached. */
    suspend fun markDigestOpened(messageId: String) = apiService.markDigestOpened(messageId)

    /** The newest digest message, whatever its day; null when there is none (MAG-808). */
    suspend fun latestDigest(): ChatMessage? = apiService.getLatestDigest()

    /** Load the most recent messages (API-first, Room fallback). */
    suspend fun loadRecentMessages(limit: Int = 20): List<ChatMessage> {
        return try {
            val messages = apiService.getMessagesPaginated(limit = limit)
            if (messages.isNotEmpty()) {
                chatMessageDao.upsertAll(messages.map { ChatMessageEntity.fromModel(it) })
            }
            messages
        } catch (e: Exception) {
            Log.w(TAG, "Failed to load recent messages from API, falling back to Room: ${e.message}")
            chatMessageDao.loadBefore("9999-12-31T23:59:59Z", limit)
                .reversed()
                .map { it.toModel() }
        }
    }

    /** Load older messages before the given message ID (API-first, Room fallback). */
    suspend fun loadOlderMessages(beforeId: String, limit: Int = 20): List<ChatMessage> {
        return try {
            val messages = apiService.getMessagesPaginated(beforeId = beforeId, limit = limit)
            if (messages.isNotEmpty()) {
                chatMessageDao.upsertAll(messages.map { ChatMessageEntity.fromModel(it) })
            }
            messages
        } catch (e: Exception) {
            Log.w(TAG, "Failed to load older messages from API, falling back to Room: ${e.message}")
            val pivot = chatMessageDao.getById(beforeId)
            val pivotDate = pivot?.createdAt ?: return emptyList()
            chatMessageDao.loadBefore(pivotDate, limit)
                .reversed()
                .map { it.toModel() }
        }
    }

    /** Search messages (API-first, Room fallback). */
    suspend fun searchMessages(query: String, limit: Int = 20): List<ChatMessage> {
        return try {
            apiService.searchMessages(query = query, limit = limit)
        } catch (e: Exception) {
            Log.w(TAG, "Failed to search messages from API, falling back to Room: ${e.message}")
            chatMessageDao.searchByContent(query, limit).map { it.toModel() }
        }
    }

    /** Load context around a specific message (API-first, Room fallback). */
    suspend fun loadMessageContext(messageId: String): List<ChatMessage> {
        return try {
            val response = apiService.getMessageContext(messageId = messageId)
            if (response.messages.isNotEmpty()) {
                chatMessageDao.upsertAll(response.messages.map { ChatMessageEntity.fromModel(it) })
            }
            response.messages
        } catch (e: Exception) {
            Log.w(TAG, "Failed to load message context from API: ${e.message}")
            val entity = chatMessageDao.getById(messageId)
            listOfNotNull(entity?.toModel())
        }
    }

    /** Send a user message via AG-UI streaming. Returns a flow of AG-UI events. */
    fun sendMessageStream(
        content: String,
        screenContext: String? = null,
        idempotencyKey: String = java.util.UUID.randomUUID().toString(),
        image: ChatImage? = null,
        replaces: String? = null,
        spoken: Boolean = false,
        inCar: Boolean = false,
        images: List<ChatImage>? = null,
    ): Flow<AgUiEvent> {
        return apiService.sendChatStream(
            message = content,
            screenContext = screenContext,
            idempotencyKey = idempotencyKey,
            image = image,
            replaces = replaces,
            spoken = spoken,
            inCar = inCar,
            images = images,
        )
    }

    /** The bytes of a photo of a message, read from its signed address (MAG-1103). */
    suspend fun loadPhoto(messageId: String, index: Int): ByteArray = apiService.getMessagePhoto(messageId, index)

    /** Sends a message while Maggie answers: the turn it joined, or `null` when it opened its own (MAG-1085). */
    suspend fun steerChat(content: String, idempotencyKey: String, inCar: Boolean = false): AgUiEvent.JoinedTurn? =
        apiService.steerChat(content, idempotencyKey, inCar)

    /** Tells the agent what of an answer was heard or shown; returns the answer as it is now stored. */
    suspend fun interruptChat(messageId: String?, spokenText: String): ChatMessage {
        val message = apiService.interruptChat(messageId, spokenText)
        chatMessageDao.upsert(ChatMessageEntity.fromModel(message))
        return message
    }

    /** Persist a completed assistant message to Room. */
    suspend fun persistMessage(message: ChatMessage) {
        chatMessageDao.upsert(ChatMessageEntity.fromModel(message))
    }

    /** Delete one message on the server, then from the local copy. */
    suspend fun deleteMessage(id: String): Result<Unit> = runCatching {
        apiService.deleteMessage(id)
        chatMessageDao.deleteByIds(listOf(id))
    }

    /**
     * Put the owner's thumb on an answer, or take it off with a null [rating] (MAG-23), on
     * the server, then on the local copy. Only the server's refusal is a failure: the thumb
     * is recorded once it accepted it, whatever happens to the cache.
     */
    suspend fun rateMessage(id: String, rating: String?, comment: String? = null): Result<Unit> = runCatching {
        if (rating != null) apiService.rateMessage(id, rating, comment) else apiService.clearMessageFeedback(id)
    }.onSuccess {
        try {
            chatMessageDao.updateFeedback(id, rating, comment.takeIf { rating != null })
        } catch (e: Exception) {
            Log.w(TAG, "Local copy of the feedback on $id not updated: ${e.message}")
        }
    }

    /** The server removed these messages (a thread, or one message): drop the local copy too. */
    suspend fun forgetMessages(ids: List<String>, contextId: String? = null) {
        if (ids.isNotEmpty()) chatMessageDao.deleteByIds(ids)
        if (contextId != null) chatMessageDao.deleteByContextId(contextId)
    }

    /** Clear all chat history. */
    suspend fun clearHistory() {
        chatMessageDao.deleteAll()
    }

    companion object {
        private const val TAG = "ChatRepository"
    }
}
