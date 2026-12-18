# Scenario fixtures for the fake LLM

What Maggie answers when `LLM_PROVIDER=fake` — the mode the e2e stack runs in,
so a journey can talk to her without calling Claude (MAG-95). One file per
scenario. The code that reads them is `agent/app/providers/fake_llm.py`.

Only the model is replaced: the tool loop, the AG-UI streaming gateway, the MCP
client and the metrics are the production ones. A scenario therefore scripts
*the model's side of the conversation* — the text, and the tools it asks for.
The tools themselves really run, against the real MCP server and the seeded
database.

## Format

```yaml
name: upcoming-events        # for the logs; defaults to the file name
description: …               # for humans

match:                       # every condition declared has to hold
  user_contains: "prévu"     # a string, or a list of strings — case-insensitive
  user_matches: 'demain|ce soir'   # a regex on the last user message
  system_contains: "routeur de contexte"   # matched on the system prompt
  history_contains: "mon budget"   # matched on the conversation sent, minus the last message
  history_matches: 'id\W+(\w{26})'   # a regex on the same; its groups feed `\1` instead of user_matches
  user_has_image: true       # the last user message came with a picture (MAG-214)
  history_has_image: true    # a user turn before it carries one: an earlier photo shown again (MAG-1102)

turns:                       # one entry per model turn, in order
  - text: "Je regarde."      # optional: what she says this turn
    tools:                   # optional: the tools she asks for this turn
      - name: get_events
        input: {from: "2026-11-20"}
  - text: "Tu as un déjeuner avec Alex à midi."
```

A turn with `tools` answers `stop_reason: tool_use`, so the loop runs them and
comes back for the next turn. A turn without ends the exchange. A turn needs at
least one of the two.

Only the **last** turn's text is the answer: the gateway stores, shows and reads
aloud what the model said after its last tool call, and the text of the turns
before is a passing state at most (MAG-229). Script an intermediate `text` to
prove that — `36-create-event-retry.yaml` — not to say something the journey
expects to find.

**Which scenario wins.** The first one that matches, in file name order — so a
numeric prefix is how you express precedence. A scenario declaring no condition
at all matches nothing; the catch-all is `default: true`, and it is always tried
last whatever its file is called.

**No catch-all ships here, on purpose.** When nothing matches, Maggie answers
`[fake-llm] aucun scénario ne correspond à : '…'`. A journey's assertion then
fails on a sentence that names its own cause, instead of on a plausible answer
that happens to be wrong — the same reason `task e2e:smoke` fails on a WireMock
request without a stub.

**Ids.** A scripted answer cannot hardcode one: they differ between runs. When
a scenario declares `user_matches`, its text **and every string in its tools'
`input`** go through Python's `Match.expand`, so `\1` inserts the first capture
group. That is how `10-context-router-existing.yaml` answers with the id of a
context the stack created seconds earlier, and how `43-grocery-fallback.yaml`
calls `move_to_fallback` on a shop the seed invented — the journey says the id,
the scenario carries it into the real MCP call. Lists and nested mappings are
walked; numbers and booleans are left alone, so a `quantity: 4` stays a number.
Check which kind of id you are matching — API entities carry ULIDs, the agent's
own rows carry `uuid4().hex`.

**Ids from the tools of this run.** `history_matches` reads the *history*, which stops short of
the batch that answers the message being handled. When the id she needs is in a tool she called
a moment ago in the same run — `list_routines`, then `check_routine` on the one the user
named — declare `results_matches` at the top level (not under `match`: it is no condition, the
first turn has no result yet). It is a regex on the tool results since the last user message; its
groups feed `\1` ahead of the other two, and a result without it falls back to them. Results are
Python reprs of the API's JSON, so separate the keys with `\W+`, and end the pattern on the
next key so that « Grand verre d'eau (essai 1) » is not taken for « Grand verre d'eau ».
`55-routine-check.yaml` does it; a typo'd pattern is refused at load like the others. A message the owner sends
while the turn runs (MAG-1085) joins the round as a text block after the tool results, so `results_matches` reads it
too: `07s-steer-sport-evening.yaml` takes the day from it.

A scenario needing an id it can capture from neither has no way to get one: write the id
into what the journey *says*. The sentence then reads oddly for a human, which
is the honest trade — judging whether Maggie could have worked out which shop
"le primeur" is belongs to `task e2e:eval` on the real model, not here.

**Editing.** The files are re-read whenever one of them changes on disk, so a
fixture fixed mid-session takes effect on the next message — no agent restart.

