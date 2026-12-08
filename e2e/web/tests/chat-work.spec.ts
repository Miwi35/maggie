import { test, expect, e2eNow } from '../fixtures/index.js'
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
  proactionId: string | null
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

/**
 * Stopping a work withdraws the cards it left and says so in the thread (MAG-1095).
 *
 * 07u-work-tidy-open.yaml opens the work; 07t-work-tidy-run.yaml has its run ask to delete a task —
 * `delete_*` is held, so a card — and wait for the answer. The stop button comes with MAG-1091: the
 * journey stops through the API, and the open chat updates through Mercure.
 */
test('stopping a work takes its card away and leaves its line in the thread', async ({ page, api }) => {
  // Given no work, When the owner asks to tidy his old tasks…
  await new HomePage(page).open()
  const chat = new ChatPanel(page)
  await chat.send('Fais le tri dans mes vieilles tâches et supprime celles qui traînent.')

  // Then a deletion card waits in the chat.
  const card = chat.approvalCards.first()
  await expect(card).toHaveAttribute('data-status', 'pending', { timeout: 30_000 })
  await expect(card.getByRole('button', { name: 'Autoriser' })).toBeVisible()
  const actionId = await card.evaluate((el) => el.getAttribute('data-approval-id') ?? '')

  // When the work is stopped…
  const active = (await (await api.get('/agent/work?status=active')).json()) as Work[]
  const work = active.find((w) => w.title === 'Tri des vieilles tâches')
  expect(work, 'the tidying work is not running').toBeDefined()
  expect((await api.post(`/agent/work/${work!.id}/stop`)).status()).toBe(200)

  // Then the card is taken away without a reload, and the line says the work stopped.
  await expect(card).toHaveAttribute('data-status', 'denied')
  await expect(card.getByRole('button', { name: 'Autoriser' })).toHaveCount(0)
  await expect(chat.bubbles('Travail arrêté : ce qui était fait reste fait')).toBeVisible()

  // And the held action is denied.
  const pending = (await (await api.get('/agent/approvals?status=pending')).json()) as { id: string }[]
  expect(pending.map((action) => action.id)).not.toContain(actionId)
})

const MUTUELLE_REQUEST = 'Surveille le remboursement de la mutuelle et préviens-moi quand il arrive.'
const MUTUELLE_TITLE = 'Remboursement de la mutuelle'
const MUTUELLE_REPORT = /Le remboursement de la mutuelle est arrivé/

test('a waiting work comes back from its proaction, and its report lands in the thread (MAG-1083)', async ({ page, api }) => {
  test.setTimeout(240_000)
  // Given the work « Remboursement de la mutuelle » is waiting, with the proaction that brings it back…
  await new HomePage(page).open()
  const chat = new ChatPanel(page)
  await chat.send(MUTUELLE_REQUEST)
  let proactionId: string | null = null
  await expect
    .poll(async () => {
      const active = (await (await api.get('/agent/work?status=active')).json()) as Work[]
      const work = active.find((w) => w.title === MUTUELLE_TITLE)
      proactionId = work?.status === 'waiting' ? work.proactionId : null
      return proactionId
    })
    .not.toBeNull()

  // When it falls due (moved to a minute ago, the way the agenda would: the manual trigger needs the owner's role)…
  const moved = await api.patch(`/api/events/${proactionId}`, {
    headers: { 'Content-Type': 'application/merge-patch+json' },
    data: { startAt: new Date(e2eNow().getTime() - 60_000).toISOString() },
  })
  expect(moved.ok(), `PATCH /api/events/${proactionId} answered ${moved.status()}: ${await moved.text()}`).toBe(true)

  // Then the report arrives in the thread without a reload, and the work is done.
  await expect(chat.message(MUTUELLE_REPORT)).toBeVisible({ timeout: 150_000 })
  await expect
    .poll(async () => {
      const finished = (await (await api.get('/agent/work?status=finished')).json()) as Work[]
      return finished.find((work) => work.title === MUTUELLE_TITLE)?.status
    })
    .toBe('done')
})

