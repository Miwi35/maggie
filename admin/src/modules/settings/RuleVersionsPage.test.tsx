import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { RuleVersionsPage } from './RuleVersionsPage'
import type { RuleVersion, RuleVersions } from './ruleVersions'

const notify = vi.fn()

vi.mock('react-admin', () => ({
  useNotify: () => notify,
}))

const version = (over: Partial<RuleVersion> & { version: number }): RuleVersion => ({
  snapshot: { content: `texte v${over.version}` },
  author: 'owner',
  motivatedBy: [],
  revertOf: null,
  note: null,
  createdAt: '2026-11-21T08:30:00',
  ...over,
})

const RULE: RuleVersions = {
  kind: 'skill',
  key: 'courses',
  activeVersion: 3,
  versions: [
    version({
      version: 3,
      snapshot: { content: 'ligne un\nligne deux' },
      note: 'Ajout des quantités',
      motivatedBy: [{ turnId: 't1', at: '2026-11-21T08:30:00' }],
    }),
    version({ version: 2, createdAt: '2026-11-14T10:00:00' }),
    version({ version: 1, createdAt: '2026-11-07T10:00:00' }),
  ],
}

let calls: Array<{ method: string; url: string; body?: string }>

function stubApi(responses: Array<RuleVersions | number> = [RULE], revert = 200) {
  calls = []
  let read = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      calls.push({ method, url: String(input), body: init?.body as string | undefined })
      if (method === 'POST') return new Response('{}', { status: revert })
      const next = responses[Math.min(read++, responses.length - 1)]
      return typeof next === 'number' ? new Response('{}', { status: next }) : new Response(JSON.stringify(next))
    }),
  )
}

const renderPage = () =>
  render(
    <MemoryRouter initialEntries={['/settings/agent/rules/skill/courses']}>
      <Routes>
        <Route path="/settings/agent/rules/:kind/:key" element={<RuleVersionsPage />} />
      </Routes>
    </MemoryRouter>,
  )

const items = () => screen.getAllByTestId('rule-version')

describe('RuleVersionsPage', () => {
  beforeEach(() => notify.mockClear())
  afterEach(() => vi.unstubAllGlobals())

  test('shows the active version in its card and the timeline newest first', async () => {
    stubApi()
    renderPage()

    expect(await screen.findByRole('heading', { name: 'courses' })).toBeInTheDocument()
    expect(screen.getByText('Compétence apprise · version 3 active depuis le 21 nov.')).toBeInTheDocument()
    expect(screen.getByText('Version 3 · active')).toBeInTheDocument()
    expect(screen.getByText('ligne un')).toBeInTheDocument()
    expect(screen.getByText('ligne deux')).toBeInTheDocument()
    expect(items().map((item) => item.textContent)).toEqual([
      expect.stringContaining('v3 · 21 nov. · active'),
      expect.stringContaining('v2 · 14 nov.'),
      expect.stringContaining('v1 · 7 nov.'),
    ])
    expect(calls[0].url).toBe('/agent/rules/skill/courses/versions')
  })

  test('offers to go back on every version but the active one', async () => {
    stubApi()
    renderPage()
    await screen.findByText('Version 3 · active')

    const [active, v2, v1] = items()
    expect(within(active).queryByRole('button')).toBeNull()
    expect(within(v2).getByRole('button', { name: 'Revenir à cette version' })).toBeInTheDocument()
    expect(within(v1).getByRole('button', { name: 'Revenir à cette version' })).toBeInTheDocument()
  })

  test('goes back to a version and shows the new active one', async () => {
    const after: RuleVersions = {
      ...RULE,
      activeVersion: 4,
      versions: [version({ version: 4, snapshot: { content: 'texte v1' }, revertOf: 1 }), ...RULE.versions],
    }
    stubApi([RULE, after])
    renderPage()
    await screen.findByText('Version 3 · active')

    await userEvent.click(within(items()[2]).getByRole('button', { name: 'Revenir à cette version' }))

    expect(await screen.findByText('Version 4 · active')).toBeInTheDocument()
    expect(screen.getByText('texte v1')).toBeInTheDocument()
    const post = calls.find((c) => c.method === 'POST')
    expect(post?.url).toBe('/agent/rules/skill/courses/revert')
    expect(JSON.parse(post?.body ?? '{}')).toEqual({ version: 1 })
    expect(notify).toHaveBeenCalledWith('Version 1 rétablie', { type: 'success' })
  })

  test('notifies when going back fails', async () => {
    stubApi([RULE], 409)
    renderPage()
    await screen.findByText('Version 3 · active')

    await userEvent.click(within(items()[1]).getByRole('button', { name: 'Revenir à cette version' }))

    await waitFor(() => expect(notify).toHaveBeenCalledWith(expect.any(String), { type: 'error' }))
    expect(screen.getByText('Version 3 · active')).toBeInTheDocument()
  })

  test('links each motivating turn to the journal', async () => {
    stubApi()
    renderPage()
    await screen.findByText('Version 3 · active')

    const link = within(items()[0]).getByRole('link', { name: 'tour du 21 nov. 8:30' })
    expect(link).toHaveAttribute('href', '/settings/agent?tab=journal&turn=t1')
    expect(within(items()[1]).queryByRole('link')).toBeNull()
  })

  test('shows nothing for an empty note', async () => {
    stubApi()
    renderPage()
    await screen.findByText('Version 3 · active')

    expect(within(items()[0]).getByText('Ajout des quantités')).toBeInTheDocument()
    expect(items()[1].textContent).toBe('v2 · 14 nov.Revenir à cette version')
  })

  test('says when the rule no longer exists', async () => {
    stubApi([404])
    renderPage()

    expect(await screen.findByText("Cette règle n'existe plus.")).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Retour/ })).toHaveAttribute('href', '/settings/agent')
  })
})
