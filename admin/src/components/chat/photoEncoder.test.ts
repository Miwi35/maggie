import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest'
import { encodePhoto } from './photoEncoder'

const drawImage = vi.fn()
const toBlob = vi.fn()
const createImageBitmapMock = vi.fn()

function useBitmap(width: number, height: number) {
  createImageBitmapMock.mockResolvedValue({ width, height, close: vi.fn() })
}

describe('encodePhoto', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    drawImage.mockReset()
    toBlob.mockReset()
    createImageBitmapMock.mockReset()
    vi.stubGlobal('createImageBitmap', createImageBitmapMock)
    URL.createObjectURL = vi.fn(() => 'blob:preview')
    toBlob.mockImplementation((done: (blob: Blob) => void) => done(new Blob(['jpeg'], { type: 'image/jpeg' })))
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
      fillRect: vi.fn(),
      drawImage,
      fillStyle: '',
    } as unknown as CanvasRenderingContext2D)
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation(toBlob)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  test('brings the long side down to 1568 px', async () => {
    useBitmap(3136, 2000)
    await encodePhoto(new File(['x'], 'big.png', { type: 'image/png' }))
    const [, , , width, height] = drawImage.mock.calls[0]
    expect(width).toBe(1568)
    expect(height).toBe(1000)
  })

  test('never enlarges a small image', async () => {
    useBitmap(400, 300)
    await encodePhoto(new File(['x'], 'small.png', { type: 'image/png' }))
    const [, , , width, height] = drawImage.mock.calls[0]
    expect([width, height]).toEqual([400, 300])
  })

  test('asks for the orientation of the file and sends a JPEG', async () => {
    useBitmap(400, 300)
    const photo = await encodePhoto(new File(['x'], 'a.heic', { type: 'image/heic' }))
    expect(createImageBitmapMock).toHaveBeenCalledWith(expect.any(File), { imageOrientation: 'from-image' })
    expect(toBlob).toHaveBeenCalledWith(expect.any(Function), 'image/jpeg', 0.8)
    expect(photo.media_type).toBe('image/jpeg')
    expect(photo.data).not.toMatch(/^data:/)
    expect(photo.data.length).toBeGreaterThan(0)
    expect(photo.previewUrl).toBe('blob:preview')
  })

  test('rejects an unreadable file', async () => {
    createImageBitmapMock.mockRejectedValue(new DOMException('bad', 'InvalidStateError'))
    await expect(encodePhoto(new File(['x'], 'a.png', { type: 'image/png' }))).rejects.toBeDefined()
  })
})
