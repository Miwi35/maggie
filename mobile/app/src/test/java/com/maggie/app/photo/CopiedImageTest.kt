package com.maggie.app.photo

import android.content.ClipDescription
import io.mockk.every
import io.mockk.mockk
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class CopiedImageTest {

    private val now = 10_000_000L

    private fun description(mime: String, copiedAt: Long): ClipDescription {
        val description = mockk<ClipDescription>()
        every { description.hasMimeType(any()) } answers { mime.startsWith("image/") && firstArg<String>() == "image/*" }
        every { description.timestamp } returns copiedAt
        return description
    }

    @Test
    fun `an image copied a minute ago is offered`() {
        assertEquals(now - 60_000, copiedImageAt(description("image/png", now - 60_000), now))
    }

    @Test
    fun `one copied six minutes ago is not`() {
        assertNull(copiedImageAt(description("image/png", now - 6 * 60_000), now))
    }

    @Test
    fun `a copied text is not`() {
        assertNull(copiedImageAt(description("text/plain", now - 1_000), now))
    }

    @Test
    fun `an empty clipboard offers nothing`() {
        assertNull(copiedImageAt(null as ClipDescription?, now))
    }
}
