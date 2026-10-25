const DATABASE = 'blender-core-lithophane'
const STORE = 'drafts'

function openDatabase() {
  return new Promise((resolve, reject) => {
    if (!('indexedDB' in window)) return reject(new Error('Local draft storage is unavailable in this browser'))
    const request = window.indexedDB.open(DATABASE, 1)
    request.onupgradeneeded = () => {
      if (!request.result.objectStoreNames.contains(STORE)) request.result.createObjectStore(STORE)
    }
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

async function transact(mode, operation) {
  const database = await openDatabase()
  try {
    return await new Promise((resolve, reject) => {
      const transaction = database.transaction(STORE, mode)
      const request = operation(transaction.objectStore(STORE))
      transaction.oncomplete = () => resolve(request.result)
      transaction.onabort = () => reject(transaction.error || new Error('Local draft transaction was aborted'))
      request.onerror = () => reject(request.error)
      transaction.onerror = () => reject(transaction.error)
    })
  } finally {
    database.close()
  }
}

export const saveLithophaneDraft = draft => transact('readwrite', store => store.put(draft, 'latest'))
export const loadLithophaneDraft = () => transact('readonly', store => store.get('latest'))
export const clearLithophaneDraft = () => transact('readwrite', store => store.delete('latest'))
