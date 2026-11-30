import { test, expect } from '../fixtures/index.js'
import { withLock } from '../helpers/chatLock.js'
import { AdminShell } from '../pages/AdminShell.js'
import { ROUTES } from '../pages/routes.js'

/**
 * A rule of Maggie and its versions — MAG-1088 (amélioration continue, part G, extends MAG-103).
 *
 * Given a skill created then edited through the admin's API (two versions), When the owner opens
 * Réglages › Maggie › Compétences and clicks its name, Then « Version 2 · active » shows the edited
 * text and v1 offers « Revenir à cette version »; going back to v1 makes « Version 3 · active » carry
 * v1's text, and v2 offers to go back in turn.
 */

test.use({ journeyAccount: 'standard' })

const SKILL = 'regle-versions-e2e'
const FIRST = 'Première consigne de la règle (MAG-1088).'
const SECOND = 'Seconde consigne, corrigée (MAG-1088).'

test('going back to an earlier version of a skill adds a version with its text', async ({ page, api }) => {
  // A skill writes to the skills folder of the simulated bucket, which the memory journeys share.
  await withLock('memory-folder', async () => {
    const created = await api.post('/agent/skills', {
      data: { name: SKILL, description: 'Règle de test des versions', tags: ['e2e'], content: FIRST },
    })
    expect(created.status(), await created.text()).toBe(201)

    try {
      const edited = await api.put(`/agent/skills/${SKILL}`, { data: { content: SECOND } })
      expect(edited.status(), await edited.text()).toBe(200)

      const shell = new AdminShell(page)
      await shell.goto(ROUTES.agentSettings)
      await page.getByRole('tab', { name: 'Compétences' }).click()
      await page.getByRole('link', { name: SKILL }).click()

      await expect(page.getByText('Version 2 · active')).toBeVisible()
      await expect(page.getByText(SECOND)).toBeVisible()
      const versions = page.getByTestId('rule-version')
      await expect(versions).toHaveCount(2)
      await expect(versions.nth(1).getByRole('button', { name: 'Revenir à cette version' })).toBeVisible()

      await versions.nth(1).getByRole('button', { name: 'Revenir à cette version' }).click()

      await expect(page.getByText('Version 3 · active')).toBeVisible()
      await expect(page.getByText(FIRST)).toBeVisible()
      await expect(versions).toHaveCount(3)
      await expect(versions.nth(1).getByRole('button', { name: 'Revenir à cette version' })).toBeVisible()
    } finally {
      await api.delete(`/agent/skills/${SKILL}`)
    }
  })
})
