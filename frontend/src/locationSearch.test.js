import assert from 'node:assert/strict'
import test from 'node:test'

import { buildLocationSearchQuery } from './locationSearch.js'

const satna = {
  admin1: 'Madhya Pradesh',
  admin2: 'Satna',
  country: 'India',
  country_code: 'IN',
}

test('bare place names are scoped to the selected district and state', () => {
  assert.deepEqual(buildLocationSearchQuery('Dhawari', satna), {
    query: 'Dhawari, Satna, Madhya Pradesh',
    usesSelectedArea: true,
    scopeLabel: 'Satna, Madhya Pradesh',
  })
})

test('an India-only suffix still receives the selected area context', () => {
  assert.deepEqual(buildLocationSearchQuery('Dhawari, India', satna), {
    query: 'Dhawari, Satna, Madhya Pradesh',
    usesSelectedArea: true,
    scopeLabel: 'Satna, Madhya Pradesh',
  })
})

test('explicit district or state context is preserved instead of replaced', () => {
  const query = 'Dhawari, Chhatarpur, Madhya Pradesh'
  assert.deepEqual(buildLocationSearchQuery(query, satna), {
    query,
    usesSelectedArea: false,
    scopeLabel: '',
  })
})

test('search remains India-wide when the selected location has no area metadata', () => {
  assert.deepEqual(buildLocationSearchQuery('Dhawari', {}), {
    query: 'Dhawari',
    usesSelectedArea: false,
    scopeLabel: '',
  })
})
