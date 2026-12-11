const COUNTRY_SUFFIXES = new Set(['in', 'india'])

export function buildLocationSearchQuery(query, location) {
  const normalizedQuery = String(query ?? '').trim()
  const parts = normalizedQuery.split(',').map((part) => part.trim()).filter(Boolean)
  const hasExplicitArea = parts
    .slice(1)
    .some((part) => !COUNTRY_SUFFIXES.has(part.toLowerCase()))

  if (!normalizedQuery || hasExplicitArea) {
    return {
      query: normalizedQuery,
      usesSelectedArea: false,
      scopeLabel: '',
    }
  }

  const areaParts = [location?.admin2, location?.admin1]
    .filter((part) => typeof part === 'string' && part.trim())
    .map((part) => part.trim())
    .filter((part, index, values) => (
      values.findIndex((value) => value.toLowerCase() === part.toLowerCase()) === index
    ))

  if (!areaParts.length) {
    return {
      query: normalizedQuery,
      usesSelectedArea: false,
      scopeLabel: '',
    }
  }

  const placeName = parts[0]

  return {
    query: [placeName, ...areaParts].join(', '),
    usesSelectedArea: true,
    scopeLabel: areaParts.join(', '),
  }
}
