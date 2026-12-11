# products.json - schema `empire.products/1`

The product research and production feed. Read by the app and by the production line.

Published at: `empire-app/data/products.json`
Full URL: https://msalah3003-blip.github.io/empire-app/data/products.json

## Rules the reader applies

1. A number without a readable source is `null`, and the reason is in the product's `gaps`. The screen shows «غير متاح» plus the reason; it never fills the gap itself.
2. `source_kind` says how a number was read: `page_read` (the page itself was fetched and read) or `search_excerpt` (the price came from a search-result excerpt; the page still needs reading before any order).
3. Nothing in this file approves anything. Every production item carries `needs_user_approval: true`; money, supplier contact and manufacturing bookings happen only after Mohamed approves the amount and the party in a real channel.
4. `status` is computed, never set by hand: `viable` (positive margin at the cheapest market price), `thin` (under 15%), `not_viable` (negative), `partial` (cost is missing a component), `unknown` (no unit cost).

## Top level

| field | type | notes |
|---|---|---|
| `schema` | string | always `empire.products/1` |
| `generated_at` | ISO8601 with offset | when this file was written |
| `feed` | string | this file's public URL |
| `note_ar` | string | what the file is and the no-invention rule |
| `fx` | object | `{usd_egp, source_url, read_at, note_ar}` - the rate used for any dollar conversion |
| `counts` | object | products, with_cost, with_margin, with_demand_signal, viable, thin, not_viable, partial, unknown |
| `products` | array | product objects, below. الرقمي بيدخل هنا كمان بـ`lane: "digital"` عشان يظهر في التطبيق
| `ranking` | array | computed order by `margin.local_pct_low`: `{rank, product_id, name_ar, margin_low, margin_high, status, status_ar}` |
| `selection_rule_ar` | string | how the hour suggestion is chosen |
| `hour_suggestion` | object | one product, the hour's pick, below |
| `production_plan` | object | the consumable production plan, below |

## Product object

| field | type | notes |
|---|---|---|
| `id` | string | stable key |
| `name_ar`, `name_en` | string | display names |
| `category_ar` | string | category |
| `audience_ar` | string | who buys it |
| `what_ar` | string | what gets made, one line - the production spec |
| `channels` | array | `local`, `export` |
| `demand` | object | `{signal_ar, metric, value, unit, source_url, source_kind, read_at}`; `value` may be null |
| `price_local` | object | `{min_egp, max_egp, source_url, source_kind, read_at, note_ar}` |
| `price_export` | object or null | `{min_usd, max_usd, source_url, source_kind, read_at, note_ar}` |
| `cost` | object or null | `{unit_egp_min, unit_egp_max, basis, moq, source_url, source_kind, read_at, note_ar}` |
| `cost_alt` | array | other cost bases found (e.g. China FOB next to an Egyptian POD price) |
| `margin` | number or null | نسبة الهامش الأدنى (رقم). التطبيق بيقراها كرقم: `numN(p.margin)` |
| `margin_detail` | object or null | `{local_pct_low, local_pct_high, formula_ar, price_basis_ar, excludes_ar, cost_complete}` |
| `margin_pct` | number or null | نفس `margin` (للتوافق) |
| `lane` | string | `physical` (الافتراضي) أو `digital` |
| `status`, `status_ar`, `status_reason_ar` | string | computed viability |
| `competitors` | array | `{name, url}` |
| `suppliers` | array | `{name, platform, url, note_ar}` - research only, nobody contacted |
| `gaps` | array | `{field, reason_ar}` - one row per missing number |
| `production` | object | per-product production block, below |

### `production`
`{spec_ar, unit_cost_egp, unit_cost_egp_max, unit_cost_source_url, unit_cost_source_kind, target_price_egp, target_price_egp_max, target_price_source_url, first_batch_qty, first_batch_basis_ar, batch_cost_egp, gross_margin_pct, gross_margin_pct_high, ready, needs_user_approval, blockers_ar}`

`first_batch_qty` is the supplier's published minimum order when one exists, otherwise null. `batch_cost_egp` is `first_batch_qty x unit_cost_egp_max` and is null when the quantity is unknown - it is never an invented batch size.

## `hour_suggestion`

**ده الشكل اللي التطبيق بيقراه بالحرف** (`tpTop` في `assets/index.html` جوه الـAPK). أي حقل مش هنا مش بيتعرض.

`{decided_at, status, product_id, name_ar, what_ar, make_cost_egp, make_cost_basis_ar, make_cost_source_url, sell_price_egp, sell_price_basis_ar, sell_price_source_url, gross_margin_pct, gross_margin_note_ar, audience_ar, why_now_ar, next_hour_ar, deadline, sources[]}`

- `status`: التطبيق بيترجم `research_only` و`ready` بس؛ أي قيمة تانية بتظهر كنص تقني، فسيبها `""` لما مفيش اقتراح.
- لما مفيش فرصة جديدة: `name_ar` = «مفيش فرصة جديدة الساعة دي»، والشرح في `what_ar` و`why_now_ar` و`next_hour_ar`، والأرقام `null`. الاقتراح مش بيتكرر على منتج جاهز.

## `production_plan`

The shape the production line consumes directly.

