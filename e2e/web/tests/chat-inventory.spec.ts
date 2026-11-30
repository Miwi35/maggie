import { test, expect } from '../fixtures/index.js'
import { assistantText, calledTools, toolResults } from '../helpers/agui.js'
import { ChatPanel } from '../pages/ChatPanel.js'
import { HomePage } from '../pages/HomePage.js'

/**
 * Maggie reads her inventory when asked what she can do (MAG-1078, extends MAG-99).
 *
 * Given an empty account,
 * When the owner writes « Qu'est-ce que tu sais faire ? »,
 * Then `get_skill` is the only tool called, its result is a success (the inventory is
 *   built on the real stack: registry and MCP), and the answer is shown.
 *
 * Only the model is scripted (`93-inventory.yaml`).
 */

test.use({ journeyAccount: 'empty' })

test('« Qu\'est-ce que tu sais faire ? » reads the inventory, then answers', async ({ page }) => {
  await new HomePage(page).open()
  const chat = new ChatPanel(page)
  const events = await chat.send("Qu'est-ce que tu sais faire ?")

  expect(calledTools(events)).toEqual(['get_skill'])
  expect(toolResults(events)).toEqual([expect.objectContaining({ toolName: 'get_skill', status: 'success' })])
  expect(assistantText(events)).toContain('votre agenda')
})