**Slow answers.** `stream_delay_ms: 600` at the top level of a scenario makes the
stream wait that long between two text deltas, so a journey can act on an answer
that is still being written (MAG-223: cutting Maggie off). Default `0`; a negative
or non-integer value is refused at load. `41-dictated-long-story.yaml` uses it, and
`41-dictated-interrupted-known.yaml` — `history_contains: coupé la parole` — proves
the turn after an interruption was told about it.

A turn may carry its own `stream_delay_ms`, which replaces the scenario's for that turn only (`07s-steer-sport-evening.yaml`: slow first step, prompt answer).

**Answers that wait.** `stall_after_deltas: 4` makes the stream pause for 90 seconds
after its fourth delta, so the answer cannot finish before a journey acts on it, however
slow the emulator: a pace alone is a race. Default `0` (never); a negative or non-integer
value is refused at load. `97-stop-slow-answer.yaml` uses it (MAG-320: stop Maggie, correct the
message); `97-corrected-action-done.yaml` matches the note the agent appends to a corrected message
whose replaced turn had already acted — on `user_matches`, since `history_contains` leaves the message
being answered out.

**Overloaded answers.** `overloaded_times: 1` and `overloaded_retry_after_s: 2` at the top level make
the first call for a question answer a 529 `overloaded_error` with `retry-after: 2`, then answer the
scenario's text (MAG-971): the loop retries by itself and the chat says « Maggie réessaie... ». Counted
per question (scenario, message and history), so a second question starts over. Default `0` (never);
a negative or non-integer value is refused at load. In a stream the error comes when the `async with`
is entered, as with the real SDK.

## Beyond chat

Six calls in the agent are not a conversation, and each has its scenario here
because otherwise they would fall through to "no scenario":

| Call | Matched on |
|---|---|
| Context routing, before every streamed message and after every proaction | `system_contains: routeur de contexte` |
| Recall plan, before every written chat message (not spoken, MAG-973) | `system_contains: tu prépares le rappel de la mémoire` |
| Thread summary, once a thread has grown by `CONTEXT_SUMMARY_EVERY_MESSAGES` | `system_contains: tu résumes un fil de conversation` |
| Encoding of a thread gone quiet (MAG-15), `MEMORY_ENCODE_AFTER_SECONDS` after its last message | `system_contains: tu écris la mémoire de maggie` |
| Transcript cleanup, after Whisper | `user_contains: assistant de transcription` |
| A proaction (`POST /agent/proaction`) | the prompt it was scheduled with |
| The run of a work in progress (MAG-1081) | `system_contains: Tu travailles en tâche de fond` and its title |

A work is opened in a chat turn by `start_work` and kept up to date by its run with `update_work`: a pair of
scenarios plays one — `07x` opens it, `07w` runs it to its report; `07z` opens one that `07y` leaves waiting.

The recall plan (MAG-973): `00-recall-plan-aggregate-pizzas.yaml` plans the count of pizzas over the month,
`00-recall-plan-none.yaml` answers `{"plan": "aucun"}` to every other written message, so no chat scenario is
ever handed to the plan.

The summary is the one whose absence does not show up where it happened: it is
*stored*, then injected into every later system prompt, so a missing scenario
turns into a journey failing several steps further on. `12-context-summary.yaml`
covers the call and `71-context-summary-recall.yaml` proves the injection, by
matching on the summary's own text in the system prompt.

**What the history held** is proved the same way, with `history_contains` instead
(MAG-13). The messages array is no more observable from a browser than the system
prompt, and since MAG-13 it is built around the thread the message was routed into
rather than from the last fifty messages of everything. The e2e stack runs with
`RECENT_HISTORY_MESSAGES=2`, so a sentence from an older thread can only be there
because that thread's own messages were loaded —
`72-thread-history-recall.yaml` declares one and is unreachable otherwise. The
condition deliberately ignores the message being answered: `user_contains` already
covers that one, and counting it would let a scenario "prove" the history carried a
sentence the user had just typed.

**One discussion, one thread** (MAG-341). Within 15 minutes of the previous message the
router is asked with another system prompt — it still contains « routeur de contexte », and
« Une discussion est en cours » on top — and its message quotes the last exchanges, with the
thread in progress marked `← fil en cours`. `02-context-router-birthday-follow-up.yaml`
matches only on that, `03-context-router-birthday-lost.yaml` answers otherwise with a new
thread per message, as the model did on 7 Oct., and `92-birthday-recall.yaml` can only answer
the third message of the discussion if the first is in its history. A router scenario matched
with `user_contains` now also sees the quoted exchanges: anchor it on `Message : …` with
`user_matches` when only the message itself must count, as `05` and `01` do.

