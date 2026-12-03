import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { ThemeProvider } from '@mui/material/styles'
import { ChatWidget } from './ChatWidget'
import { veilleuseDarkTheme } from '../../theme'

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
vi.mock('../../hooks/useAgUiStream', () => ({
  useAgUiStream: () => ({ send: vi.fn(), isStreaming: false }),
}))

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

function feed(): MockEventSource {
  const es = MockEventSource.instances.find((i) =>
    new URL(i.url, 'http://localhost').searchParams.getAll('match').includes('/work/user-1'),
  )
  if (!es) throw new Error('No subscription to the work topic')
  return es
}

function chatStream(): MockEventSource {
  const es = MockEventSource.instances.find((i) => new URL(i.url, 'http://localhost').searchParams.getAll('match').includes('/chat/user-1'),
  )
  if (!es) throw new Error('No subscription to the chat topic')
  return es
}

const work = {
  id: 'w1',
  title: 'Remboursement de la mutuelle',
  status: 'running',
  now: "J'attends le virement de la mutuelle",
  steps: [
    { label: 'a', done: true },
    { label: 'b', done: true },
    { label: 'c', done: false },
    { label: 'd', done: false },
  ],
  answerMessageId: 'm1',
  createdAt: '2026-11-26T09:00:00Z',
}

const answer = { id: 'm1', role: 'assistant', content: "Je m'en occupe, monsieur.", createdAt: '2026-11-26T09:00:00Z' }

const deleteEvent = {
  id: 'a1',
  toolName: 'delete_task',
  arguments: {},
  summary: 'Supprimer la tâche « Vieille »',
  status: 'pending',
  result: null,
  createdAt: '2026-11-26T08:00:00.000Z',
  expiresAt: new Date(Date.now() + 3_600_000).toISOString(),
}

const props = {
  open: true,
  sidebarTab: 'chat' as const,
  onTabChange: vi.fn(),
  onClose: vi.fn(),
  onUnread: vi.fn(),
  agentState: 'idle' as const,
  onAgentStateChange: vi.fn(),
  contexts: [],
  onContextsChange: vi.fn(),
  toolCalls: [],
  onToolCallsChange: vi.fn(),
}

function Where() {
  const location = useLocation()
  return <div data-testid="where">{location.pathname + location.search}</div>
}

function stubFetch(active: unknown[] = [], stop: (url: string) => number = () => 200, approvals: unknown[] = [], messages: unknown[] = []) {
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    if (init?.method === 'POST') {
      return Promise.resolve({ ok: stop(url) < 300, status: stop(url), json: () => Promise.resolve({}) })
    }
    let body: unknown = []
    if (url.includes('/agent/work')) body = active
    else if (url.includes('/agent/approvals')) body = approvals
    else if (url.includes('/agent/messages')) body = messages
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderWidget() {
  return render(
    <MemoryRouter>
      <ThemeProvider theme={veilleuseDarkTheme}>
        <ChatWidget {...props} />
      </ThemeProvider>
      <Where />
    </MemoryRouter>,
  )
}

const publish = (source: MockEventSource, data: unknown) =>
  act(() => source.onmessage?.({ data: JSON.stringify(data) } as MessageEvent))

describe('ChatWidget work line (MAG-1091)', () => {
  beforeEach(() => {
    MockEventSource.instances = []
    vi.stubGlobal('EventSource', MockEventSource)
    localStorage.setItem('user', JSON.stringify({ id: 'user-1' }))
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    localStorage.clear()
  })

  test('a running work published on Mercure shows its line under the answer', async () => {
    stubFetch([], () => 200, [], [answer])
    renderWidget()
    await screen.findByText("Je m'en occupe, monsieur.")
    expect(screen.queryByTestId('work-line')).not.toBeInTheDocument()

    publish(feed(), work)

    const line = await screen.findByTestId('work-line')
    expect(within(line).getByTestId('work-line-now')).toHaveTextContent("J'attends le virement de la mutuelle…")
    expect(within(line).getByTestId('work-line-detail')).toHaveTextContent('Remboursement de la mutuelle · 2 étapes sur 4')
    expect(within(line).getByRole('button', { name: 'Arrêter' })).toBeInTheDocument()
    const bubble = screen.getByText("Je m'en occupe, monsieur.")
    expect(bubble.compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  test('a work loaded at start shows its line, at the end of the thread when its answer is not loaded', async () => {
    stubFetch([work])
    renderWidget()
    expect(await screen.findByTestId('work-line')).toBeInTheDocument()
  })

  test('a finished work removes its line', async () => {
    stubFetch([work])
    renderWidget()
    await screen.findByTestId('work-line')

    publish(feed(), { ...work, status: 'done', finishedAt: '2026-11-26T10:00:00Z' })
    await waitFor(() => expect(screen.queryByTestId('work-line')).not.toBeInTheDocument())

    publish(feed(), work)
    await screen.findByTestId('work-line')
    publish(feed(), { ...work, status: 'stopped' })
    await waitFor(() => expect(screen.queryByTestId('work-line')).not.toBeInTheDocument())
  })

  test('Arrêter stops the work', async () => {
    const user = userEvent.setup()
    const fetchMock = stubFetch([work])
    renderWidget()

    await user.click(await screen.findByTestId('work-line-stop'))

    expect(fetchMock).toHaveBeenCalledWith('/agent/work/w1/stop', expect.objectContaining({ method: 'POST' }))
    await waitFor(() => expect(screen.queryByTestId('work-line')).not.toBeInTheDocument())
  })

  test('a 409 removes the line without an error', async () => {
    const user = userEvent.setup()
    stubFetch([work], () => 409)
    renderWidget()

    await user.click(await screen.findByTestId('work-line-stop'))

    await waitFor(() => expect(screen.queryByTestId('work-line')).not.toBeInTheDocument())
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  test('the line opens Réglages › Maggie › Travaux', async () => {
    const user = userEvent.setup()
    stubFetch([work])
    renderWidget()

    await user.click(await screen.findByTestId('work-line-now'))

    expect(screen.getByTestId('where')).toHaveTextContent('/settings/agent?tab=travaux')
  })

  test('the work stopped line shows as a decision line without actionId', async () => {
    stubFetch()
    renderWidget()

    const stopped = {
      id: 'd1',
      role: 'decision',
      content: 'Travail arrêté : ce qui était fait reste fait',
      createdAt: '2026-11-26T10:00:00Z',
      decision: { answer: 'work_stopped' },
    }
    await waitFor(() => {
      publish(chatStream(), stopped)
      expect(screen.getByText(stopped.content)).toBeInTheDocument()
    })
  })

  test('a card of a stopped work published denied leaves the pending state', async () => {
    stubFetch([], () => 200, [deleteEvent])
    renderWidget()
    await screen.findByRole('button', { name: 'Autoriser' })

    publish(feed(), { ...deleteEvent, status: 'denied' })

    await waitFor(() => expect(screen.getByTestId('approval-card')).toHaveAttribute('data-status', 'denied'))
    expect(screen.queryByRole('button', { name: 'Autoriser' })).not.toBeInTheDocument()
  })
})
