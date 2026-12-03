import { test, expect } from '../fixtures/index.js'
import { ChatPanel } from '../pages/ChatPanel.js'
import { HomePage } from '../pages/HomePage.js'

/**
 * A complex request becomes a work in progress (MAG-1081, extends MAG-99).
 *
 * 07x-work-meals-open.yaml has Maggie open the work and end her turn on « je m'en occupe »;
 * 07w-work-meals-run.yaml plays its run in the background, which ticks its steps and writes
 * the report. The report reaches the open thread through Mercure, without a reload, and the
 * work is served as `done` by `GET /agent/work?status=finished`.
 *
 * An account of its own: nothing else writes its chat or opens its works.
 */

test.use({ journeyAccount: 'empty' })

const REQUEST = 'Prépare les repas de la semaine prochaine, fais la liste de courses et dis-moi où c\'est le moins cher.'
const ANSWER = 'Je m\'en occupe, monsieur. Je reviens vers vous quand c\'est prêt.'
const REPORT = /Menus et liste prêts/
const TITLE = 'Repas et courses de la semaine'

interface Work {
  id: string
  title: string
  status: string
  report: string | null
}

test.afterEach(async ({ api }) => {
  const active = (await (await api.get('/agent/work?status=active')).json()) as Work[]
  for (const work of active) {
    await api.post(`/agent/work/${work.id}/stop`)
  }
})

test('a complex request is taken on in the background, and its report lands in the thread', async ({ page, api }) => {
  // Given no work, When the owner asks for the meals, the groceries and the cheapest shop…
  await new HomePage(page).open()
  const chat = new ChatPanel(page)
  await chat.send(REQUEST)

  // Then Maggie answers she is on it, and the report follows without a reload.
  await expect(chat.bubbles(ANSWER)).toHaveCount(1)
  await expect(chat.message(REPORT)).toBeVisible({ timeout: 30_000 })

  // And the work is served as done, with its report.
  await expect
    .poll(async () => {
      const finished = (await (await api.get('/agent/work?status=finished')).json()) as Work[]
      return finished.find((work) => work.title === TITLE)?.status
    })
    .toBe('done')
  const finished = (await (await api.get('/agent/work?status=finished')).json()) as Work[]
  expect(finished.find((work) => work.title === TITLE)?.report).toMatch(REPORT)
})
