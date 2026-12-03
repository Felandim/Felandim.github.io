# brasileirao-live (Cloudflare Worker)

Proxy/cache for API-Football live scores. Deployed to:
https://brasileirao-live.landimdb.workers.dev/

Secret (never commit): `API_FOOTBALL_KEY`
Set via Cloudflare dashboard or:
`wrangler secret put API_FOOTBALL_KEY`

League id: 71 (Brazil Serie A). Cache ~180s.
