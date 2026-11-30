import { useState } from 'react'
import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest'
import { act, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { renderWithTheme } from '../../test/renderWithTheme'
import { ChatWidget } from './ChatWidget'
import type { ContextState } from '../mind/types'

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

// A stream that stays open from `send` until `stop` (or `end`), like the real one.
const stream = vi.hoisted(() => ({
  callbacks: {} as Record<string, (...args: string[]) => void>,
  send: vi.fn(),
  steer: vi.fn(),
  stop: vi.fn(),
  end: () => {},
}))
vi.mock('../../hooks/useAgUiStream', async () => {
  const { useState } = await import('react')
  return {
    useAgUiStream: (callbacks: Record<string, (...args: string[]) => void>) => {
      stream.callbacks = callbacks
      const [isStreaming, setIsStreaming] = useState(false)
      stream.end = () => setIsStreaming(false)
      return {
        isStreaming,
        send: (...args: unknown[]) => {
          stream.send(...args)
          setIsStreaming(true)
          return new Promise<void>(() => {})
        },
        steer: (...args: unknown[]) => stream.steer(...args),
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

const QUESTION = 'Cale-moi une séance de sport cette semaine.'
const STEER = "Plutôt jeudi, mercredi j'ai le rugby."

const HISTORY = [
  { id: 'm-1', role: 'user', content: 'Ajoute du parmesan', createdAt: '2026-10-05T10:00:00Z' },
  { id: 'm-2', role: 'assistant', content: 'Parmesan ajouté.', createdAt: '2026-10-05T10:00:05Z' },
]

function stubApi(history: unknown[] = HISTORY) {
  const reply = (body: unknown) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) })
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      if (url.includes('/agent/contexts')) return reply([])
      if (url.includes('/agent/messages')) return reply(history)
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

const field = () => screen.getByPlaceholderText('Demander à Maggie…') as HTMLInputElement


async function askAndStartAnswer(user: ReturnType<typeof userEvent.setup>) {
  await screen.findByText('Parmesan ajouté.')
  await user.type(field(), QUESTION)
  await user.click(screen.getByRole('button', { name: 'Envoyer' }))
  await screen.findByTestId('chat-stop')
  act(() => {
    stream.callbacks.onRunStarted()
    stream.callbacks.onTextStart('a-9')
    stream.callbacks.onTextDelta('a-9', 'Je regarde')
  })
  await screen.findByText('Je regarde')
}

describe('ChatWidget — a message sent while Maggie answers (MAG-1087)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.stubGlobal('EventSource', MockEventSource)
    MockEventSource.instances = []
    stream.send.mockReset()
    stream.steer.mockReset()
    localStorage.setItem('user', JSON.stringify({ id: 'user-1' }))
    stubApi()
  })

  afterEach(() => {
    localStorage.removeItem('user')
  })

  test('the field stays free while Maggie answers', async () => {
    const user = userEvent.setup()
    renderWithTheme(<Host />)
    await askAndStartAnswer(user)

    expect(field()).toBeEnabled()
    await user.type(field(), STEER)
    expect(field()).toHaveValue(STEER)
    expect(screen.getByRole('button', { name: 'Envoyer' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Arrêter Maggie' })).toBeVisible()
  })

  test('a message sent during a turn does not cut the turn being shown', async () => {
    stream.steer.mockReturnValue(new Promise(() => {}))
    const user = userEvent.setup()
    renderWithTheme(<Host />)
    await askAndStartAnswer(user)

    await user.type(field(), STEER)
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))

    expect(stream.steer).toHaveBeenCalledWith(STEER, expect.any(String))
    expect(stream.send).toHaveBeenCalledTimes(1)
    expect(screen.getByText(STEER)).toBeInTheDocument()
    expect(screen.getByTestId('chat-stop')).toBeInTheDocument()
    act(() => stream.callbacks.onTextDelta('a-9', ' votre agenda'))
    expect(await screen.findByText('Je regarde votre agenda')).toBeInTheDocument()
  })

  test('a joined message shows « Pris en compte »', async () => {
    stream.steer.mockResolvedValue({ joined: true, messageId: 'm-7', turnMessageId: 'm-5' })
    const user = userEvent.setup()
    renderWithTheme(<Host />)
    await askAndStartAnswer(user)

    await user.type(field(), STEER)
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))

    const tag = await screen.findByTestId('chat-joined')
    expect(tag).toHaveTextContent('Pris en compte')
    expect(screen.getAllByTestId('chat-joined')).toHaveLength(1)
  })

  test('a message loaded with joinedTurnId shows « Pris en compte »', async () => {
    stubApi([...HISTORY, { id: 'm-3', role: 'user', content: STEER, createdAt: '2026-10-05T11:00:00Z', joinedTurnId: 'm-1' }])
    renderWithTheme(<Host />)

    await screen.findByText(STEER)
    expect(await screen.findByTestId('chat-joined')).toHaveTextContent('Pris en compte')
  })

  test('a message that did not join gets its answer from the chat topic', async () => {
    stream.steer.mockResolvedValue({ joined: false })
    const user = userEvent.setup()
    renderWithTheme(<Host />)
    await askAndStartAnswer(user)

    await user.type(field(), STEER)
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))
    await waitFor(() => expect(stream.steer).toHaveBeenCalled())
    publish({ id: 'm-7', role: 'user', content: STEER, createdAt: new Date().toISOString() })
    publish({ id: 'a-7', role: 'assistant', content: 'Entendu, jeudi.', createdAt: new Date().toISOString() })

    expect(await screen.findByText('Entendu, jeudi.')).toBeInTheDocument()
    expect(screen.queryByTestId('chat-joined')).not.toBeInTheDocument()
  })
})
