package com.maggie.app.photo

import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.content.Context
import android.graphics.ImageDecoder
import android.graphics.Bitmap
import android.net.Uri
import com.maggie.app.voice.ScreenshotEncoder

/** An image copied less than this long ago is offered with « Coller l'image » (MAG-1103). */
const val COPIED_IMAGE_WINDOW_MS = 5 * 60_000L

/**
 * When the image in the clipboard was copied, or `null` when it holds no image or a copy older than
 * [COPIED_IMAGE_WINDOW_MS]. Reads only the description: the content is not touched, so Android 12+
 * shows no message for it.
 */
fun copiedImageAt(clipboard: ClipboardManager, now: Long): Long? {
    if (!clipboard.hasPrimaryClip()) return null
    return copiedImageAt(clipboard.primaryClipDescription, now)
}

internal fun copiedImageAt(description: ClipDescription?, now: Long): Long? {
    description ?: return null
    if (!description.hasMimeType("image/*")) return null
    val copiedAt = description.timestamp
    if (copiedAt <= 0L || now - copiedAt > COPIED_IMAGE_WINDOW_MS) return null
    return copiedAt
}

/** The address of the copied image, read when the user takes it (or to draw the pill's thumbnail). */
fun copiedImageUri(clipboard: ClipboardManager): Uri? {
    val clip: ClipData = clipboard.primaryClip ?: return null
    return (0 until clip.itemCount).firstNotNullOfOrNull { clip.getItemAt(it).uri }
}

/** A small preview of [uri] for the pill, `null` when it cannot be read. */
fun copiedImagePreview(context: Context, uri: Uri): Bitmap? = try {
    ImageDecoder.decodeBitmap(ImageDecoder.createSource(context.contentResolver, uri)) { decoder, info, _ ->
        decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        val (width, height) = ScreenshotEncoder.targetSize(info.size.width, info.size.height, PREVIEW_SIDE_PX)
        decoder.setTargetSize(width, height)
    }
} catch (e: Exception) {
    null
}

private const val PREVIEW_SIDE_PX = 200