**What a tool call said** is in the history too, since MAG-211: the `tool_use` and
`tool_result` blocks of the thread's last turns are replayed there, stringified like
any other content, so `history_contains` matches them.
`73-tool-result-replay.yaml` is the proof — it declares `Pile LR03`, a seeded
grocery label the suite never types, and `includeDeferred`, the argument the call
that fetched it was made with. One needle per half of the round: a result without
its call in front of it is a conversation the API rejects.

`history_matches` goes one step further: its capture groups are expanded into the
scenario's text and tool arguments, in place of `user_matches`'. « Finalement,
supprime-la » names nothing — `76-delete-event-just-created.yaml` captures the id the
replayed `create_event` result of `75` gave, and calls `delete_event` with it.

Two consequences when writing a scenario with tools. A round is counted as one of
*this* run's turns only while it is the current run's — a replayed one is not, so a
scenario's turns still line up on the first call. And a needle meant to prove a
replay must be something no message ever said: Maggie's own answer is in the history
as plain text, so matching on her wording proves nothing about the blocks.

A behaviour preference (`add_instruction` with `kind: behavior`, MAG-22) is
stored and injected the same way, and is proved the same way:
`60-behavior-preference.yaml` stores « Tutoie-moi et évite les emojis » and
`61-behavior-applied.yaml` declares that sentence as its `system_contains`, so
it can only answer once the preference really is in front of the model.

A proaction has no conversation history of its own — the prompt is the whole
request — but it does read the open threads' summaries, and the message it
produces is routed into a thread like any other (MAG-14). So it costs two calls:
the proaction itself, then the router on what it wrote.
`80-proaction-bin-night.yaml` is the one the chat journey triggers for delivery;
`81-proaction-thread-recall.yaml` declares the thread summary's own text as its
`system_contains`, and is therefore the proof that the summaries reach a
proaction at all.
`98-proaction-check-envelope-due.yaml` (MAG-886) is a `check` come due: `proaction_verdict` (low, solid,
topic `enveloppe-loisirs`) then one sentence — the triage journey's message left in the thread, then not told again.

`98-bilan-soir-prepare.yaml` (MAG-958) is the proaction's preparation of the evening review: it reads tomorrow and the
stock, then writes `save_bilan_step` with `tomorrowTasks` and no `step`, the task id coming from its own `get_tasks`.
`98-bilan-soir-demain.yaml` reads the bilan back at the Demain step and proposes those tasks without writing;
`98-bilan-soir-demain-garde.yaml` (« oui, je garde ») schedules the kept one for tomorrow, by the `taskId` of the bilan in the history.

`92-day-context-line.yaml` (MAG-811) declares the `Contexte du jour :` line and the seeded « Garde » as its
`system_contains`, and answers « Contexte lu. » only when the day context really reaches the prompt.

`82-greeting.yaml` answers « Bonjour Maggie » and nothing else: the two-window chat
journey sends it from one window to see the exchange reach the other (MAG-109).
`82-greeting-reference.yaml` answers « Bonjour Maggie (réf abc123) » and repeats the
reference, for the journeys whose account every repeat shares: the exchange is theirs
alone (MAG-394).

`83-reminder-forgotten-once.yaml` and `84-reminder-forgotten-twice.yaml` script a
model announcing « je vous rappellerai » without calling `schedule_proaction`
(MAG-339). The reminder guard sends it back once with a message of its own — a list
of blocks, so it counts as a round and the next turn is read — and replaces a second
announcement with the sentence that nothing was scheduled.
`85-reminder-notification-forgotten.yaml` is the same failure worded « je t'enverrai une
notification à … » — the phrasing the recette agent saw in production.

`87-learning-forgotten-once.yaml` and `88-learning-forgotten-twice.yaml` do the same
for « c'est noté » with nothing stored (MAG-340): the claim guard sends it back once, the
model then calls `create_skill`, and a second unbacked « je retiens » goes out as the model
wrote it, signalled to GlitchTip (`claim_unbacked`).

