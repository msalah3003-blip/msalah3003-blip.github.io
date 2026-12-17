# ONE WORLD marketplace backend

Snapshot of the worker that runs `one-world.m-salah3003.workers.dev`, pulled out of the
Cloudflare account on **2026-12-16** because the source existed only on Cloudflare.

- Script name: `one-world`
- Account: `M.salah3003@gmail.com's Account` (`946d55ea3a94dc25b0a56326679e850b`)
- Deployed version: **108** (`bbaff2e0-7fc0-46d0-b43d-bb9e434bad7b`), uploaded 2026-12-13T11:33:39Z by `m.salah3003@gmail.com`
- `worker.js` is the deployed bundle exactly as Cloudflare served it (esbuild output, 308 KB). It is **not** the original source tree: it has been bundled and the original file layout and comments are gone.

## What is here

| File | What it is |
| --- | --- |
| `worker.js` | The deployed worker bundle, verbatim |
| `schema.sql` | The D1 schema, dumped from `sqlite_master` (24 statements: tables and indexes) |
| `wrangler.toml` | Reconstructed config: name, D1 binding, secret names |

## Bindings (from the deployed settings)

| Binding | Type | Value |
| --- | --- | --- |
| `DB` | D1 | database `oneworld`, id `b3130166-d35e-48e3-8814-28e127021368` |
| `ASSETS` | assets | static pages (upload directory not recorded in the artifact) |
| `APP_SECRET` | secret | signs sessions and per-vendor postback keys; value not readable, must be re-set |
| `OWNER_SETUP_TOKEN` | secret | first-run token for `/admin` setup; value not readable, must be re-set |

## How to pull it again

```
TOKEN=<cloudflare api token with Workers Scripts:Read and D1:Read>
A=946d55ea3a94dc25b0a56326679e850b
# bundle (multipart form-data, part name worker.js)
curl -H "Authorization: Bearer $TOKEN" \
  "https://api.cloudflare.com/client/v4/accounts/$A/workers/scripts/one-world/content/v2" -o ow.multipart
# settings and bindings
curl -H "Authorization: Bearer $TOKEN" \
  "https://api.cloudflare.com/client/v4/accounts/$A/workers/scripts/one-world/settings"
# versions
curl -H "Authorization: Bearer $TOKEN" \
  "https://api.cloudflare.com/client/v4/accounts/$A/workers/scripts/one-world/versions?per_page=1"
# D1 schema
curl -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -X POST \
  "https://api.cloudflare.com/client/v4/accounts/$A/d1/database/b3130166-d35e-48e3-8814-28e127021368/query" \
  --data '{"sql":"SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL"}'
```

## The commission ledger

Sales are recorded on the `clicks` table, one row per click, with the conversion written onto the same row:

`converted`, `order_ref`, `order_amount`, `order_currency`, `commission`, `commission_currency`, `converted_at`

The postback endpoint is `GET|POST /postback/{vendor_id}?key=<vendor api key>&cid=<ow_cid>&amount=<order value>&ref=<order id>`
(and `commission`/`currency` for the house vendor). It calls `recordConversion`, which is idempotent on `ref`:
replaying the same `ref` returns `already: true` and does not add a second commission.
The last gateway signal is also written to `settings` as `ipn_last` (plus `ipn_count_*` counters).

## Read surface

`/api/stats.json` returns the numbers as JSON: `vendors`, `orders`, `confirmed_sales`,
`commission_rows`, `commission_due`, `clicks`, `clicks_bot`, and `marketplace.active_external_stores`.
The vendor dashboard (`/vendor`) and the admin pages read the same tables, so a vendor and the owner
cannot see different numbers.

`vendors` counts every row including the house store (`v_ds24`, «عالم واحد», commission 0%).
Report external vendors from `marketplace.active_external_stores`, not from `vendors`.

## Routes in the bundle

`/` `/admin` `/admin/login` `/admin/logout` `/admin/messages` `/admin/review` `/admin/setup` `/admin/vendors`
`/api/products.json` `/api/stats.json` `/assistant` `/contact` `/health` `/help` `/how` `/market` `/privacy`
`/products` `/pv` `/robots.txt` `/search` `/sitemap.xml` `/static/app.css` `/static/icon.svg` `/terms`
`/vendor` `/vendor-terms` `/vendor/commission-accept` `/vendor/conversions` `/vendor/login` `/vendor/logout`
`/vendor/products` `/vendor/products/new` `/vendor/reviews` `/vendor/signup` `/vendors`
plus prefixes `/go/` `/postback/` `/c/` `/review/`

## Known defects

Open items found while checking the live system. Each one is a defect in the product,
not a question for the owner.

1. **The postback key is not visible in the admin panel.** A vendor's `key` (the value the
   postback URL expects) is generated and stored, but `/admin/vendors` shows no way to read it
   back for a vendor. It must be readable from the panel before the first external vendor
   signs up, otherwise a vendor cannot be told how to report a sale. Not urgent while
   `active_external_stores` is 0.

## Fixed

- **House vendor email was a placeholder.** Row `v_ds24` carried `affiliate@digistore24.invalid`,
  a domain that cannot receive mail, so nothing sent to the house store could arrive. Replaced
  on 2026-12-17 with a real monitored address. No vendor-facing address is published yet.
