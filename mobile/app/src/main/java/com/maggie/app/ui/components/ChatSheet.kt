package com.maggie.app.ui.components

import android.content.Context
import android.util.DisplayMetrics
import android.view.View
import android.view.WindowManager
import androidx.compose.foundation.background
import android.content.ClipboardManager
import android.net.Uri
import android.view.ViewTreeObserver
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.content.MediaType
import androidx.compose.foundation.content.ReceiveContentListener
import androidx.compose.foundation.content.consume
import androidx.compose.foundation.content.contentReceiver
import androidx.compose.foundation.content.hasMediaType
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.clearText
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.text.input.setTextAndPlaceCursorAtEnd
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.runtime.produceState
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.VisualTransformation
import androidx.lifecycle.compose.LifecycleResumeEffect
import com.maggie.app.photo.PhotoEncoder
import com.maggie.app.photo.PhotoFiles
import com.maggie.app.photo.copiedImageAt
import com.maggie.app.photo.copiedImagePreview
import com.maggie.app.photo.copiedImageUri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.withContext
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.material3.OutlinedIconButton
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.union
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.Forum
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.IconButton
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.SheetState
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionOnScreen
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.maggie.app.ui.UiTags
import com.maggie.app.ui.layout.CHAT_PANEL_WIDTH
import com.maggie.app.ui.screens.chat.ChatDisplayed
import com.maggie.app.ui.screens.chat.ChatViewModel
import com.maggie.app.ui.uiTagRoot
import com.maggie.app.voice.VoiceManager
import com.maggie.app.voice.VoiceState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChatSheet(
    sheetState: SheetState,
    viewModel: ChatViewModel,
    onDismiss: () -> Unit,
    voiceManager: VoiceManager? = null,
    onOpenThreads: () -> Unit = {},
    onMicClick: () -> Unit = {},
    onOpenTask: (String) -> Unit = {},
    onOpenDigest: (String) -> Unit = {},
    onOpenBilan: () -> Unit = {},
    onOpenWork: () -> Unit = {},
) {
    val uiState by viewModel.uiState.collectAsState()
    val listState = rememberChatListState(viewModel)
    ChatDisplayed(viewModel)

    if (voiceManager != null) {
        val voiceState by voiceManager.state.collectAsState()

        DisposableEffect(voiceManager, viewModel) {
            val release = voiceManager.addInterruptListener { heard -> viewModel.interrupt(heard) }
            onDispose { release() }
        }

        SpokenReplies(viewModel, voiceManager)

        ModalBottomSheet(
            onDismissRequest = onDismiss,
            sheetState = sheetState,
            contentWindowInsets = { WindowInsets(0, 0, 0, 0) },
            modifier = Modifier.fillMaxHeight(0.85f),
        ) {
            // A sheet is a window of its own, with its own semantics root, so
            // `uiTagRoot()` goes here too (MAG-98): without it `voice_state` and
            // `chat_close` are invisible to Maestro.
            Column(modifier = Modifier.fillMaxWidth().uiTagRoot()) {
                ChatHeader(onClose = onDismiss, onThreads = onOpenThreads)

                ChatTabbedBody(
                    viewModel = viewModel,
                    listState = listState,
                    modifier = Modifier.weight(1f),
                    onOpenTask = onOpenTask,
                    onOpenDigest = onOpenDigest,
                    onOpenBilan = onOpenBilan,
                onOpenWork = onOpenWork,
                )

                ChatSnackbarHost(viewModel)

                if (voiceState == VoiceState.TRANSCRIBING) {
                    Text(
                        text = "Transcription en cours...",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 24.dp, vertical = 4.dp),
                    )
                }

                VoiceControlBar(voiceManager = voiceManager, onResult = { viewModel.sendMessage(it, spoken = true) })
            }
        }
    } else {
        // Text mode — Dialog-based for precise keyboard handling
        val focusRequester = remember { FocusRequester() }
        LaunchedEffect(Unit) {
            focusRequester.requestFocus()
        }

        Dialog(
            onDismissRequest = onDismiss,
            properties = DialogProperties(
                usePlatformDefaultWidth = false,
                decorFitsSystemWindows = false,
            ),
        ) {
            val scrimColor = BottomSheetDefaults.ScrimColor

            // Its own window, so its own tag root (MAG-98): `chat_input` and
            // `chat_send` are below here, and the activity's root cannot reach
            // them — which is what the first CI run of this harness found out.
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .uiTagRoot()
                    .background(scrimColor)
                    .clickable(
                        interactionSource = remember { MutableInteractionSource() },
                        indication = null,
                        onClick = onDismiss,
                    ),
                contentAlignment = Alignment.BottomCenter,
            ) {
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .fillMaxHeight(0.85f)
                        .clickable(
                            interactionSource = remember { MutableInteractionSource() },
                            indication = null,
                            onClick = {},
                        ),
                    shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
                    color = BottomSheetDefaults.ContainerColor,
                    tonalElevation = BottomSheetDefaults.Elevation,
                ) {
                    Column(modifier = Modifier.fillMaxSize()) {
                        Box(modifier = Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                            BottomSheetDefaults.DragHandle()
                        }

                        ChatHeader(onClose = onDismiss, onThreads = onOpenThreads)

                        ChatTabbedBody(
                            viewModel = viewModel,
                            listState = listState,
                            modifier = Modifier.weight(1f),
                            onOpenTask = onOpenTask,
                            onOpenDigest = onOpenDigest,
                            onOpenBilan = onOpenBilan,
                            onOpenWork = onOpenWork,
                        )

                        ChatSnackbarHost(viewModel)

                        ChatInputRow(
                            viewModel = viewModel,
                            isSending = uiState.isLoading,
                            focusRequester = focusRequester,
                            leading = { ChatMicButton(onMicClick) },
                        )
                    }
                }
            }
        }
    }
}

