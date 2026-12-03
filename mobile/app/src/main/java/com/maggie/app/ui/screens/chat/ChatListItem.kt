package com.maggie.app.ui.screens.chat

import com.maggie.app.data.model.ChatMessage
import com.maggie.app.data.model.Work

sealed class ChatListItem {
    data class DateSeparator(val label: String) : ChatListItem()
    data object UnreadDivider : ChatListItem()
    data class MessageItem(
        val message: ChatMessage,
        val isHighlighted: Boolean = false,
        /** The screenshot sent with it from this device, as JPEG bytes (MAG-214). */
        val thumbnail: ByteArray? = null,
    ) : ChatListItem()
    data class StreamingMessage(val text: String) : ChatListItem()
    data class LoadingIndicator(val retrying: Boolean = false) : ChatListItem()
    data class Failure(val text: String) : ChatListItem()

    /** The activity line of a work in progress (MAG-1094). */
    data class WorkLine(val work: Work) : ChatListItem()
}
