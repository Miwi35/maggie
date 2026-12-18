package com.maggie.app.photo

import android.content.Context
import android.graphics.ImageDecoder
import android.net.Uri
import com.maggie.app.voice.ScreenshotEncoder

/**
 * A photo as the agent takes it (MAG-1103): upright, its long side at most
 * [ScreenshotEncoder.MAX_LONG_SIDE], JPEG — and no metadata, GPS position included, because a
 * JPEG written from a bitmap carries none.
 */
object PhotoEncoder {
    /** The photos a message carries, at most (MAG-1102). */
    const val MAX_PHOTOS = 5

    /** `null` when the image cannot be opened or encoded. */
    fun encode(context: Context, uri: Uri): ByteArray? = try {
        val source = ImageDecoder.createSource(context.contentResolver, uri)
        // The decoder applies the EXIF orientation; software allocation lets the bitmap be compressed.
        val bitmap = ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            val (width, height) = ScreenshotEncoder.targetSize(info.size.width, info.size.height)
            decoder.setTargetSize(width, height)
        }
        try {
            ScreenshotEncoder.encode(bitmap)
        } finally {
            bitmap.recycle()
        }
    } catch (e: Exception) {
        null
    }
}