/**
 * The conversation kept on screen beside the content, on a window wide enough for
 * it (MAG-35) — from 840 dp, where the sheet would cover a tablet's content to
 * answer a question about it.
 *
 * The same conversation as [ChatSheet]: same header, same history, same input. What
 * it does not have is anything to dismiss — it is the layout, not an overlay — and
 * what it gains is the mic the collapsed [ChatBottomBar] carried, which is
 * the bar the panel replaces. The threads are one icon of the header, as in the sheet (MAG-342). The mic still opens the sheet in voice mode: a
 * push-to-talk session wants `VoiceControlBar`'s big state line, not a text field.
 */
@Composable
fun ChatPanel(
    viewModel: ChatViewModel,
    onMicClick: () -> Unit = {},
    onOpenThreads: () -> Unit = {},
    onClosePanel: (() -> Unit)? = null,
    onOpenTask: (String) -> Unit = {},
    onOpenDigest: (String) -> Unit = {},
    onOpenBilan: () -> Unit = {},
    onOpenWork: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    val uiState by viewModel.uiState.collectAsState()
    val listState = rememberChatListState(viewModel)
    ChatDisplayed(viewModel)

    Surface(
        modifier = modifier
            .width(CHAT_PANEL_WIDTH)
            .fillMaxHeight()
            .testTag(UiTags.CHAT_PANEL),
        tonalElevation = 1.dp,
    ) {
        // Edge to edge, and the frame adds no inset: without these, the header's
        // buttons sit in the status-bar strip, where a tap opens the
        // notification shade. Inside the Surface, as on `ChatBottomBar`, so the
        // panel's tonal colour still paints under the bar instead of stopping at a
        // seam. The bottom one is on the input row; the rest of the frame has its own.
        Column(
            modifier = Modifier
                .fillMaxSize()
                .windowInsetsPadding(
                    WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.End),
                ),
        ) {
            ChatHeader(onClose = onClosePanel, onThreads = onOpenThreads, showsIdentity = true)

            ChatTabbedBody(
                viewModel = viewModel,
                listState = listState,
                modifier = Modifier.weight(1f),
                onOpenTask = onOpenTask,
                onOpenDigest = onOpenDigest,
                onOpenBilan = onOpenBilan,
                onOpenWork = onOpenWork,
            )

            ChatSnackbarHost(viewModel)

            ChatInputRow(
                viewModel = viewModel,
                isSending = uiState.isLoading,
                inActivityWindow = true,
                leading = { ChatMicButton(onMicClick) },
            )
        }
    }
}

/**
 * « Chat | Mind » over the conversation, or over what Maggie is doing (MAG-403). Under the
 * tabs only the middle changes: the input row or the voice bar stays, so a request sent from
 * the Mind tab can be watched as it runs.
 */
