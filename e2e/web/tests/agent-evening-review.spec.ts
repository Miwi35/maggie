import { test, expect } from '../fixtures/index.js'
import { ChatPanel } from '../pages/ChatPanel.js'
import { AdminShell } from '../pages/AdminShell.js'
import { ROUTES } from '../pages/routes.js'

/**
 * The evening review turns a miss into a preference — MAG-1092 (amélioration continue, part G, extends MAG-103).
 *
 * Given the owner told Maggie « Le digest de ce matin était trop long » (`95-evening-review-digest.yaml`, no tool),
 * When the evening review runs (`POST /e2e/review/{user}`; the fake judge, `00-evening-review-digest-miss.yaml`, files a
 * personal miss of the shipped skill `digest`), Then the chat shows Maggie's evening message, and Réglages › Maggie ›
 * Instructions lists « Digest en trois phrases au plus. » with the chip « Compétence · digest »; its page shows
 * « Version 1 · active », the note « Raté corrigé : … » and the turn it came from.
 *
 * An account of its own, empty: the review reads the turns of that account only.
 */

test.use({ journeyAccount: 'empty' })

const TOKEN = process.env.E2E_LOGIN_TOKEN ?? 'e2e-login-token'
const PREFERENCE = 'Digest en trois phrases au plus.'

test('a miss on the digest becomes a preference of the owner, told in the evening message', async ({ page, api, session }) => {
  const chat = new ChatPanel(page)
  await page.goto('/')
  await chat.send('Le digest de ce matin était trop long')

  const review = await api.post(`/agent/e2e/review/${session.user.id}`, {
    headers: { 'X-E2E-Token': TOKEN, 'Content-Type': 'application/json' },
  })
  expect(review.status(), await review.text()).toBe(200)
  expect(((await review.json()) as { versions: number }).versions).toBe(1)

  await chat.open()
  await expect(chat.panel).toContainText('le digest sera plus court demain', { timeout: 30_000 })

  const shell = new AdminShell(page)
  await shell.goto(ROUTES.agentSettings)
  await page.getByRole('tab', { name: 'Instructions' }).click()
  const row = page.getByRole('row').filter({ hasText: PREFERENCE })
  await expect(row.getByText('Compétence · digest')).toBeVisible()

  await row.getByRole('link', { name: PREFERENCE }).click()
  await expect(page.getByText('Version 1 · active')).toBeVisible()
  await expect(page.getByText(/Raté corrigé : digest trop long/)).toBeVisible()
  await expect(page.getByText(/tour du /)).toBeVisible()
})
