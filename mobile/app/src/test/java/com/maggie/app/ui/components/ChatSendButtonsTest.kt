package com.maggie.app.ui.components

import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.maggie.app.screentest.ScreenRule
import com.maggie.app.ui.UiTags
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** The chat's send row (MAG-1089): « Arrêter » beside « Envoyer » during a turn, « Envoyer » alone otherwise. */
@RunWith(AndroidJUnit4::class)
class ChatSendButtonsTest {

    @get:Rule
    val compose = ScreenRule()

    @Test
    fun `while Maggie answers the stop and the send button sit side by side, in that order`() {
        var sent = 0
        compose.setContent { ChatSendButtons(answering = true, canSend = true, onStop = {}, onSend = { sent++ }) }

        compose.onNodeWithTag(UiTags.CHAT_STOP).assertIsEnabled()
        compose.onNodeWithTag(UiTags.CHAT_SEND).assertIsEnabled().performClick()
        val stop = compose.onNodeWithTag(UiTags.CHAT_STOP).getUnclippedBoundsInRoot()
        val send = compose.onNodeWithTag(UiTags.CHAT_SEND).getUnclippedBoundsInRoot()
        assertTrue(stop.right <= send.left)
        assertEquals(1, sent)
    }

    @Test
    fun `while Maggie answers the send button waits for text`() {
        compose.setContent { ChatSendButtons(answering = true, canSend = false, onStop = {}, onSend = {}) }

        compose.onNodeWithTag(UiTags.CHAT_STOP).assertIsEnabled()
        compose.onNodeWithTag(UiTags.CHAT_SEND).assertIsNotEnabled()
    }

    @Test
    fun `outside a turn the send button is alone`() {
        compose.setContent { ChatSendButtons(answering = false, canSend = true, onStop = {}, onSend = {}) }

        assertEquals(0, compose.onAllNodesWithTag(UiTags.CHAT_STOP).fetchSemanticsNodes().size)
        compose.onNodeWithTag(UiTags.CHAT_SEND).assertIsEnabled()
    }
}
