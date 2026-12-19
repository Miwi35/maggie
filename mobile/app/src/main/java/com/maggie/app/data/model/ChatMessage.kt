package com.maggie.app.data.model

import com.maggie.app.util.stripDeliveryTags
import kotlinx.serialization.Serializable

/**
 * The role of the line the agent writes when the user answers a request of Maggie's —
 * « Vous avez répondu : Autoriser — … » (MAG-336). Neither side's message: an information line.
 */
const val DECISION_ROLE = "decision"

@Serializable
data class ChatMessage(
    val id: String = "",
    val role: String,
    val content: String,
    val createdAt: String = "",
    /**
     * The question was sent with a screenshot (MAG-214). The image itself is never
     * stored anywhere: after a reload the bubble can only say there was one.
     */
    val hasImage: Boolean = false,
    /** The thread the message was filed in, `null` for one that belongs to none (MAG-342). */
    val contextId: String? = null,
    /** The owner's thumb on an answer of Maggie's: [MessageFeedback.UP], [MessageFeedback.DOWN] or none (MAG-23). */
    val feedback: String? = null,
    /** What the owner said went wrong with a thumb down, when he said anything. */
    val feedbackComment: String? = null,
    /** The voice message this one is, when Maggie sent it as audio (MAG-685): the text is its transcript. */
    val audio: AudioAttachment? = null,
    /** The questions and task cards the message carries (MAG-717), in order; unknown kinds are not drawn. */
    val blocks: List<ChatBlock> = emptyList(),
    /** The stored id of the answer this message joined, when it was sent while Maggie was answering (MAG-1085). */
    val joinedTurnId: String? = null,
    /**
     * The photos the message carries (MAG-1102). `null`: it never had any; empty: it had some and
     * they are no longer kept — the bubble says « Photo non conservée ».
     */
    val photos: List<PhotoAttachment>? = null,
) {
    val isDecision: Boolean get() = role == DECISION_ROLE

    val shownBlocks: List<ChatBlock> get() = blocks.filter { it is QuestionBlock || it is TaskBlock || it is DigestBlock || it is BilanBlock }

    /** The digest this message announces (MAG-808), `null` for any other message. */
    val digest: DigestBlock? get() = blocks.filterIsInstance<DigestBlock>().firstOrNull()

    /** The text shown beside the voice bubble (MAG-926): `null` without audio or when the text is only its transcript. */
    val textBesideVoice: String?
        get() {
            val voice = audio ?: return null
            val text = stripDeliveryTags(content)
            return text.takeIf { it != stripDeliveryTags(voice.transcript) }
        }
}

/**
 * The audio of a voice message (MAG-685). [url] is relative and authenticated: only
 * `GET <url>` with the bearer gives the short signed URL the player reads (MAG-686).
 */
@Serializable
data class AudioAttachment(
    val type: String = "audio/mpeg",
    val durationMs: Int = 0,
    val size: Int = 0,
    val url: String = "",
    val transcript: String = "",
)

/** One photo of a message: its [index] in the message and the authenticated path that gives its signed address. */
@Serializable
data class PhotoAttachment(val index: Int, val url: String = "")

/** The answer of `GET /agent/messages/{id}/photos/{index}`: the signed address of the image, and when it stops working. */
@Serializable
data class SignedPhoto(val index: Int, val url: String, val expiresAt: String = "")

/** The answer of `GET /agent/messages/{id}/audio`: the signed URL to play, and when it stops working. */
@Serializable
data class SignedAudio(val url: String, val expiresAt: String = "")

/**
 * The ratings the agent knows. Plain strings, like [ChatMessage.role]: a value this
 * copy of the app does not know must not make the whole message unreadable.
 */
object MessageFeedback {
    const val UP = "up"
    const val DOWN = "down"

    /** The agent refuses a longer word (MAG-23). */
    const val MAX_COMMENT_LENGTH = 1000
}
