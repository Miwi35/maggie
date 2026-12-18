import { useState } from 'react'
import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest'
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { renderWithTheme } from '../../test/renderWithTheme'
import { ChatWidget } from './ChatWidget'
import type { ContextState } from '../mind/types'

/** Photos in the chat (MAG-1104): « + », Ctrl+V and drag and drop, the bubbles, the limits. */

vi.mock('../../hooks/useVoiceRecorder', () => ({
  useVoiceRecorder: () => ({
    state: 'idle' as const,
    duration: 0,
    error: null,
    startRecording: vi.fn(),
    stopRecording: vi.fn(),
    cancelRecording: vi.fn(),
    resetState: vi.fn(),
  }),
}))
vi.mock('../../hooks/useTranscription', () => ({
  useTranscription: () => ({ transcribe: vi.fn(), loading: false, error: null }),
}))

vi.mock('./photoEncoder', () => ({
  encodePhoto: vi.fn(async (file: File) => {
    if (file.name.startsWith('broken')) throw new Error('unreadable')
    return { media_type: 'image/jpeg', data: `ENC-${file.name}`, previewUrl: `blob:${file.name}` }
  }),
}))

const stream = vi.hoisted(() => ({
  callbacks: {} as Record<string, (...args: string[]) => void>,
  send: vi.fn(),
  stop: vi.fn(),
  end: () => {},
  running: () => {},
}))
vi.mock('../../hooks/useAgUiStream', async () => {
  const { useState } = await import('react')
  return {
    useAgUiStream: (callbacks: Record<string, (...args: string[]) => void>) => {
      stream.callbacks = callbacks
      const [isStreaming, setIsStreaming] = useState(false)
      stream.end = () => setIsStreaming(false)
      stream.running = () => setIsStreaming(true)
      return {
        isStreaming,
        send: (...args: unknown[]) => {
          stream.send(...args)
          setIsStreaming(true)
          return new Promise<void>(() => {})
        },
        steer: vi.fn(),
        stop: () => {
          stream.stop()
          setIsStreaming(false)
        },
      }
    },
  }
})

class MockEventSource {
  static instances: MockEventSource[] = []
  onmessage: ((event: MessageEvent) => void) | null = null
  close = vi.fn()
  constructor(
    public url: string,
    public init?: EventSourceInit,
  ) {
    MockEventSource.instances.push(this)
  }
}

const HISTORY = [
  { id: 'm-1', role: 'user', content: 'Voici un ticket', createdAt: '2026-10-05T10:00:00Z', photos: [{ index: 0, url: '/agent/messages/m-1/photos/0' }] },
  { id: 'm-2', role: 'assistant', content: 'Je le vois.', createdAt: '2026-10-05T10:00:05Z' },
  { id: 'm-3', role: 'user', content: 'Et celle-ci ?', createdAt: '2026-10-05T10:01:00Z', photos: [] },
  { id: 'm-4', role: 'assistant', content: 'Elle a disparu.', createdAt: '2026-10-05T10:01:05Z' },
]

function stubApi() {
  const reply = (body: unknown) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) })
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      if (url.includes('/photos/')) return reply({ index: 0, url: 'https://files/p.jpg', expiresAt: 'x' })
      if (url.includes('/chat/interrupt')) return reply({ id: 'a-int', role: 'assistant' })
      if (url.includes('/agent/contexts')) return reply([])
      if (url.includes('/agent/messages')) return reply(HISTORY)
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) })
    }),
  )
}

const noop = vi.fn()

function Host() {
  const [contexts, setContexts] = useState<ContextState[]>([])
  return (
    <ChatWidget
      open
      sidebarTab="chat"
      onTabChange={noop}
      onClose={noop}
      onUnread={noop}
      agentState="idle"
      onAgentStateChange={noop}
      contexts={contexts}
      onContextsChange={setContexts}
      toolCalls={[]}
      onToolCallsChange={noop}
    />
  )
}

function publish(payload: Record<string, unknown>) {
  const source = MockEventSource.instances.find(
    (es) => new URL(es.url, 'http://localhost').searchParams.get('match') === '/chat/user-1',
  )
  if (!source) throw new Error('not subscribed to /chat/user-1')
  act(() => {
    source.onmessage?.({ data: JSON.stringify(payload) } as MessageEvent)
  })
}