`96-agenda-limit-directive.yaml` and `96-agenda-limit-applied.yaml` are the pair for « ne me parle que de Défaut
et Garde Tom » (MAG-325): the rule is stored as a `behavior` directive, and the second can only answer, with
`get_events` called with `agendas`, once that directive is in the system prompt.
`97-delete-event-by-name.yaml` replays the 7 Oct. conversation: an event the owner names is looked up with `query`
and no `to`, whatever its date.
`97-move-meal-by-name.yaml` (MAG-639) is its twin for a planned meal, which the event tools leave out: `manage_meals list` with
`query` and no dates, then `update` on the id found, to tomorrow's `lunch`.
`07h-proaction-reminder-notifies-due.yaml` (MAG-988) sits next to `07e`: a due « Rappel à délivrer : fermer les volets (rappel e2e) » — `manage_notifications` create (`type: reminder`), then « C'est l'heure de fermer les volets, monsieur. »; the owner is never asked to authorise it.
`97-health-step-goal.yaml` (MAG-707): « Mon objectif de pas, c'est 10 000 » — `update_health_profile` with `stepGoal: 10000` alone.
`97-health-food-intake.yaml` (MAG-748): « J'ai mangé une salade César à midi » — `manage_food_intakes` create, today at 12:00, 450 kcal and her macros, estimated.
`97-health-fasting-protocol.yaml` (MAG-770): « Je passe au 18:6 à partir de 13 h » — `update_health_profile` with `fastingProtocol: 18:6` and `fastingWindowStart: 13:00`.
`97-health-fasting-stop.yaml` (MAG-770): « Arrête le jeûne » — `update_health_profile` with `fastingProtocol: none`.
`97-model-overloaded-once.yaml` (MAG-971): « Test de surcharge du modèle (réf X) » — a 529 with `retry-after: 2`, then « C'est reparti, monsieur. Je vous écoute. (réf X) ».

The transcript cleanup pairs with the WireMock Whisper stub: that stub returns
one fixed sentence, and `20-transcription-cleanup.yaml` returns it cleaned. Change
one and change the other.

**The web** (MAG-384). A turn may carry `web_search`, the search the model runs on Anthropic's
side before answering: `query`, the `results` found (`title`, `url`) and the pages `cited` (they
default to all the results; none cited means no sources line). The fake emits what the API does — a
`server_tool_use`, a `web_search_tool_result`, then the text with its `citations` — and the agent
turns the citations into the last line of the answer, `Source : domaine — lien`.
`96-web-search-holidays.yaml` is the journey's scenario, `96-web-search-nothing.yaml` the search that
finds nothing. The fake logs an error when a scenario searches while `web_search` was not offered.

