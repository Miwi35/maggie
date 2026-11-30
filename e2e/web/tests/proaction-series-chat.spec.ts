import { test, expect, parisDay } from '../fixtures/index.js'
import { assistantText, calledTools, toolResults } from '../helpers/agui.js'
import { callMcpTool } from '../helpers/mcp.js'
import { ChatPanel } from '../pages/ChatPanel.js'
import { HomePage } from '../pages/HomePage.js'

/**
 * A run of Maggie that comes back with no condition is one series (MAG-1076, extends MAG-100).
 *
 * Given an account without any proaction or instruction,
 * When the owner writes « Tous les vendredis à 18 h, faites-moi le point budget »,
 * Then `schedule_proaction` is the only tool called, and it succeeds;
 *   `list_proactions` returns one entry under `series`, with the rule FREQ=WEEKLY;BYDAY=FR,
 *   first on the Friday of next week at 18:00 (Paris); and no `planning` instruction exists.
 *
 * Only the model is scripted (`74-proaction-series-budget.yaml`); the call goes through the real MCP.
 */

test.use({ journeyAccount: 'empty' })

const RULE = 'FREQ=WEEKLY;BYDAY=FR'

/** `day` (YYYY-MM-DD) moved by `offset` days, by calendar arithmetic. */
function daysFrom(day: string, offset: number): string {
  const [year, month, date] = day.split('-').map(Number)

  return new Date(Date.UTC(year, month - 1, date + offset)).toISOString().slice(0, 10)
}

/** The Friday of the week after the current Paris one, as the fake LLM computes it. */
function nextFriday(): string {
  const today = parisDay()
  const weekday = new Date(`${today}T00:00:00Z`).getUTCDay()
  const daysToNextMonday = 7 - (0 === weekday ? 6 : weekday - 1)

  return daysFrom(today, daysToNextMonday + 4)
}

interface Series {
  rrule: string
  scheduledAt: string
}

test('« tous les vendredis à 18 h » creates one series of proactions and no directive', async ({ page, api }) => {
  await new HomePage(page).open()
  const chat = new ChatPanel(page)
  const events = await chat.send('Tous les vendredis à 18 h, faites-moi le point budget')

  expect(calledTools(events)).toEqual(['schedule_proaction'])
  expect(toolResults(events)).toEqual([expect.objectContaining({ toolName: 'schedule_proaction', status: 'success' })])
  expect(assistantText(events)).toContain('Chaque vendredi')

  const listed = await callMcpTool(api, 'list_proactions', {})
  const series = listed.series as Series[]
  expect(series).toHaveLength(1)
  expect(series[0].rrule).toBe(RULE)
  expect(series[0].scheduledAt).toMatch(new RegExp(`^${nextFriday()}T18:00:00`))

  const instructions = (await (await api.get('/agent/instructions?kind=planning')).json()) as unknown[]
  expect(instructions).toEqual([])
})