const png = (name: string) => new File(['x'], name, { type: 'image/png' })
const field = () => screen.getByPlaceholderText('Demander à Maggie…') as HTMLInputElement
const draftPhoto = (n: number) => within(screen.getByTestId('chat-draft-photos')).getByRole('img', { name: `Photo jointe ${n}` })
const picker = () => screen.getByTestId('chat-photo-input')

async function ready() {
  const user = userEvent.setup()
  renderWithTheme(<Host />)
  await screen.findByText('Elle a disparu.')
  return user
}

describe('ChatWidget — photos', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.stubGlobal('EventSource', MockEventSource)
    MockEventSource.instances = []
    stream.send.mockReset()
    stream.stop.mockReset()
    URL.revokeObjectURL = vi.fn()
    localStorage.setItem('user', JSON.stringify({ id: 'user-1' }))
    stubApi()
  })

  afterEach(() => {
    localStorage.removeItem('user')
  })

  test('the + button adds a photo, and nothing leaves before « Envoyer »', async () => {
    const user = await ready()
    expect(screen.getByRole('button', { name: 'Ajouter une photo' })).toBeInTheDocument()

    await user.upload(picker(), png('a.png'))

    expect(await screen.findByTestId('chat-draft-photos')).toBeInTheDocument()
    expect(draftPhoto(1)).toHaveAttribute('src', 'blob:a.png')
    expect(stream.send).not.toHaveBeenCalled()
  })

  test('pasting an image adds it and pasting text does not', async () => {
    await ready()
    fireEvent.paste(field(), { clipboardData: { files: [], getData: () => 'du texte' } })
    expect(screen.queryByTestId('chat-draft-photos')).not.toBeInTheDocument()

    fireEvent.paste(field(), { clipboardData: { files: [png('cells.png')], getData: () => 'A1\tB1' } })
    expect(screen.queryByTestId('chat-draft-photos')).not.toBeInTheDocument()

    fireEvent.paste(field(), { clipboardData: { files: [png('pasted.png')], getData: () => '' } })
    await screen.findByTestId('chat-draft-photos')
    expect(draftPhoto(1)).toHaveAttribute('src', 'blob:pasted.png')
  })

  test('dropping an image adds it', async () => {
    await ready()
    fireEvent.drop(screen.getByTestId('chat-panel'), { dataTransfer: { files: [png('dropped.png')], types: ['Files'] } })
    await screen.findByTestId('chat-draft-photos')
    expect(draftPhoto(1)).toHaveAttribute('src', 'blob:dropped.png')
  })

  test('a sixth photo is refused and said', async () => {
    const user = await ready()
    await user.upload(picker(), ['1', '2', '3', '4', '5', '6'].map((n) => png(`${n}.png`)))

    await waitFor(() => expect(screen.getAllByRole('img', { name: /^Photo jointe \d$/ })).toHaveLength(5))
    expect(screen.getByText('5 photos au maximum.')).toBeInTheDocument()
  })

  test('a file that cannot be opened is said', async () => {
    const user = await ready()
    await user.upload(picker(), png('broken.png'))
    expect(await screen.findByText("Cette image n'a pas pu être ouverte.")).toBeInTheDocument()
    expect(screen.queryByTestId('chat-draft-photos')).not.toBeInTheDocument()
  })

  test('a cross takes the photo out', async () => {
    const user = await ready()
    await user.upload(picker(), png('a.png'))
    await user.click(await screen.findByRole('button', { name: 'Retirer la photo 1' }))
    expect(screen.queryByTestId('chat-draft-photos')).not.toBeInTheDocument()
  })

  test('photos alone can be sent, and shown in the bubble', async () => {
    const user = await ready()
    expect(screen.getByRole('button', { name: 'Envoyer' })).toBeDisabled()
    await user.upload(picker(), png('a.png'))
    await screen.findByTestId('chat-draft-photos')

    await user.click(screen.getByRole('button', { name: 'Envoyer' }))

    expect(stream.send).toHaveBeenCalledWith('', expect.any(String), undefined, [
      expect.objectContaining({ media_type: 'image/jpeg', data: 'ENC-a.png' }),
    ])
    expect(screen.queryByTestId('chat-draft-photos')).not.toBeInTheDocument()
    expect(document.querySelector('img[alt="Photo 1"][src="blob:a.png"]')).not.toBeNull()
  })

  test('a message with photos waits for the running turn', async () => {
    const user = await ready()
    act(() => stream.running())
    await user.upload(picker(), png('a.png'))
    await screen.findByTestId('chat-draft-photos')
    await user.type(field(), 'Regarde{Enter}')

    expect(screen.getByRole('button', { name: 'Envoyer' })).toBeDisabled()
    expect(stream.send).not.toHaveBeenCalled()
    expect(field()).toHaveValue('Regarde')
    expect(draftPhoto(1)).toBeInTheDocument()
  })

  test('retry sends the same photos', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const user = await ready()
    await user.upload(picker(), png('a.png'))
    await screen.findByTestId('chat-draft-photos')
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))
    act(() => {
      stream.end()
      stream.callbacks.onError('HTTP 502')
    })

    await user.click(await screen.findByRole('button', { name: 'Réessayer' }))

    expect(stream.send).toHaveBeenCalledTimes(2)
    expect(stream.send.mock.calls[1]).toEqual(stream.send.mock.calls[0])
  })

  test('stop brings the photos back into the field', async () => {
    const user = await ready()
    await user.upload(picker(), png('a.png'))
    await screen.findByTestId('chat-draft-photos')
    await user.type(field(), 'Regarde')
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))
    await screen.findByTestId('chat-stop')

    await user.click(screen.getByTestId('chat-stop'))

    await waitFor(() => expect(field()).toHaveValue('Regarde'))
    expect(await screen.findByTestId('chat-draft-photos')).toBeInTheDocument()
    expect(draftPhoto(1)).toHaveAttribute('src', 'blob:a.png')
  })

  test('a message with photos has no edit', async () => {
    const user = await ready()
    await user.upload(picker(), png('a.png'))
    await screen.findByTestId('chat-draft-photos')
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))
    act(() => stream.end())
    publish({ id: 'm-9', role: 'user', content: '', createdAt: new Date().toISOString(), photos: [{ index: 0, url: '/agent/messages/m-9/photos/0' }] })

    let row: HTMLElement | null = document.querySelector('img[src="blob:a.png"]')
    while (row && !within(row).queryByRole('button', { name: 'Actions du message' })) row = row.parentElement
    await user.click(within(row!).getByRole('button', { name: 'Actions du message' }))
    expect(screen.getByRole('menuitem', { name: 'Supprimer' })).toBeInTheDocument()
    expect(screen.queryByTestId('chat-edit-last')).not.toBeInTheDocument()
  })

  test('the echo of a photo without text replaces its own bubble', async () => {
    const user = await ready()
    await user.upload(picker(), png('a.png'))
    await screen.findByTestId('chat-draft-photos')
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))
    const before = document.querySelectorAll('[id^="msg-"]').length

    publish({ id: 'm-9', role: 'user', content: '', createdAt: new Date().toISOString(), photos: [{ index: 0, url: '/agent/messages/m-9/photos/0' }] })

    await waitFor(() => expect(document.getElementById('msg-m-9')).not.toBeNull())
    expect(document.querySelectorAll('[id^="msg-"]')).toHaveLength(before)
  })

  test('the echo of photos the agent did not keep still replaces the local bubble', async () => {
    const user = await ready()
    await user.upload(picker(), png('a.png'))
    await screen.findByTestId('chat-draft-photos')
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))
    const before = document.querySelectorAll('[id^="msg-"]').length

    publish({ id: 'm-9', role: 'user', content: '', createdAt: new Date().toISOString(), photos: [] })

    await waitFor(() => expect(document.getElementById('msg-m-9')).not.toBeNull())
    expect(document.querySelectorAll('[id^="msg-"]')).toHaveLength(before)
  })

  test('the photos of a stored message show again, and a purged one says so', async () => {
    await ready()
    expect(await screen.findByRole('img', { name: 'Photo 1' })).toHaveAttribute('src', 'https://files/p.jpg')
    expect(screen.getByText('Photo non conservée')).toBeInTheDocument()
  })
})