@Composable
private fun ChatTabbedBody(
    viewModel: ChatViewModel,
    listState: ChatListState,
    modifier: Modifier = Modifier,
    onOpenTask: (String) -> Unit = {},
    onOpenDigest: (String) -> Unit = {},
    onOpenBilan: () -> Unit = {},
    onOpenWork: () -> Unit = {},
) {
    val uiState by viewModel.uiState.collectAsState()
    var tab by rememberSaveable { mutableStateOf(ChatTab.CHAT) }

    Column(modifier = modifier) {
        ChatTabs(selected = tab, onSelect = { tab = it }, awaitingCount = uiState.awaitingApprovalCount)
        Box(modifier = Modifier.weight(1f)) {
            when (tab) {
                ChatTab.CHAT -> ChatHistory(viewModel = viewModel, listState = listState, modifier = Modifier.fillMaxSize(), onOpenTask = onOpenTask, onOpenDigest = onOpenDigest, onOpenBilan = onOpenBilan, onOpenWork = onOpenWork)
                ChatTab.MIND -> MindContent(
                    agentState = uiState.agentState,
                    toolCalls = uiState.toolCalls,
                    approvals = uiState.pendingApprovals,
                    onApprove = viewModel::approve,
                    onDeny = viewModel::deny,
                    onDismissApproval = viewModel::dismissApproval,
                )
            }
        }
    }
}

@Composable
private fun ChatHistory(
    viewModel: ChatViewModel,
    listState: ChatListState,
    modifier: Modifier = Modifier,
    onOpenTask: (String) -> Unit = {},
    onOpenDigest: (String) -> Unit = {},
    onOpenBilan: () -> Unit = {},
    onOpenWork: () -> Unit = {},
) {
    val uiState by viewModel.uiState.collectAsState()

    ProvidePhotoLoader(viewModel::loadPhoto) { ChatMessageList(
        displayItems = uiState.displayItems,
        listState = listState,
        isLoadingHistory = uiState.isLoadingHistory,
        onLoadMore = viewModel::loadOlderMessages,
        onMessageTapped = viewModel::onMessageTapped,
        modifier = modifier,
        onRetry = viewModel::retry,
        approvals = uiState.pendingApprovals,
        onApprove = viewModel::approve,
        onDeny = viewModel::deny,
        onDismissApproval = viewModel::dismissApproval,
        onDeleteMessage = viewModel::deleteMessage,
        editableMessageId = uiState.editableMessageId,
        onEditMessage = viewModel::editMessage,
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
    ) }

    // Keyed on the answer: a new thumb down opens an empty field.
    uiState.commentingMessageId?.let { id ->
        key(id) {
            FeedbackCommentDialog(onSend = viewModel::sendFeedbackComment, onSkip = viewModel::skipFeedbackComment)
        }
    }
}

/**
 * « Message supprimé · Annuler » and the failure of a deletion, above the input field.
 *
 * The undo snackbar has no timer of its own: the ViewModel owns the window, and clears
 * [ChatUiState.undoableMessageDeletion] when it closes, which ends the effect and with it the
 * snackbar. Inside each surface and not on the screen's scaffold: the sheet is a window of its
 * own, drawn over the scaffold's host.
 */
@Composable
private fun ChatSnackbarHost(viewModel: ChatViewModel) {
    val uiState by viewModel.uiState.collectAsState()
    val hostState = remember { SnackbarHostState() }

    LaunchedEffect(uiState.undoableMessageDeletion?.id) {
        if (uiState.undoableMessageDeletion == null) return@LaunchedEffect
        val result = hostState.showSnackbar(
            message = "Message supprimé",
            actionLabel = "Annuler",
            duration = SnackbarDuration.Indefinite,
        )
        if (result == SnackbarResult.ActionPerformed) viewModel.undoMessageDeletion()
    }

    ErrorSnackbar(
        error = "delete".takeIf { uiState.messageDeleteFailed },
        snackbarHostState = hostState,
        onDismiss = viewModel::consumeMessageDeleteFailed,
        message = "La suppression a échoué. Réessayez.",
    )

    ErrorSnackbar(
        error = "feedback".takeIf { uiState.messageFeedbackFailed },
        snackbarHostState = hostState,
        onDismiss = viewModel::consumeMessageFeedbackFailed,
        message = "Votre avis n'a pas été enregistré. Réessayez.",
    )

    SnackbarHost(hostState)
}

