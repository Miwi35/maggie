package com.maggie.app.ui.components

import android.graphics.Bitmap
import android.net.Uri
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.maggie.app.data.model.ChatMessage
import com.maggie.app.data.model.PhotoAttachment
import com.maggie.app.screentest.FakeChat
import com.maggie.app.screentest.ScreenRule
import com.maggie.app.ui.UiTags
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayOutputStream

/** The photos of the chat (MAG-1103): the « + » menu, the thumbnails, the pill, the bubble and the full screen view. */
@RunWith(AndroidJUnit4::class)
class ChatPhotosScreenTest {

    @get:Rule
    val compose = ScreenRule()

    private fun jpeg(): ByteArray {
        val out = ByteArrayOutputStream()
        Bitmap.createBitmap(200, 300, Bitmap.Config.ARGB_8888).compress(Bitmap.CompressFormat.JPEG, 80, out)
        return out.toByteArray()
    }

    private fun addPhotos(chat: FakeChat, count: Int) {
        compose.runOnIdle { chat.viewModel.addPhotos(List(count) { Uri.parse("content://photos/$it") }) }
        compose.waitForIdle()
    }

    private fun countOf(tag: String) = compose.onAllNodesWithTag(tag).fetchSemanticsNodes().size

    @Test
    fun `the plus opens the camera and the library`() {
        val chat = FakeChat()
        compose.setContent { ChatPanel(viewModel = chat.viewModel) }

        compose.onNodeWithTag(UiTags.CHAT_ADD_PHOTO).performClick()

        compose.onNodeWithText("Appareil photo").assertIsDisplayed()
        compose.onNodeWithText("Pellicule").assertIsDisplayed()
    }

    @Test
    fun `a photo alone can be sent, with its thumbnail and its cross`() {
        val chat = FakeChat()
        compose.setContent { ChatPanel(viewModel = chat.viewModel) }
        compose.onNodeWithTag(UiTags.CHAT_SEND).assertIsNotEnabled()

        addPhotos(chat, 1)

        assertEquals(1, countOf(UiTags.CHAT_PHOTO_DRAFT))
        compose.onNodeWithTag(UiTags.CHAT_SEND).assertIsEnabled().performClick()
        compose.waitForIdle()
        assertEquals(listOf(""), chat.sent)
        assertEquals(0, countOf(UiTags.CHAT_PHOTO_DRAFT))
    }

    @Test
    fun `the cross takes a photo off`() {
        val chat = FakeChat()
        compose.setContent { ChatPanel(viewModel = chat.viewModel) }
        addPhotos(chat, 2)

        compose.onAllNodesWithContentDescription("Retirer la photo")[0].performClick()
        compose.waitForIdle()

        assertEquals(1, countOf(UiTags.CHAT_PHOTO_DRAFT))
    }

    @Test
    fun `at five photos the plus is inactive`() {
        val chat = FakeChat()
        compose.setContent { ChatPanel(viewModel = chat.viewModel) }
        compose.onNodeWithTag(UiTags.CHAT_ADD_PHOTO).assertIsEnabled()

        addPhotos(chat, 5)

        compose.onNodeWithTag(UiTags.CHAT_ADD_PHOTO).assertIsNotEnabled()
    }

    @Test
    fun `text and a photo send together`() {
        val chat = FakeChat()
        compose.setContent { ChatPanel(viewModel = chat.viewModel) }
        addPhotos(chat, 1)

        compose.onNodeWithTag(UiTags.CHAT_INPUT).performTextInput("Combien fait ce ticket ?")
        compose.onNodeWithTag(UiTags.CHAT_SEND).performClick()
        compose.waitForIdle()

        assertEquals(listOf("Combien fait ce ticket ?"), chat.sent)
    }

    @Test
    fun `the pill pastes the image, or is closed`() {
        var pasted = 0
        var closed = 0
        compose.setContent { CopiedImagePill(preview = null, onPaste = { pasted++ }, onDismiss = { closed++ }) }

        compose.onNodeWithText("Coller l'image").performClick()
        compose.onNodeWithContentDescription("Ne pas coller l'image").performClick()

        assertEquals(1, pasted)
        assertEquals(1, closed)
    }

    @Test
    fun `the photos of a bubble open full screen`() {
        val bytes = jpeg()
        val message = ChatMessage(id = "u-1", role = "user", content = "Combien ?", photos = listOf(PhotoAttachment(0)))
        compose.setContent { ProvidePhotoLoader({ _, _ -> bytes }) { MessageBubble(message) } }
        compose.waitForIdle()

        compose.onNodeWithTag(UiTags.CHAT_PHOTO).assertIsDisplayed().performClick()

        compose.onNodeWithTag(UiTags.CHAT_PHOTO_VIEWER).assertIsDisplayed()
        compose.onNodeWithText("Combien ?").assertIsDisplayed()
    }

    @Test
    fun `purged photos are named`() {
        val message = ChatMessage(id = "u-1", role = "user", content = "Combien ?", photos = emptyList())
        compose.setContent { MessageBubble(message) }

        compose.onNodeWithText("Photo non conservée").assertIsDisplayed()
    }

    @Test
    fun `a message that never had a photo shows none`() {
        val message = ChatMessage(id = "u-1", role = "user", content = "Combien ?")
        compose.setContent { MessageBubble(message) }

        compose.onNodeWithText("Photo non conservée").assertDoesNotExist()
        assertEquals(0, countOf(UiTags.CHAT_PHOTO))
    }
}
