import { describe, test, expect, vi, beforeEach } from 'vitest'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { renderWithTheme } from '../../test/renderWithTheme'
import { BubblePhotos, DraftPhotos } from './ChatPhotos'

const auth = () => ({ Authorization: 'Bearer t' })

function stubFetch(handler: (url: string) => { ok: boolean; status?: number; body?: unknown }) {
  const fetchMock = vi.fn((url: string) => {
    const { ok, status = ok ? 200 : 404, body = {} } = handler(url)
    return Promise.resolve({ ok, status, json: () => Promise.resolve(body) })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('DraftPhotos', () => {
  test('shows each preview with its cross', async () => {
    const onRemove = vi.fn()
    const photos = [
      { id: 'p1', media_type: 'image/jpeg', data: 'A', previewUrl: 'blob:1' },
      { id: 'p2', media_type: 'image/jpeg', data: 'B', previewUrl: 'blob:2' },
    ]
    renderWithTheme(<DraftPhotos photos={photos} onRemove={onRemove} />)

    expect(screen.getAllByRole('img')).toHaveLength(2)
    await userEvent.click(screen.getByRole('button', { name: 'Retirer la photo 2' }))
    expect(onRemove).toHaveBeenCalledWith('p2')
  })
})

describe('BubblePhotos', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  test('shows a local preview without asking the agent', () => {
    const fetchMock = stubFetch(() => ({ ok: true }))
    renderWithTheme(<BubblePhotos photos={[{ index: 0, url: 'blob:local' }]} authHeaders={auth} />)

    expect(screen.getByRole('img', { name: 'Photo 1' })).toHaveAttribute('src', 'blob:local')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  test('reads the signed address of the photo of a stored message', async () => {
    const fetchMock = stubFetch(() => ({ ok: true, body: { index: 0, url: 'https://files/p0.jpg', expiresAt: 'x' } }))
    renderWithTheme(<BubblePhotos photos={[{ index: 0, url: '/agent/messages/m-1/photos/0' }]} authHeaders={auth} />)

    expect(await screen.findByRole('img', { name: 'Photo 1' })).toHaveAttribute('src', 'https://files/p0.jpg')
    expect(fetchMock).toHaveBeenCalledWith('/agent/messages/m-1/photos/0', { headers: auth() })
  })

  test('opens the photo full size on a click', async () => {
    stubFetch(() => ({ ok: true, body: { url: 'https://files/p0.jpg' } }))
    renderWithTheme(<BubblePhotos photos={[{ index: 0, url: '/agent/messages/m-1/photos/0' }]} authHeaders={auth} />)

    await userEvent.click(await screen.findByRole('img', { name: 'Photo 1' }))

    expect(await screen.findByRole('img', { name: 'Photo en grand' })).toHaveAttribute('src', 'https://files/p0.jpg')
  })

  test('says the photo is not kept when the list is empty', () => {
    renderWithTheme(<BubblePhotos photos={[]} authHeaders={auth} />)
    expect(screen.getByText('Photo non conservée')).toBeInTheDocument()
  })

  test('says the photo is not kept when the agent answers 404', async () => {
    stubFetch(() => ({ ok: false, status: 404 }))
    renderWithTheme(<BubblePhotos photos={[{ index: 0, url: '/agent/messages/m-1/photos/0' }]} authHeaders={auth} />)
    expect(await screen.findByText('Photo non conservée')).toBeInTheDocument()
  })

  test('asks once more for an address that has expired', async () => {
    let calls = 0
    const fetchMock = stubFetch(() => ({ ok: true, body: { url: `https://files/p0.jpg?v=${++calls}` } }))
    renderWithTheme(<BubblePhotos photos={[{ index: 0, url: '/agent/messages/m-1/photos/0' }]} authHeaders={auth} />)

    const first = await screen.findByRole('img', { name: 'Photo 1' })
    fireEvent.error(first)

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2))
    await waitFor(() => expect(screen.getByRole('img', { name: 'Photo 1' })).toHaveAttribute('src', 'https://files/p0.jpg?v=2'))

    fireEvent.error(screen.getByRole('img', { name: 'Photo 1' }))
    expect(await screen.findByText('Photo non conservée')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})
