import { expect } from '@playwright/test'
import type { Locator, Page, Response } from '@playwright/test'
import { parseAgUiStream } from '../helpers/agui.js'
import { withChatLock } from '../helpers/chatLock.js'
import type { AgUiEvent } from '../helpers/agui.js'

/**
 * Talking to Maggie from the admin's side panel.
 *
 * {@link send} is the helper the ticket asks for: it types a message and waits
 * for the AG-UI run to *finish*, not merely for a bubble to appear. Waiting on
 * the DOM alone is how a chat journey goes flaky — the first delta lands in
 * milliseconds while the tool loop is still running, so an assertion written
 * against the bubble reads a half-built answer.
 *
 * It waits on the `POST /agent/chat/stream` response instead, whose body only
 * completes when the stream does, and hands back the parsed events. With
 * `LLM_PROVIDER=fake` that is the production gateway, tool loop and MCP client
 * — only the model is scripted.
 *
 * The panel has two tabs. "Chat" is the conversation; "Mind" is what Maggie is
 * doing — the tools she has just run. The threads she files the conversation into
 * (« fils ») are not a tab any more: an icon next to the search, in the chat header,
 * opens them in a dialog (MAG-342) — {@link openThreads}. Both are fed by the same
 * stream, so those assertions are the visible half of what {@link send} returns, and
 * worth making: the state behind them lives in `Layout`, above the widget, and a
 * re-render that dropped it would leave the events perfectly correct and the panel
 * empty.
 */
export class ChatPanel {
  readonly panel: Locator
  readonly input: Locator
  readonly chatTab: Locator
  readonly mindTab: Locator
  /** The icon next to the search, in the chat header. */
  readonly threadsButton: Locator
  /** The dialog the icon opens. It is a modal layer of its own, outside the panel's DOM. */
  readonly threadsDialog: Locator
  /** The list of threads — present even while it is empty. */
  readonly contexts: Locator
  /** The Mind panel's "Activité" section. */
  readonly activity: Locator
  /** The microphone. Its name flips to "Arrêter la dictée" while it records. */
  readonly dictateButton: Locator
  readonly stopDictationButton: Locator
  /** « Arrêter », which sits beside « Envoyer » while Maggie answers (MAG-320, MAG-1087). */
  readonly stopButton: Locator
  /** « Envoyer », there with or without a turn running. */
  readonly sendButton: Locator
  /** « Pris en compte », under each message that joined a running turn (MAG-1087). */
  readonly joinedTags: Locator
  /** Maggie's 64px portrait, bottom right: opens the conversation and is gone while it is open. */
  readonly portrait: Locator
  /** The unread badge on the portrait (MAG-966). */
  readonly portraitBadge: Locator
  /** The photos about to leave, above the field (MAG-1104). */
  readonly draftPhotos: Locator
  /** The photos shown in the bubbles. */
  readonly photos: Locator
  /** The panel's own way out — the only one once it is a full-screen sheet. */
  readonly closeButton: Locator

  constructor(private readonly page: Page) {
    this.panel = page.getByTestId('chat-panel')
    this.portrait = page.getByTestId('maggie-portrait')
    this.portraitBadge = this.portrait.locator('.MuiBadge-badge')
    this.input = this.panel.getByPlaceholder('Demander à Maggie…')
    this.chatTab = this.panel.getByRole('tab', { name: 'Chat' })
    this.mindTab = this.panel.getByRole('tab', { name: 'Mind' })
    this.stopButton = this.panel.getByTestId('chat-stop')
    this.sendButton = this.panel.getByRole('button', { name: 'Envoyer' })
    this.joinedTags = this.panel.getByTestId('chat-joined')
    this.draftPhotos = this.panel.getByTestId('chat-draft-photos').getByRole('img')
    this.photos = this.panel.getByTestId('chat-photo')
    this.closeButton = this.panel.getByRole('button', { name: 'Fermer la conversation' })
    this.threadsButton = this.panel.getByRole('button', { name: 'Fils de discussion' })
    this.threadsDialog = page.getByRole('dialog', { name: 'Fils de discussion' })
    this.contexts = this.threadsDialog.getByTestId('mind-contexts')
    this.activity = this.panel.getByTestId('mind-activity')
    this.dictateButton = this.panel.getByRole('button', { name: 'Dicter' })
    this.stopDictationButton = this.panel.getByRole('button', { name: 'Arrêter la dictée' })
  }

