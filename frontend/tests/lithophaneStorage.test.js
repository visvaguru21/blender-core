import test from 'node:test'
import assert from 'node:assert/strict'
import { saveLithophaneDraft } from '../src/lithophaneStorage.js'

function databaseWithOutcome(outcome) {
  const request = { result: 'draft-key' }
  const transaction = {
    objectStore: () => ({ put: () => request }),
  }
  const database = { transaction: () => transaction, close() {} }
  const open = {}
  globalThis.window = { indexedDB: { open: () => {
    queueMicrotask(() => {
      open.result = database
      open.onsuccess()
      queueMicrotask(() => {
        request.onsuccess?.()
        queueMicrotask(() => outcome(transaction))
      })
    })
    return open
  } } }
}

test('draft saves reject when the transaction aborts after the put succeeds', async () => {
  databaseWithOutcome(transaction => {
    transaction.error = new Error('Storage quota exceeded')
    transaction.onabort?.()
  })
  try {
    await assert.rejects(saveLithophaneDraft({ image: 'test' }), /Storage quota exceeded/)
  } finally {
    delete globalThis.window
  }
})

test('draft saves resolve after the transaction commits', async () => {
  databaseWithOutcome(transaction => transaction.oncomplete?.())
  try {
    assert.equal(await saveLithophaneDraft({ image: 'test' }), 'draft-key')
  } finally {
    delete globalThis.window
  }
})