/**
 * The threads and the ✕, nothing else (MAG-624, `Chat-Tel`): the sheet has no title and no
 * search — the search button opened nothing the app bar does not already open.
 *
 * @param onClose `null` when there is nothing to dismiss.
 * @param showsIdentity the tablet's drawer names its owner — Maggie's face and her name — since
 * nothing else on the page says whose conversation it is; the sheet comes from her field.
 */
@Composable
private fun ChatHeader(onClose: (() -> Unit)?, onThreads: () -> Unit, showsIdentity: Boolean = false) {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = 4.dp, top = 4.dp),
    ) {
        if (showsIdentity) {
            Row(modifier = Modifier.align(Alignment.CenterStart), verticalAlignment = Alignment.CenterVertically) {
                MaggieAvatar(size = 32.dp)
                Spacer(modifier = Modifier.width(12.dp))
                Text(text = "Maggie", style = MaterialTheme.typography.titleMedium)
            }
        }
        Row(modifier = Modifier.align(Alignment.CenterEnd)) {
            // The threads are how the one conversation is filed: a discreet icon (MAG-342).
            IconButton(onClick = onThreads, modifier = Modifier.testTag(UiTags.CHAT_THREADS)) {
                Icon(Icons.Outlined.Forum, contentDescription = "Fils de discussion")
            }
            if (onClose != null) {
                IconButton(onClick = onClose, modifier = Modifier.testTag(UiTags.CHAT_CLOSE)) {
                    Icon(Icons.Default.Close, contentDescription = "Fermer")
                }
            }
        }
    }
}

/**
 * @param leading what sits left of the field — the panel puts the mic there.
 * @param placeholder what the empty field says.
 * @param inActivityWindow the sheet is a dialog, which the keyboard does not resize, so its
 * row lifts itself by the keyboard's height. The panel is in the activity's own window,
 * which the system may shrink above the keyboard (lifting it by the whole inset pushed the
 * field out of the top of the screen on a tablet), pan, or leave at full height edge to
 * edge (MAG-532: the short reply stayed under the keyboard). So the panel lifts its row by
 * what the keyboard still covers of it, measured on the screen: nothing when the window was
 * shrunk, the whole keyboard when it was not.
 *
 * The photos (MAG-1103) are joined from the « + » menu (camera or library), from the pill that
 * offers a recently copied image, and from a paste — long press or the keyboard — into the field.
 */
