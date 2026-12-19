package com.maggie.app.photo

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.ExifInterface
import android.net.Uri
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode
import java.io.File

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PhotoEncoderTest {

    @get:Rule
    val folder = TemporaryFolder()

    private val context: Context = ApplicationProvider.getApplicationContext()

    private fun photo(width: Int, height: Int, exif: ExifInterface.() -> Unit = {}): Uri {
        val file = folder.newFile()
        file.outputStream().use { Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888).compress(Bitmap.CompressFormat.JPEG, 90, it) }
        ExifInterface(file.absolutePath).apply(exif).saveAttributes()
        return Uri.fromFile(file)
    }

    private fun size(bytes: ByteArray): Pair<Int, Int> {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
        return bounds.outWidth to bounds.outHeight
    }

    @Test
    fun `a large photo is brought down to 1568 px`() {
        val bytes = PhotoEncoder.encode(context, photo(3000, 2000))

        assertNotNull(bytes)
        assertEquals(1568 to 1045, size(bytes!!))
    }

    @Test
    fun `a photo taken sideways is sent upright`() {
        val sideways = photo(200, 100) { setAttribute(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_ROTATE_90.toString()) }

        assertEquals(100 to 200, size(PhotoEncoder.encode(context, sideways)!!))
    }

    @Test
    fun `the sent bytes carry no GPS position`() {
        val located = photo(200, 100) {
            setAttribute(ExifInterface.TAG_GPS_LATITUDE, "48/1,51/1,0/1")
            setAttribute(ExifInterface.TAG_GPS_LATITUDE_REF, "N")
            setAttribute(ExifInterface.TAG_GPS_LONGITUDE, "2/1,21/1,0/1")
            setAttribute(ExifInterface.TAG_GPS_LONGITUDE_REF, "E")
        }

        val bytes = PhotoEncoder.encode(context, located)!!

        val sent = File(folder.root, "sent.jpg").also { it.writeBytes(bytes) }
        assertFalse(ExifInterface(sent.absolutePath).getLatLong(FloatArray(2)))
        assertFalse(String(bytes, Charsets.ISO_8859_1).contains("Exif"))
    }

    @Test
    fun `an unreadable image gives null`() {
        val notAnImage = folder.newFile().also { it.writeText("not an image") }

        assertNull(PhotoEncoder.encode(context, Uri.fromFile(notAnImage)))
        assertNull(PhotoEncoder.encode(context, Uri.parse("content://nobody/none")))
    }
}