  /**
   * The shell opens with Maggie folded into her floating portrait (MAG-624); a click on it
   * brings the panel in. Idempotent.
   *
   * Returns once the history is in the list (MAG-394): it replaces the messages when it
   * lands, so a message sent before that would vanish from the list, and a count of
   * bubbles read before it would miss what the thread already holds.
   */
  async open(): Promise<void> {
    if (!(await this.input.isVisible())) {
      // Right after a reload the shell is not mounted yet, so the first read says « closed »
      // whatever the state; wait for the portrait (the shell mounted), read again, and click
      // only if the chat is still closed — an open chat has no portrait.
      // Only the visible one counts: the folded panel keeps its (hidden) input in the DOM, ahead
      // of the portrait, and both can be on screen for a frame while the panel mounts.
      await expect(this.portrait.or(this.input).filter({ visible: true }).first()).toBeVisible()

      if (await this.portrait.isVisible()) {
        await this.portrait.click()
      }

      await expect(this.input).toBeVisible()
    }

    await expect(this.panel.locator('[data-history-loaded="true"]')).toBeAttached()
  }

  /**
   * Puts it away again.
   *
   * Through the panel's own button rather than the app bar's: below `md` the
   * panel is a modal sheet, so everything behind it — the app bar included —
   * is `aria-hidden` and unreachable by role, for a journey exactly as for a
   * screen reader.
   */
  async close(): Promise<void> {
    await this.closeButton.click()
    await expect(this.input).toBeHidden()
  }

  /** Closed whatever its state at the start. Idempotent. */
  async ensureClosed(): Promise<void> {
    if (await this.input.isVisible()) {
      await this.close()
    }
  }

  /** Switches to the Mind tab — the tools just run. The chat tab keeps its messages behind it. */
  async openMind(): Promise<void> {
    await this.open()
    await this.mindTab.click()
    await expect(this.activity).toBeVisible()
  }

  /**
   * Opens the threads through the icon next to the search (MAG-342).
   *
   * The list is fetched when the dialog opens, so the counts it shows are fresh: wait
   * for it rather than for the dialog alone. Close it with {@link closeThreads} before
   * talking to Maggie again — the dialog is modal and the input is behind it.
   */
  async openThreads(): Promise<void> {
    await this.open()
    await this.threadsButton.click()
    await expect(this.threadsDialog).toBeVisible()
    await expect(this.contexts).toBeVisible()
  }

  async closeThreads(): Promise<void> {
    await this.threadsDialog.getByRole('button', { name: 'Fermer' }).click()
    await expect(this.threadsDialog).toBeHidden()
  }

  /**
   * Deletes a thread from the open list, through its « Supprimer » and the confirmation,
   * and returns the `DELETE /agent/contexts/{id}` response.
   *
   * That request leaves only once the « Annuler » delay is over (~6 s), so the response
   * is what proves the deletion reached the server; the line leaving the list does not.
   */
  async deleteThread(label: string): Promise<Response> {
    await this.threadsDialog.getByRole('button', { name: `Supprimer le fil « ${label} »` }).click()

    const confirmation = this.page.getByRole('dialog', { name: `Supprimer le fil « ${label} » ?` })
    const sent = this.page.waitForResponse(
      (response) => /\/agent\/contexts\/[^/?]+$/.test(response.url()) && response.request().method() === 'DELETE',
      { timeout: 30_000 },
    )
    await confirmation.getByRole('button', { name: 'Supprimer' }).click()
    await expect(confirmation).toBeHidden()

    return sent
  }

  /** Back to the conversation. */
  /** The « Digest du matin · Ouvrir » card of a message. */
  momentCard(messageId: string): Locator {
    return this.panel.locator(`[data-testid="moment-card"][data-message-id="${messageId}"]`)
  }

  momentTitle(messageId: string): Locator {
    return this.momentCard(messageId).getByTestId('moment-card-title')
  }

  momentText(messageId: string): Locator {
    return this.momentCard(messageId).getByTestId('moment-card-moment')
  }

  async openChat(): Promise<void> {
    await this.chatTab.click()
    await expect(this.input).toBeVisible()
  }

  /**
   * Dictates a message: records for a moment, stops, and waits for the
   * transcription to answer.
   *
   * Returns what `POST /agent/transcribe` said, so a journey can assert on
   * `raw` (Whisper, which is WireMock here) and `clean` (the model's tidy-up)
   * separately. The cleaned sentence reaches the input a beat later: assert on
   * the input, it retries.
   */
  async dictate(): Promise<{ raw: string; clean: string }> {
    await this.open()

    await this.dictateButton.click()
    // Chromium's fake capture device has to produce a chunk before the
    // recorder has anything to hand over; `start(250)` flushes every 250 ms.
    await expect(this.stopDictationButton).toBeVisible()
    // eslint-disable-next-line playwright/no-wait-for-timeout
    await this.page.waitForTimeout(600)

    const transcription = this.page.waitForResponse(
      (response) =>
        response.url().includes('/agent/transcribe') && response.request().method() === 'POST',
      { timeout: 30_000 },
    )
    await this.stopDictationButton.click()

    const response = await transcription
    expect(response.status(), 'the transcription was refused').toBe(200)

    return (await response.json()) as { raw: string; clean: string }
  }