@OptIn(ExperimentalFoundationApi::class, ExperimentalMaterial3Api::class)
@Composable
internal fun ChatInputRow(
    viewModel: ChatViewModel,
    isSending: Boolean,
    focusRequester: FocusRequester? = null,
    inActivityWindow: Boolean = false,
    placeholder: String = "Écrire à Maggie…",
    initialText: String = "",
    leading: @Composable () -> Unit = {},
) {
    val draft = rememberTextFieldState()
    val uiState by viewModel.uiState.collectAsState()
    val context = LocalContext.current

    // « Arrêter » and « Modifier » bring a question back: the cursor goes after its last word.
    LaunchedEffect(uiState.inputToRestore) {
        val text = uiState.inputToRestore ?: return@LaunchedEffect
        draft.setTextAndPlaceCursorAtEnd(text)
        viewModel.consumeInputToRestore()
        focusRequester?.requestFocus()
    }

    LaunchedEffect(initialText) {
        if (initialText.isNotEmpty()) draft.setTextAndPlaceCursorAtEnd(initialText)
    }

    LaunchedEffect(draft) {
        snapshotFlow { draft.text.toString() }.drop(1).collect { viewModel.onInputChanged(it) }
    }

    val photos = uiState.draftPhotos
    val remaining = PhotoEncoder.MAX_PHOTOS - photos.size

    // Survives the camera's activity, and the process being recreated behind it.
    var pendingCamera by rememberSaveable { mutableStateOf<String?>(null) }
    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { taken ->
        val target = pendingCamera?.let(Uri::parse)
        pendingCamera = null
        if (target == null) return@rememberLauncherForActivityResult
        if (taken) viewModel.addPhotos(listOf(target)) else PhotoFiles.discard(context, target)
    }
    val pickOne = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) viewModel.addPhotos(listOf(uri))
    }
    // The picker's limit is fixed when the contract is made, and refuses 1: two is the least, one has `pickOne`.
    val pickMany = rememberLauncherForActivityResult(
        remember(remaining) { ActivityResultContracts.PickMultipleVisualMedia(remaining.coerceAtLeast(2)) },
    ) { uris -> viewModel.addPhotos(uris.take(remaining)) }

    var copiedAt by remember { mutableStateOf<Long?>(null) }
    CopiedImageWatcher { copiedAt = it }
    val pillShown = copiedAt?.takeIf { it !in uiState.dismissedCopies && remaining > 0 }
    val preview by produceState<ImageBitmap?>(null, pillShown) {
        value = null
        if (pillShown == null) return@produceState
        value = withContext(Dispatchers.IO) {
            val clipboard = context.getSystemService(ClipboardManager::class.java)
            copiedImageUri(clipboard)?.let { copiedImagePreview(context, it)?.asImageBitmap() }
        }
    }

    var bottomOnScreen by remember { mutableFloatStateOf(0f) }
    val screenHeight = displayHeightPx(LocalView.current)
    val keyboardHeight = WindowInsets.ime.getBottom(LocalDensity.current)
    val coveredByKeyboard = if (keyboardHeight == 0) 0 else (bottomOnScreen - (screenHeight - keyboardHeight)).coerceAtLeast(0f).toInt()

    val hasPhotos = photos.isNotEmpty()
    val canSend = if (hasPhotos) {
        !uiState.answering && !isSending
    } else {
        draft.text.isNotBlank() && (uiState.answering || !isSending)
    }

    LaunchedEffect(uiState.photoUnreadable) {
        if (!uiState.photoUnreadable) return@LaunchedEffect
        delay(UNREADABLE_SHOWN_MS)
        viewModel.consumePhotoUnreadable()
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .onGloballyPositioned { bottomOnScreen = it.positionOnScreen().y + it.size.height }
            .windowInsetsPadding(
                if (inActivityWindow) {
                    WindowInsets.navigationBars.union(WindowInsets(bottom = coveredByKeyboard))
                } else {
                    WindowInsets.ime.union(WindowInsets.navigationBars)
                },
            ),
    ) {
        if (pillShown != null) {
            CopiedImagePill(
                preview = preview,
                onPaste = {
                    val clipboard = context.getSystemService(ClipboardManager::class.java)
                    val copy = copiedImageUri(clipboard)?.let { PhotoFiles.copy(context, it) }
                    viewModel.dismissCopiedImage(pillShown)
                    if (copy != null) viewModel.addPhotos(listOf(copy)) else viewModel.reportPhotoUnreadable()
                },
                onDismiss = { viewModel.dismissCopiedImage(pillShown) },
            )
        }
        PhotoThumbnails(photos, onRemove = viewModel::removePhoto)
        if (uiState.photoUnreadable) {
            Text(
                "Cette image n'a pas pu être ouverte.",
                modifier = Modifier.padding(horizontal = 16.dp),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.error,
            )
        }
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            leading()

            AddPhotoButton(
                enabled = remaining > 0,
                onCamera = {
                    val target = PhotoFiles.newUri(context)
                    pendingCamera = target.toString()
                    camera.launch(target)
                },
                onLibrary = {
                    val request = PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)
                    if (remaining == 1) pickOne.launch(request) else pickMany.launch(request)
                },
            )

            val interaction = remember { MutableInteractionSource() }
            BasicTextField(
                state = draft,
                modifier = Modifier
                    .weight(1f)
                    .testTag(UiTags.CHAT_INPUT)
                    .let { if (focusRequester != null) it.focusRequester(focusRequester) else it }
                    .contentReceiver(
                        ReceiveContentListener { content ->
                            if (!content.hasMediaType(MediaType.Image)) return@ReceiveContentListener content
                            val copies = mutableListOf<Uri>()
                            var unreadable = false
                            val rest = content.consume { item ->
                                val uri = item.uri ?: return@consume false
                                val copy = PhotoFiles.copy(context, uri)
                                if (copy != null) copies += copy else unreadable = true
                                true
                            }
                            if (copies.isNotEmpty()) viewModel.addPhotos(copies)
                            if (unreadable) viewModel.reportPhotoUnreadable()
                            rest
                        },
                    ),
                textStyle = LocalTextStyle.current.merge(TextStyle(color = MaterialTheme.colorScheme.onSurface)),
                cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                lineLimits = TextFieldLineLimits.SingleLine,
                interactionSource = interaction,
                decorator = { inner ->
                    OutlinedTextFieldDefaults.DecorationBox(
                        value = draft.text.toString(),
                        innerTextField = inner,
                        enabled = true,
                        singleLine = true,
                        visualTransformation = VisualTransformation.None,
                        interactionSource = interaction,
                        placeholder = { Text(placeholder) },
                        container = {
                            OutlinedTextFieldDefaults.Container(
                                enabled = true,
                                isError = false,
                                interactionSource = interaction,
                                shape = CircleShape,
                            )
                        },
                    )
                },
            )
            Spacer(modifier = Modifier.width(8.dp))
            ChatSendButtons(
                answering = uiState.answering,
                canSend = canSend,
                onStop = viewModel::stop,
                onSend = {
                    viewModel.sendMessage(draft.text.toString())
                    draft.clearText()
                },
            )
        }
    }
}