/**
 * The activity line of a work in progress, and Réglages › Maggie › Travaux (MAG-1091).
 *
 * 07z-work-mutuelle-open.yaml opens the work and 07y-work-mutuelle-run.yaml has its run end
 * waiting for the transfer, with a next check tomorrow at 9:00.
 */
test('a work in progress shows its line in the chat, its row in the settings, and stops from there', async ({ page }) => {
  // Given no work, When the owner asks to watch the mutuelle refund…
  await new HomePage(page).open()
  const chat = new ChatPanel(page)
  await chat.send('Surveille le remboursement de la mutuelle et préviens-moi quand il arrive.')

  // Then the line sits under the answer, with the stop button.
  await expect(chat.bubbles('Je m\'en occupe, monsieur. Je vous préviens quand il arrive.')).toHaveCount(1)
  const line = chat.workLine('Remboursement de la mutuelle')
  await expect(line).toContainText('J\'attends le virement de la mutuelle…', { timeout: 30_000 })
  await expect(chat.workLineStop).toBeVisible()

  // When he clicks the line, Then the Travaux tab shows the work waiting.
  await line.getByTestId('work-line-now').click()
  await expect(page).toHaveURL(/settings\/agent\?tab=travaux/)
  const row = page.getByTestId('work-row').filter({ hasText: 'Remboursement de la mutuelle' })
  await expect(row).toContainText('En attente')
  await expect(row).toContainText('Le virement sur le compte courant')
  await expect(row).toContainText('demain 9:00')

  // When he stops it from the row, Then it moves to « Terminés ».
  await row.getByRole('button', { name: 'Arrêter' }).click()
  await expect(row).toHaveCount(0)
  await expect(page.getByTestId('work-finished-row').filter({ hasText: 'Remboursement de la mutuelle' })).toBeVisible()

  // And in the chat the line is gone and the stop line is in the thread.
  await expect(line).toHaveCount(0)
  await expect(chat.bubbles('Travail arrêté : ce qui était fait reste fait')).toBeVisible()
})

test('a work opened by POST /agent/chat points at its answer (MAG-1100)', async ({ api }) => {
  // Given no work, When the request is sent by POST /agent/chat…
  const response = await api.post('/agent/chat', {
    data: { message: 'Surveille le remboursement de la mutuelle et préviens-moi quand il arrive.' },
  })
  expect(response.ok()).toBe(true)
  const { messages } = (await response.json()) as { messages: { id: string }[] }

  // Then the active work points at the answer returned.
  await expect
    .poll(async () => {
      const active = (await (await api.get('/agent/work?status=active')).json()) as (Work & { answerMessageId: string })[]
      return active.find((work) => work.title === 'Remboursement de la mutuelle')?.answerMessageId
    })
    .toBe(messages[1].id)
})

test('Arrêter on the line of a work takes its card away and leaves the stop line (MAG-1091)', async ({ page }) => {
  // Given the work « Tri des vieilles tâches » and its deletion card in the chat…
  await new HomePage(page).open()
  const chat = new ChatPanel(page)
  await chat.send('Fais le tri dans mes vieilles tâches et supprime celles qui traînent.')
  const card = chat.approvalCards.first()
  await expect(card).toHaveAttribute('data-status', 'pending', { timeout: 30_000 })

  // When he clicks « Arrêter » on the activity line…
  await chat.workLine('Tri des vieilles tâches').getByTestId('work-line-stop').click()

  // Then the card is taken away and the line says the work stopped.
  await expect(card).toHaveAttribute('data-status', 'denied')
  await expect(chat.workLine('Tri des vieilles tâches')).toHaveCount(0)
  await expect(chat.bubbles('Travail arrêté : ce qui était fait reste fait')).toBeVisible()
})