| field | type | notes |
|---|---|---|
| `generated_at` | ISO8601 | |
| `note_ar` | string | no item runs before Mohamed approves amount and party |
| `inputs` | object | `audience_plan` and `trend_plan`: `{file, generated_at, note_ar, fields_used?}` |
| `rule_ar` | string | how items are ordered and what goes to the other two arrays |
| `items` | array | ready-to-approve production items, highest margin first |
| `blocked_items` | array | `{product_id, name_ar, status, status_ar, reason_ar}` - not viable at current numbers |
| `needs_data_items` | array | `{product_id, name_ar, missing[]}` - what to read next |

### `items[]`
| field | type | notes |
|---|---|---|
| `rank` | int | order to run |
| `product_id`, `name_ar` | string | |
| `action` | string | `make_first_batch` |
| `spec_ar` | string | what to make |
| `unit_cost_egp`, `unit_cost_egp_max` | number or null | with `unit_cost_source_url`, `unit_cost_source_kind` |
| `target_price_egp` | number | cheapest observed market price, with `target_price_source_url` |
| `first_batch_qty`, `first_batch_basis_ar`, `batch_cost_egp` | number or null | from the supplier's published MOQ |
| `gross_margin_pct`, `gross_margin_pct_high` | number | before shipping, platform fees and marketing |
| `status`, `status_ar` | string | |
| `audience` | object | `{field, segment_ar, market, evidence_ar, evidence_source_url, audience_plan_row, note_ar}` |
| `supplier` | object or null | `{name, platform, url}` - research only |
| `blockers_ar` | array | includes the approval line |
| `needs_user_approval` | bool | always true |

## `variants` (optional, on a product and on its `production_plan` entry)

When one product has more than one sellable size and the size changes the verdict, the product carries `variants[]` and `variants_note_ar`. Each variant shows its own numbers instead of one averaged figure.

| field | type | notes |
|---|---|---|
| `variant` | string | short label, e.g. `60x120` |
| `spec_ar` | string | the size in words |
| `weight_g` | number or null | weight per unit used in the cost arithmetic |
| `unit_cost_egp`, `set3_cost_egp` | number | cost per unit and for the 3-piece set |
| `price_low_egp`, `price_high_egp` | number | the same market price band for every variant, so the numbers are comparable |
| `margin_low`, `margin_high` | number | margin at the cheapest and the dearest market price |
| `status`, `status_ar` | string | the variant's own verdict |
| `source_url`, `source_kind`, `note_ar` | | where the cost came from and the arithmetic |

`variants_note_ar` states that every variant is measured against the same cheapest market price, so the cheap end is a conservative floor for the heavier sizes. The product-level `status` stays the verdict for the size in the product's own `what_ar`.

## `net_margin` (per product)

The real number: gross margin minus everything it costs to get one order delivered and returned.

| line | source |
|---|---|
| `unit_cost` | the product's `cost` |
| `packaging` | box price by size (Cepack published small-quantity prices: small 26.7, medium 40, large 50 EGP) |
| `shipping` | Aramex Egypt, 1 kg Cairo to Cairo, 107 EGP (`shipping_reference`) |
| `channel_commission` | Jumia commission for the product's category, as published for 2026: fashion 15%, home 13%, health and beauty 13%, kids toys 10% |
| `ads_per_order` | Egypt 2026 benchmark by sector: fashion 35-65, beauty 45-85, home 80-160 EGP per order |
| `returns` | Egypt average return rate 15-22%; counted as if the returned unit cannot be resold (shipping both ways plus its cost) |

Fields: `scenario_low` and `scenario_high` (worst and best case with the customer paying shipping), `scenario_low_if_customer_ships`, `scenario_high_if_customer_ships`, `net_pct_low`, `net_pct_high`, the same two when we pay shipping, `break_even_price_for_15pct_net_*` (the price a sale needs to clear 15% net), `sources`, `assumptions_ar`, and `unknown_ar` for the lines that are still not measured (our own ad cost and each product's real return rate).

Product level also gets `net_status` / `net_status_ar`, and `ranking_net` orders the inventory by net margin instead of gross.

### `min_order_value_to_profit_*`

The order value a product needs before it earns anything: `basket_egp` (the money the order must reach), `units_at_cheapest_price` (how many units that is at the cheapest observed price), `for_15pct_net_egp` (the value needed to clear 15% net). Two variants: `if_customer_ships` and `if_we_ship`. It is also copied onto each `production_plan` item and onto `hour_suggestion`.

Top-level `estimates_disclaimer_ar` states in the file that the cost lines are market estimates (Jumia commission, Paymob fees, Aramex shipping, Cepack packaging, an Egypt ads benchmark and the national average return rate), not this business's measured costs, until one real order is measured.

## الواقع اللي التطبيق بيقراه (متحقق 2026-12-11)

القارئ مش في المستودع: `assets/index.html` مدمج جوه الـAPK. الدوال: `tpTop` للاقتراح، `tpCard` للمنتج، `SYS_ROWS` لسطر الملخص.

بيقرأ بالحرف: `demand.value/unit/signal_ar`, `price_local.min_egp/max_egp`, `price_export.min_usd/max_usd`, `cost.unit_egp_min/max/basis/moq`, `margin` (رقم), `competitors[].name/url`, `suppliers[].name/platform`, `gaps[].field/reason_ar`, `counts.with_demand_signal/viable/products`, `production_plan.blocked_items[].reason_ar`.

الملف بيتبع التطبيق، مش العكس.