private const val UNREADABLE_SHOWN_MS = 4_000L

/**
 * Tells [onChange] when the image in the clipboard was copied (`null`: none, or too old): when the
 * chat opens, when the app comes back, and when the clipboard changes while it is open.
 */
@Composable
private fun CopiedImageWatcher(onChange: (Long?) -> Unit) {
    val context = LocalContext.current
    val clipboard = remember { context.getSystemService(ClipboardManager::class.java) }
    val current by rememberUpdatedState(onChange)
    val refresh = { current(copiedImageAt(clipboard, System.currentTimeMillis())) }

    LaunchedEffect(Unit) { refresh() }
    LifecycleResumeEffect(Unit) {
        refresh()
        onPauseOrDispose {}
    }
    val view = LocalView.current
    DisposableEffect(view) {
        val listener = ViewTreeObserver.OnWindowFocusChangeListener { if (it) refresh() }
        view.viewTreeObserver.addOnWindowFocusChangeListener(listener)
        onDispose { view.viewTreeObserver.removeOnWindowFocusChangeListener(listener) }
    }
    DisposableEffect(clipboard) {
        val listener = ClipboardManager.OnPrimaryClipChangedListener { refresh() }
        clipboard.addPrimaryClipChangedListener(listener)
        onDispose { clipboard.removePrimaryClipChangedListener(listener) }
    }
}

/**
 * « Arrêter » beside « Envoyer » while Maggie answers, « Envoyer » alone otherwise (MAG-1089):
 * the field stays free during a turn, a message sent then joins it.
 */
@Composable
internal fun ChatSendButtons(
    answering: Boolean,
    canSend: Boolean,
    onStop: () -> Unit,
    onSend: () -> Unit,
) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        if (answering) {
            OutlinedIconButton(
                onClick = onStop,
                modifier = Modifier.size(48.dp).testTag(UiTags.CHAT_STOP).semantics { contentDescription = "Arrêter Maggie" },
                shape = CircleShape,
                border = BorderStroke(1.5.dp, MaterialTheme.colorScheme.outline),
            ) {
                Box(Modifier.size(14.dp).background(MaterialTheme.colorScheme.onSurface))
            }
            Spacer(modifier = Modifier.width(8.dp))
        }
        FilledIconButton(
            onClick = onSend,
            modifier = Modifier.testTag(UiTags.CHAT_SEND),
            enabled = canSend,
            colors = IconButtonDefaults.filledIconButtonColors(),
        ) {
            Icon(Icons.AutoMirrored.Filled.Send, contentDescription = "Envoyer")
        }
    }
}

/** The display's height, whatever the window's: what the keyboard's inset is measured from. */
@Suppress("DEPRECATION")
private fun displayHeightPx(view: View): Int {
    val windowManager = view.context.getSystemService(Context.WINDOW_SERVICE) as WindowManager
    val display = view.display ?: windowManager.defaultDisplay
    return DisplayMetrics().also { display.getRealMetrics(it) }.heightPixels
}
