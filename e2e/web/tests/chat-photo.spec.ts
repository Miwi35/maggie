import { fileURLToPath } from 'node:url'
import { test, expect } from '../fixtures/index.js'
import { ChatPanel } from '../pages/ChatPanel.js'
import { HomePage } from '../pages/HomePage.js'

/**
 * A receipt photo sent from the admin (MAG-1104, extends MAG-99).
 *
 * The owner attaches an image through « + », asks what the receipt comes to and sends: the bubble
 * shows the photo, the fake model (02-photo-receipt.yaml) answers from it, and the history carries
 * the photo. It is still there after a reload and opens full size; a follow-up question without
 * a photo is answered from the photo kept with the earlier message
 * (02-photo-receipt-followup.yaml). Another user cannot read it.
 *
 * An account of its own: nothing else writes its chat.
 */

test.use({ journeyAccount: 'empty' })

const RECEIPT = fileURLToPath(new URL('../media/receipt.jpg', import.meta.url))

interface AgentMessage {
  id: string
  role: string
  content: string
  photos?: { index: number; url: string }[]
}

test('a receipt photo is sent, kept, shown again after a reload and readable by its owner only', async ({
  page,
  api,
  otherUser,
}) => {
  await new HomePage(page).open()
  const chat = new ChatPanel(page)

  // Given the chat open, When the owner attaches a photo, writes and sends…
  await chat.addPhotos([RECEIPT])
  await chat.input.fill('Combien fait ce ticket ?')
  await expect(chat.sendButton).toBeEnabled()
  await chat.submit()

  // …Then the bubble shows the photo and Maggie answers from it.
  await expect(chat.draftPhotos).toHaveCount(0)
  await expect(chat.photos).toHaveCount(1)
  await expect(chat.message('Ce ticket fait 14,50 €.')).toBeVisible()

  const history = (await (await api.get('/agent/messages?limit=10')).json()) as AgentMessage[]
  const sent = history.find((m) => m.role === 'user' && (m.photos?.length ?? 0) === 1)
  expect(sent, 'the message with its photo is in the history').toBeDefined()
  const photoUrl = sent!.photos![0].url

  // When the owner reloads the page, Then the photo is still there and opens full size.
  await page.reload()
  await chat.open()
  await expect(chat.photos).toHaveCount(1)
  await chat.photos.first().click()
  await expect(page.getByRole('img', { name: 'Photo en grand' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('img', { name: 'Photo en grand' })).toBeHidden()

  // When he asks about the receipt without a photo, Then Maggie answers from the one kept.
  await chat.send('Et le café était à combien ?')
  await expect(chat.message('Le café était à 6,90 €.')).toBeVisible()

  // Then another user is refused the photo.
  expect((await api.get(photoUrl)).status()).toBe(200)
  expect((await otherUser.api.get(photoUrl)).status()).toBe(403)
})
