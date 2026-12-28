# The screen never waits for the server

The rules are in `principles.md`, section "Saves and speed". This page holds the one test they share, and the code to
read before you write a line of saves. Each repo keeps its own code: the three server repos run on three stacks, and
what goes back on a refusal is each screen's own.

## Read first

- React: banchi `app/src/writeLine.ts`. It sends the saves of a screen one at a time, in press order, and drops a save
  that has not gone out. A screen that uses it can still wait: a flag such as `busy` that refuses the next press brings the wait back.
- Swift: degen `PhoneStore.storedWrites`. It keeps the saves on the phone, so they survive a closed app and no network.

## The test, web

Hold each save, then press as a person does. Give the test four names for the screen: `act` and `undo` press, `result` is what
the act shows, and `save` is text that only that act's save holds. `route.fallback()` hands an answered save to the
repo's own stub. Let a POST that only reads through at once, and leave out a label whose own name is "Saved".

```ts
import { expect, test, type Page } from '@playwright/test'

type Refusal = { status: number; json: unknown }

/** Holds each save that the page sends. `sent` lists them in order. `answer()` lets the oldest one through, and
 *  `answer(refusal)` refuses it. */
async function holdSaves(page: Page) {
  const sent: string[] = []
  const held: ((refusal?: Refusal) => void)[] = []
  await page.route('**', async (route) => {
    const save = route.request()
    if (['GET', 'HEAD', 'OPTIONS'].includes(save.method())) return route.fallback()
    sent.push(`${save.method()} ${new URL(save.url()).pathname} ${save.postData() ?? ''}`)
    const refusal = await new Promise<Refusal | undefined>((done) => held.push(done))
    return refusal ? route.fulfill(refusal) : route.fallback()
  })
  const answer = async (refusal?: Refusal) => {
    await expect.poll(() => held.length, 'a save is out').toBeGreaterThan(0)
    held.shift()?.(refusal)
  }
  /** Lets each save that the page has started reach `sent`: a later request goes through the same handler. */
  const settle = () => page.evaluate(() => fetch('/?settle').then(() => null, () => null))
  return { sent, answer, settle }
}

test('the next act does not wait for a save, and nothing says saved', async ({ page }) => {
  await holdSaves(page)
  await act(page, 1)
  await expect(result(page, 1)).toBeVisible()
  await act(page, 2)
  await expect(result(page, 2)).toBeVisible()
  await expect(page.getByText(/\b(saved|sent|deleted)\b/i)).toHaveCount(0)
})

test('a refused save comes back with its reason, and the next save goes on', async ({ page }) => {
  const saves = await holdSaves(page)
  await act(page, 1)
  await act(page, 2)
  await saves.answer({ status: 409, json: { error: { code: 'gone', message: 'This one was removed.' } } })
  await expect(page.getByText('This one was removed.')).toBeVisible()
  await expect(result(page, 1)).toBeHidden()
  await saves.answer()
  await expect(result(page, 2)).toBeVisible()
  expect(saves.sent, 'one save for each act').toHaveLength(2)
  expect(saves.sent[0], 'the first press goes first').toContain(save(1))
  expect(saves.sent[1]).toContain(save(2))
})

test('undo works while the save is out, and the two saves go in order', async ({ page }) => {
  const saves = await holdSaves(page)
  await act(page, 1)
  await expect.poll(() => saves.sent.length, 'the save is out').toBe(1)
  await undo(page, 1)
  await expect(result(page, 1)).toBeHidden()
  await saves.settle()
  expect(saves.sent, 'the undo waits for the save before it').toHaveLength(1)
  await saves.answer()
  await saves.answer()
  expect(saves.sent, 'the save, then the save that takes it back').toHaveLength(2)
})
```

An undo that drops a save not yet sent leaves nothing for the server: then expect the list without that save. On a phone,
hold the answer in the test's own `URLProtocol` stub and make the same three checks.

## The two budgets

- Trips of a route: run it on N rows and on 2N rows, and count the database calls. Fail when the count grows. Examples:
  q_max `harness/query-budget.mjs`, banchi `harness/tests/t7/read_budget.py`.
- Requests of a screen: open it, list its requests, and fail when one address shows twice. Example: the
  `BUDGET-<screen>` checks of q_max `harness/browser/verify.test.mjs`. banchi `app/tests/request-budget.spec.ts` holds less:
  it caps the reads that are out at once, and lets a repeat pass once the first read is answered.
