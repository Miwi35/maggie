export const MAX_PHOTO_SIDE = 1568

/** What the agent receives for one photo: base64 without the `data:` prefix. */
export interface ChatImage {
  media_type: string
  data: string
}

/** A photo ready to leave, with a local address to show it before the server has it. */
export interface ChatPhoto extends ChatImage {
  previewUrl: string
}

const readBase64 = (blob: Blob): Promise<string> =>
  new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).replace(/^data:[^,]*,/, ''))
    reader.onerror = () => reject(reader.error ?? new Error('unreadable'))
    reader.readAsDataURL(blob)
  })

// Redrawing on a canvas is what turns the file upright, brings it down to size and leaves its metadata behind.
export async function encodePhoto(file: File): Promise<ChatPhoto> {
  const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
  try {
    const scale = Math.min(1, MAX_PHOTO_SIDE / Math.max(bitmap.width, bitmap.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(bitmap.width * scale))
    canvas.height = Math.max(1, Math.round(bitmap.height * scale))
    const context = canvas.getContext('2d')
    if (!context) throw new Error('unreadable')
    context.fillStyle = '#fff'
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.8))
    if (!blob) throw new Error('unreadable')
    return { media_type: 'image/jpeg', data: await readBase64(blob), previewUrl: URL.createObjectURL(blob) }
  } finally {
    bitmap.close?.()
  }
}
