package com.maggie.app.ui.components

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.maggie.app.data.model.PhotoAttachment
import com.maggie.app.photo.PhotoEncoder
import com.maggie.app.ui.UiTags
import com.maggie.app.ui.screens.chat.DraftPhoto
import com.maggie.app.ui.uiTagRoot

/** Reads the bytes of a photo of a message: from memory when it was just sent, else from the server (MAG-1103). */
val LocalPhotoLoader = compositionLocalOf<suspend (String, Int) -> ByteArray?> { { _, _ -> null } }

@Composable
internal fun ProvidePhotoLoader(load: suspend (String, Int) -> ByteArray?, content: @Composable () -> Unit) {
    CompositionLocalProvider(LocalPhotoLoader provides load, content = content)
}

/** The picture in [bytes], at most [maxSide] px on its longest side; `null` when it is not an image. */
internal fun decodePhoto(bytes: ByteArray, maxSide: Int): ImageBitmap? {
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
    var sample = 1
    while (maxOf(bounds.outWidth, bounds.outHeight) / (sample * 2) >= maxSide) sample *= 2
    val options = BitmapFactory.Options().apply { inSampleSize = sample }
    return BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)?.asImageBitmap()
}

/** « + » left of the field: « Appareil photo » or « Pellicule ». Inactive once [PhotoEncoder.MAX_PHOTOS] are joined. */
@Composable
internal fun AddPhotoButton(enabled: Boolean, onCamera: () -> Unit, onLibrary: () -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        IconButton(
            onClick = { open = true },
            enabled = enabled,
            modifier = Modifier.testTag(UiTags.CHAT_ADD_PHOTO),
        ) {
            Icon(Icons.Default.Add, contentDescription = "Ajouter une photo")
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }, modifier = Modifier.uiTagRoot()) {
            DropdownMenuItem(
                text = { Text("Appareil photo") },
                onClick = {
                    open = false
                    onCamera()
                },
                modifier = Modifier.testTag(UiTags.CHAT_PHOTO_CAMERA),
            )
            DropdownMenuItem(
                text = { Text("Pellicule") },
                onClick = {
                    open = false
                    onLibrary()
                },
                modifier = Modifier.testTag(UiTags.CHAT_PHOTO_LIBRARY),
            )
        }
    }
}

/** The photos joined to the message being written, each with its ✕. */
@Composable
internal fun PhotoThumbnails(photos: List<DraftPhoto>, onRemove: (String) -> Unit) {
    if (photos.isEmpty()) return
    LazyRow(
        modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        items(photos, key = { it.id }) { photo ->
            Box(modifier = Modifier.testTag(UiTags.CHAT_PHOTO_DRAFT)) {
                val bitmap = remember(photo.id) { decodePhoto(photo.bytes, 200) }
                Thumb(bitmap, Modifier.size(72.dp))
                RemoveBadge(onClick = { onRemove(photo.id) }, modifier = Modifier.align(Alignment.TopEnd))
            }
        }
    }
}

/** « Coller l'image »: the image copied a moment ago, with its thumbnail and a ✕ to dismiss it. */
@Composable
internal fun CopiedImagePill(preview: ImageBitmap?, onPaste: () -> Unit, onDismiss: () -> Unit) {
    Surface(
        modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp).testTag(UiTags.CHAT_PASTE_IMAGE),
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.secondaryContainer,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Row(
                modifier = Modifier.clickable(onClick = onPaste).padding(6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Thumb(preview, Modifier.size(52.dp))
                Spacer(Modifier.width(10.dp))
                Text("Coller l'image", style = MaterialTheme.typography.labelLarge)
            }
            IconButton(onClick = onDismiss) {
                Icon(Icons.Default.Close, contentDescription = "Ne pas coller l'image")
            }
        }
    }
}

@Composable
private fun Thumb(bitmap: ImageBitmap?, modifier: Modifier) {
    val frame = modifier.clip(RoundedCornerShape(10.dp))
    if (bitmap == null) {
        Box(frame.border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(10.dp)))
    } else {
        Image(bitmap, contentDescription = null, modifier = frame, contentScale = ContentScale.Crop)
    }
}

@Composable
private fun RemoveBadge(onClick: () -> Unit, modifier: Modifier) {
    Surface(
        onClick = onClick,
        modifier = modifier.padding(2.dp).size(22.dp).semantics { contentDescription = "Retirer la photo" },
        shape = CircleShape,
        color = Color.Black.copy(alpha = 0.6f),
    ) {
        Box(contentAlignment = Alignment.Center) {
            Icon(Icons.Default.Close, contentDescription = null, tint = Color.White, modifier = Modifier.size(14.dp))
        }
    }
}

/**
 * The photos of a message in its bubble; tapping one opens them full screen. `photos` empty means the
 * server purged them: « Photo non conservée ».
 */
@Composable
internal fun BubblePhotos(messageId: String, photos: List<PhotoAttachment>) {
    if (photos.isEmpty()) {
        Text(
            "Photo non conservée",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        return
    }
    var viewing by remember { mutableStateOf<Int?>(null) }
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        photos.forEach { photo ->
            LoadedPhoto(messageId, photo.index, maxSide = 400) { bitmap ->
                Box(
                    modifier = Modifier
                        .size(if (photos.size == 1) 160.dp else 90.dp)
                        .testTag(UiTags.CHAT_PHOTO)
                        .clickable(enabled = bitmap != null) { viewing = photo.index },
                ) {
                    if (bitmap != null) Thumb(bitmap, Modifier.fillMaxSize())
                }
            }
        }
    }
    viewing?.let { start ->
        PhotoViewer(messageId, photos, start = photos.indexOfFirst { it.index == start }.coerceAtLeast(0)) { viewing = null }
    }
}

/** Loads a photo and hands its bitmap to [content]; `null` while loading, and when it cannot be read. */
@Composable
private fun LoadedPhoto(
    messageId: String,
    index: Int,
    maxSide: Int,
    content: @Composable (ImageBitmap?) -> Unit,
) {
    val load = LocalPhotoLoader.current
    val bitmap by produceState<ImageBitmap?>(null, messageId, index) {
        value = try {
            load(messageId, index)?.let { decodePhoto(it, maxSide) }
        } catch (e: Exception) {
            null
        }
    }
    content(bitmap)
}

@Composable
private fun PhotoViewer(messageId: String, photos: List<PhotoAttachment>, start: Int, onClose: () -> Unit) {
    Dialog(
        onDismissRequest = onClose,
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(modifier = Modifier.fillMaxSize().uiTagRoot().testTag(UiTags.CHAT_PHOTO_VIEWER), color = Color.Black) {
            val pager = rememberPagerState(initialPage = start) { photos.size }
            Box(Modifier.fillMaxSize()) {
                HorizontalPager(pager, modifier = Modifier.fillMaxSize()) { page ->
                    LoadedPhoto(messageId, photos[page].index, maxSide = 2048) { bitmap ->
                        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                            if (bitmap != null) {
                                Image(bitmap, contentDescription = "Photo", modifier = Modifier.fillMaxSize(), contentScale = ContentScale.Fit)
                            }
                        }
                    }
                }
                IconButton(onClick = onClose, modifier = Modifier.align(Alignment.TopEnd).padding(8.dp)) {
                    Icon(Icons.Default.Close, contentDescription = "Fermer la photo", tint = Color.White)
                }
            }
        }
    }
}
