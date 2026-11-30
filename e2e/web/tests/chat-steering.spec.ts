import { test, expect } from '../fixtures/index.js'
import { withChatLock } from '../helpers/chatLock.js'
import { ChatPanel } from '../pages/ChatPanel.js'
import { HomePage } from '../pages/HomePage.js'

/**
 * A message sent while Maggie answers joins her turn (MAG-1087, extends MAG-99).
 *
 * 07s-steer-sport-evening.yaml streams its first words slowly: the second message goes out
 * during that turn, shows « Pris en compte », « Arrêter » stays beside « Envoyer », and the
 * answer — which reads the day from the second message — arrives once.
 */

const QUESTION = 'Cale-moi une séance de sport cette semaine, en fin de journée.'
const PRECISION = "Plutôt jeudi, mercredi j'ai le rugby du petit."
const FIRST_WORDS = /Je regarde vos soirées libres/
const ANSWER = 'Entendu, je vous la cale jeudi en fin de journée.'

test('a message sent during a turn joins it and the answer comes once', async ({ otherUser }) => {
  // The first step lasts about 24 s (the phone needs the time), the answer then comes at once.
  test.setTimeout(120_000)
  const { page } = otherUser

  // Under the chat lock, like chat-stop.spec.ts: an answer to another run of the account
  // reaching this window would muddy the counts.
  await withChatLock(async () => {
    await new HomePage(page).open()
    const chat = new ChatPanel(page)
    await chat.open()
    const answersBefore = await chat.bubbles(ANSWER).count()
    const joinedBefore = await chat.joinedTags.count()

    await chat.input.fill(QUESTION)
    await chat.input.press('Enter')
    await expect(chat.message(FIRST_WORDS)).toBeVisible()

    // The field is free and « Arrêter » sits beside « Envoyer » while she works.
    await expect(chat.input).toBeEnabled()
    await chat.input.fill(PRECISION)
    await expect(chat.stopButton).toBeVisible()
    await expect(chat.sendButton).toBeEnabled()
    await chat.sendButton.click()

    await expect(chat.joinedTags).toHaveCount(joinedBefore + 1)
    await expect(chat.bubbles(PRECISION)).toHaveCount(1)

    await expect(chat.bubbles(ANSWER)).toHaveCount(answersBefore + 1, { timeout: 45_000 })
    await expect(chat.stopButton).toBeHidden()
    await expect(chat.bubbles(ANSWER)).toHaveCount(answersBefore + 1)
  })
})
