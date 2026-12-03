package com.maggie.app.ui.screens.chat

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.maggie.app.data.model.ChatMessage
import com.maggie.app.ui.components.ChatMessageList
import com.maggie.app.ui.components.ChatSendButtons
import com.maggie.app.ui.components.ChatTab
import com.maggie.app.ui.components.ChatTabs
import com.maggie.app.ui.components.FeedbackCommentDialog
import com.maggie.app.ui.components.MindContent
import com.maggie.app.ui.components.rememberChatListState

@Composable
fun ChatScreen(
    viewModel: ChatViewModel,
    draft: String = "",
    messageId: String? = null,
    onOpenTask: (String) -> Unit = {},
    onOpenDigest: (String) -> Unit = {},
    onOpenBilan: () -> Unit = {},
    onOpenWork: () -> Unit = {},
) {
    val uiState by viewModel.uiState.collectAsState()
    var input by remember { mutableStateOf("") }
    ChatDisplayed(viewModel)

    // `maggie://chat?message=<id>` (MAG-687): the conversation opens on that message.
    LaunchedEffect(messageId) {
        if (messageId != null) viewModel.navigateToMessage(messageId)
    }

    LaunchedEffect(draft) {
        if (draft.isNotEmpty()) input = draft
    }
    val listState = rememberChatListState(viewModel)
    var tab by rememberSaveable { mutableStateOf(ChatTab.CHAT) }

    Column(modifier = Modifier.fillMaxSize()) {
        if (uiState.isSearchMode) {
            ChatSearchBar(
                query = uiState.searchQuery,
                onQueryChanged = viewModel::onSearchQueryChanged,
                onClose = viewModel::closeSearch,
            )
            if (uiState.isSearchLoading) {
                CircularProgressIndicator(
                    modifier = Modifier
                        .padding(16.dp)
                        .align(Alignment.CenterHorizontally),
                )
            } else if (uiState.searchResults.isNotEmpty()) {
                ChatSearchResults(
                    results = uiState.searchResults,
                    onResultClick = viewModel::navigateToMessage,
                    modifier = Modifier.weight(1f),
                )
            } else if (uiState.searchQuery.length >= 2) {
                Text(
                    text = "Aucun résultat",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(16.dp),
                )
            }
        } else {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Spacer(modifier = Modifier.weight(1f))
                IconButton(onClick = viewModel::openSearch) {
                    Icon(Icons.Default.Search, contentDescription = "Rechercher")
                }
            }

            ChatTabs(selected = tab, onSelect = { tab = it }, awaitingCount = uiState.awaitingApprovalCount)

            when (tab) {
                ChatTab.CHAT -> ChatMessageList(
                    displayItems = uiState.displayItems,
                    listState = listState,
                    isLoadingHistory = uiState.isLoadingHistory,
                    onLoadMore = viewModel::loadOlderMessages,
                    onMessageTapped = viewModel::onMessageTapped,
                    onRetry = viewModel::retry,
                    modifier = Modifier.weight(1f),
                    approvals = uiState.pendingApprovals,
                    onApprove = viewModel::approve,
                    onDeny = viewModel::deny,
                    onDismissApproval = viewModel::dismissApproval,
                    onRateMessage = viewModel::rateMessage,
                    checkedChoices = uiState.checkedChoices,
                    answeringQuestionIds = uiState.answeringQuestionIds,
                    failedQuestionId = uiState.failedQuestionId,
                    onToggleChoice = viewModel::toggleChoice,
                    onAnswerQuestion = { viewModel.answerQuestion(it) },
                    loadTask = viewModel::loadTask,
                    onOpenTask = onOpenTask,
                    onOpenDigest = onOpenDigest,
                    onOpenBilan = onOpenBilan,
                    onOpenWork = onOpenWork,
                    onStopWork = viewModel::stopWork,
                )
                ChatTab.MIND -> MindContent(
                    agentState = uiState.agentState,
                    toolCalls = uiState.toolCalls,
                    approvals = uiState.pendingApprovals,
                    onApprove = viewModel::approve,
                    onDeny = viewModel::deny,
                    onDismissApproval = viewModel::dismissApproval,
                    modifier = Modifier.weight(1f),
                )
            }

            // Keyed on the answer: a new thumb down opens an empty field.
            uiState.commentingMessageId?.let { id ->
                key(id) {
                    FeedbackCommentDialog(onSend = viewModel::sendFeedbackComment, onSkip = viewModel::skipFeedbackComment)
                }
            }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    // Edge to edge, no inset from the Scaffold: keeps the field above a tablet's taskbar.
                    .navigationBarsPadding()
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                OutlinedTextField(
                    value = input,
                    onValueChange = { input = it },
                    modifier = Modifier.weight(1f),
                    placeholder = { Text("Demander à Maggie...") },
                    singleLine = true,
                )
                Spacer(modifier = Modifier.width(8.dp))
                ChatSendButtons(
                    answering = uiState.answering,
                    canSend = input.isNotBlank() && (uiState.answering || !uiState.isLoading),
                    onStop = viewModel::stop,
                    onSend = {
                        viewModel.sendMessage(input)
                        input = ""
                    },
                )
            }
        }
    }
}

@Composable
private fun ChatSearchBar(
    query: String,
    onQueryChanged: (String) -> Unit,
    onClose: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 8.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        OutlinedTextField(
            value = query,
            onValueChange = onQueryChanged,
            modifier = Modifier.weight(1f),
            placeholder = { Text("Rechercher...") },
            singleLine = true,
            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
        )
        IconButton(onClick = onClose) {
            Icon(Icons.Default.Close, contentDescription = "Fermer la recherche")
        }
    }
}

@Composable
private fun ChatSearchResults(
    results: List<ChatMessage>,
    onResultClick: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    LazyColumn(modifier = modifier) {
        items(results, key = { it.id }) { message ->
            Surface(
                onClick = { onResultClick(message.id) },
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text(
                        text = message.content,
                        style = MaterialTheme.typography.bodyMedium,
                        maxLines = 2,
                    )
                    Text(
                        text = message.createdAt.take(10),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}