**Tasks** (MAG-409). `74-tasks-today.yaml` answers « Qu'est-ce que j'ai aujourd'hui ? » with `get_tasks`
(`day: ${today}`, then `dated: false`) and `74-tasks-schedule-someday.yaml` answers « Oui, demain » with
`update_task`, only when the replayed `get_tasks` result is in the history (`history_matches` captures the
task id). The fake cannot compute a date, so any text or argument of a scenario may carry `${today}` and
`${tomorrow}`: both are expanded to the Paris calendar day of the stack's clock.
`74-task-timed-meditate.yaml` answers « Médite 20 minutes ce soir » with one `create_task` (MAG-766): `timed` true,
`estimatedMinutes` 20 (the timer's length), planned today in the evening.
`74-task-recurring.yaml` answers « Rappelle-moi un mardi sur deux de sortir la poubelle jaune » with one
`create_task` (MAG-870): `rrule` `FREQ=WEEKLY;INTERVAL=2;BYDAY=TU`, `scheduledDate` `${next_tuesday}` (the Tuesday
of next week).

**Projects** (MAG-519). `91-projects-create.yaml` creates « Voyage au Japon » with a deadline through
`manage_projects`. Reordering takes every project id, which a run cannot capture from its own results: « Mets
le canapé en premier » reads the list (`91-projects-reorder-read.yaml`), and « Oui, le canapé d'abord »
reorders with the ids the replayed list gave (`91-projects-reorder.yaml`).

**Accounts** (MAG-819). `91-accounts-link-preview.yaml` answers « Le compte N26 que la banque a créé, c'est mon compte joint » by listing the accounts then calling `manage_accounts` link without `confirm` (the preview); `91-accounts-link-confirm.yaml` answers « Oui » by calling it again with `confirm: true`.

**Placements** (MAG-555). `91-placements-create.yaml` creates « Livret », 100 € a month at 5 % over 10 years,
through `manage_placements`; `91-placements-simulate.yaml` answers the same what-if without saving it. The
figures said are PlacementSimulator's: the fake does not read the tool's result.
`91-projects-funding.yaml` funds the « Voiture » with 1 000 € of the Livret jeune and a 6 000 € loan through
`manage_project_funding` set (MAG-524): one round lists the projects and the accounts, `results_matches` captures
both ids from it.
`91-projects-planning.yaml` answers « Quand pourrai-je acheter le canapé ? » with `manage_projects` `list` (MAG-526), a
pure read whose projects carry their purchase month.

**Advisor** (MAG-559). `91-advisor-delegate.yaml` answers « Et si je remboursais le prêt auto plus tôt ? » by handing the
question to the `advisor` sub-agent through `delegate`; `90-advisor-loan-early.yaml` is the advisor's own run
(`system_contains: conseiller financier et comptable`): it lists the projects and the loans, simulates the early repayment
of the Crédit voiture and proposes one draft in `report_to_maggie` (`${month}` is the current month), with the figures as a
field of the possible; `results_matches` captures the three project ids and the loan's. Maggie then files that draft with
`manage_scenarios` suggest (`91-advisor-delegate.yaml`, whose `results_matches` reads the ids in the delegation's return).

**Coach** (MAG-778). `89-coach-week-chat.yaml` answers « Prépare ma semaine de sport » by handing the week to the `coach`
sub-agent through `delegate`, then writes three planned strength sessions with `manage_workouts` create (next Monday,
Wednesday and Friday at 18:30, `${next_monday}`…`${next_sunday}` being the week after the current one); the first is the
`calibration` session. `89-coach-week-sunday.yaml` is the same chain at the evening review of the last day of the week
(« Bilan du soir, étape demain : on est dimanche »). `89-coach-run-calibration.yaml` is the coach's own run
(`system_contains: coach sportif de Maggie`): status, week agenda, the method's calibration section, one prescription per exercise.

**Investments** (MAG-557). `91-investments-set.yaml` makes the « Box » an investment (5 000 € down payment, a 20-year loan
at 3,9 %, 160 € rent, resale in 2036-06) through `manage_investments` set: one round lists the projects,
`results_matches` captures the Box's id from it. The figures said are the scenario's own: the fake does not read the result.

**Bank statement** (MAG-802). `89-bank-statement-read.yaml` answers « Montre-moi les virements de N26 en septembre, compte <id> » with
`read_bank_statement` (September, `search: N26`: nothing is imported); `89-bank-statement-import.yaml` answers « Importe-les : … compte <id> »
with `import_bank_transactions` on the two refs the WireMock statement gives the N26 transfers. The account id is said by the journey.

**Trips** (MAG-657). `06-planning-trips.yaml` is the morning card on a day with a « Dentiste »: like the custody day it
only matches once the agenda is in the history, and takes the event's id from this run's own `get_events`
(`results_matches`); it estimates, keeps the trip by car (the checks before departure are the API's cron, MAG-730).
`06-replan-trips.yaml` answers the « Replanifier les trajets du … » proaction: estimate again from the position, `set_trip`.
A proaction run has 20 rounds (`PROACTION_MAX_ITERATIONS`), not the chat's 5.

**Digest du matin** (MAG-709). `06-planning-digest.yaml` is the planning of a user whose instruction names « digest
MAG-709 »: it schedules « Digest du matin » two minutes from now (`${in_2_minutes}`), for the executor to claim. `98-proaction-digest-due.yaml` runs it: `get_skill`
digest, the day's reads (`get_weather`, `get_events`, `list_trips`, `get_tasks`, `manage_meals`), the vocal with
`screen: "digest"`, then the written digest — stored on the digest screen, its notification links `/digest?message=`.
`98-proaction-digest-sport.yaml` (MAG-777) is the digest of a day with a planned session, tagged « digest MAG-777 »: it
reads the agenda and cites « Séance A à 18 h 30, 30 min » among the appointments.

**Periods** (MAG-812). `78-period-custody-create.yaml` answers « J'ai mon fils du 20 au 27 » with one `manage_periods` `create` (« Garde », whole days of this month, end the 28th, excluded) and one sentence; `78-period-doubt-ask.yaml` answers « Mets mes semaines de garde » with an `ask_owner` card of two options.

**Photos dans le chat** (MAG-1102). `02-photo-receipt.yaml` answers « combien … ce ticket » sent with a photo
(`user_has_image`): « Ce ticket fait 14,50 €. ». `02-photo-receipt-followup.yaml` answers « le café était à combien »
sent without one, once the history shows that photo again (`history_has_image`): « Le café était à 6,90 €. ».


## Adding a scenario

1. Pick a file name whose prefix puts it where you want in the matching order.
2. Make `match` narrow enough that another journey's message cannot hit it.
3. Script only tools the MCP server really exposes — the fake logs an error when
   a scenario calls a tool the agent was not offered, which is how a module
   dropping out of `discovery.scan_dirs` shows up here.
4. Data the tools need goes in `api/fixtures/e2e/`, like any other e2e data.

`tool_choice={"type": "none"}` is respected (MAG-872): the scripted turn then gives its text and none of its tools, which is how the loop's stop after three failures of one tool is played (`97-tool-fails-three-times.yaml`).