  /**
   * Sends a message and returns the AG-UI events of the whole run.
   *
   * Fails if the run never reaches `RUN_FINISHED`: a hung tool loop must read
   * as a hung tool loop, not as a missing answer.
   */
  async send(message: string): Promise<AgUiEvent[]> {
    await this.open()
    await this.input.fill(message)

    return this.submit()
  }

  /** Attaches images from disk through the « + » of the field; nothing leaves before « Envoyer ». */
  async addPhotos(paths: string[]): Promise<void> {
    await this.open()
    await this.panel.getByTestId('chat-photo-input').setInputFiles(paths)
    await expect(this.draftPhotos).toHaveCount(paths.length)
  }

  /** Sends whatever the input holds — a dictated sentence, say — and waits for the run to end. */
  async submit(): Promise<AgUiEvent[]> {
    // One run at a time across the workers: see `withChatLock`.
    return withChatLock(async () => {
      const stream = this.page.waitForResponse(
        (response) =>
          response.url().includes('/agent/chat/stream') && response.request().method() === 'POST',
        { timeout: 60_000 },
      )

      await this.input.press('Enter')

      const response = await stream
      expect(response.status(), 'the agent refused the message').toBe(200)

      // Resolves when the stream closes, which is precisely "the run is over".
      const events = parseAgUiStream(await response.text())

      expect(
        events.map((event) => event.type),
        `the run never finished — events seen: ${events.map((e) => e.type).join(', ') || '(none)'}`,
      ).toContain('RUN_FINISHED')

      return events
    })
  }

  /**
   * A bubble carrying `text`, once the run has finished.
   *
   * Scoped to the panel: Maggie answers in the same French as the page behind
   * her — "cette semaine", "déjeuner avec Alex" — and an unscoped locator
   * matches both, which is a strict-mode failure with nothing to teach.
   */
  message(text: string | RegExp): Locator {
    return this.panel.getByText(text).first()
  }

  /**
   * Every bubble whose text is exactly `text` — the locator to count.
   *
   * Counting is the point: `176c40c` fixed three independent ways the same
   * message could be shown twice (a React 18 StrictMode double-invoke of an
   * impure updater, one `TEXT_MESSAGE_START`/`END` cycle per tool round, and
   * the user's message doubled in the model's context). `message()` would be
   * green through all three.
   */
  bubbles(text: string): Locator {
    return this.panel.getByText(text, { exact: true })
  }

  /** The info line that keeps the owner's answer to one held action (MAG-336) — scoped by the action, since the thread is shared by repeats. */
  decisionLines(actionId: string): Locator {
    return this.panel.locator(`[data-testid="chat-decision"][data-action-id="${actionId}"]`)
  }

  /** Every thread in the open list — the locator to count. */
  get contextItems(): Locator {
    return this.threadsDialog.getByTestId('mind-context')
  }

  /** A thread in the open list, by its label. */
  context(label: string): Locator {
    return this.contextItems.filter({ hasText: label })
  }

  /**
   * What a summarized thread is about, under its label (MAG-11).
   *
   * Only the threads Maggie has already summarized have one, so this is also how
   * a journey tells "the summary was written" from "the panel rendered".
   */
  get contextSummaries(): Locator {
    return this.threadsDialog.getByTestId('mind-context-summary')
  }

  /** Every validation card in the thread — `data-status` carries where it stands (MAG-6). */
  get approvalCards(): Locator {
    return this.panel.getByTestId('approval-card')
  }

  /** The activity line of a work in progress whose text contains `text` (MAG-1091). */
  workLine(text: string): Locator {
    return this.panel.getByTestId('work-line').filter({ hasText: text })
  }

  /** « Arrêter » on a work's activity line. */
  get workLineStop(): Locator {
    return this.panel.getByTestId('work-line-stop')
  }

  /** The validation card whose readable summary contains `text` — in practice the title of the object it aims at. */
  approvalCard(text: string): Locator {
    return this.approvalCards.filter({ hasText: text })
  }

  /** A tool call in the Mind panel, by name. `data-status` carries its outcome. */
  toolCall(name: string): Locator {
    return this.panel.getByTestId('mind-tool-call').filter({ hasText: name })
  }
}
