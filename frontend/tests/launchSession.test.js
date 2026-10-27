import test from 'node:test'
import assert from 'node:assert/strict'
import { consumeLaunchToken } from '../src/launchSession.js'

test('launch key replaces stale storage and is removed from the visible URL', () => {
  const data = new Map([['blender_core_token', 'old']])
  const storage = { getItem: key => data.get(key), setItem: (key, value) => data.set(key, value) }
  const replaced = []
  const history = { replaceState: (...args) => replaced.push(args[2]) }
  assert.equal(consumeLaunchToken({ hash: '#access_token=new&view=home', pathname: '/', search: '?x=1' }, history, storage), 'new')
  assert.deepEqual(replaced, ['/?x=1#view=home'])
  assert.equal(data.get('blender_core_token'), 'new')
})

test('ordinary visits preserve the saved key and URL', () => {
  const history = { replaceState: () => assert.fail('should not rewrite') }
  assert.equal(consumeLaunchToken({ hash: '#home' }, history, { getItem: () => 'saved' }), 'saved')
})
