package com.maggie.app.photo

import android.content.Context
import android.net.Uri
import androidx.core.content.FileProvider
import java.io.File

/**
 * The files a photo waits in before it is encoded (MAG-1103): the camera writes into one, and an image
 * pasted from the keyboard is copied into one while its permission still holds. Always in
 * `cacheDir/photos/`, and deleted by [discard] once the photo is encoded.
 */
object PhotoFiles {
    private fun directory(context: Context): File = File(context.cacheDir, "photos").also { it.mkdirs() }

    private fun authority(context: Context) = "${context.packageName}.photos"

    fun newUri(context: Context): Uri {
        val file = File.createTempFile("photo-", ".jpg", directory(context))
        return FileProvider.getUriForFile(context, authority(context), file)
    }

    /** The content of [source] copied to a file of ours, `null` when it cannot be read. */
    fun copy(context: Context, source: Uri): Uri? = try {
        val target = newUri(context)
        val input = context.contentResolver.openInputStream(source)
        val output = context.contentResolver.openOutputStream(target, "wt")
        if (input == null || output == null) {
            input?.close()
            output?.close()
            discard(context, target)
            null
        } else {
            input.use { i -> output.use { o -> i.copyTo(o) } }
            target
        }
    } catch (e: Exception) {
        null
    }

    /** Deletes the file behind [uri] when it is one of ours; anything else is left alone. */
    fun discard(context: Context, uri: Uri) {
        if (uri.authority != authority(context)) return
        val name = uri.lastPathSegment ?: return
        File(directory(context), name).delete()
    }
}
