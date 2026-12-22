# Inventory health

Finds vehicles that tie up money for too long, and suggests what to do about each one. Every vehicle in stock gets a score from 0 to 100; higher is healthier.

**Source:** `app/services/inventory_health.py` · **Endpoints:** [API reference](API_REFERENCE.md#inventory-health)

![Inventory health](images/inventory-health.png)

| Label | Score | Urgency | Setting |
|---|---|---|---|
| **HEALTHY** | 60 and above | LOW | `IH_HEALTHY_THRESHOLD` |
| **AT_RISK** | 35–59 | MEDIUM | `IH_AT_RISK_THRESHOLD` |
| **STALE** | below 35 | HIGH | |

A `RESERVED` vehicle always has urgency LOW, because a buyer is already committed.

## Signals

**1 · Age (max 50).** Days since `purchase_date`, or since `created_at` if that is empty.

| Days in inventory | under 30 | 30–59 | 60–89 | 90 or more |
|---|---|---|---|---|
| Points | 50 | 35 | 20 | 0 |

The limits are `IH_FRESH_DAYS`, `IH_AGING_DAYS` and `IH_STALE_DAYS`. The 60-day step is close to the backend dashboard's "aging inventory" list, which starts after 60 days.

**2 · Demand (max 30).** Inquiries about this vehicle in the last 30 days (`IH_DEMAND_WINDOW_DAYS`).

| Inquiries | 3 or more, or `RESERVED` | 2 | 1 | 0, in stock under 30 days | 0 |
|---|---|---|---|---|---|
| Points | 30 | 22 | 15 | 15 | 0 |

**3 · Price (max 20).** The selling price compared with the market price, in percent (`marketPositionDelta`).

| Difference | 5 % or more below | within 5 % | 5–15 % above | more than 15 % above | unknown |
|---|---|---|---|---|---|
| Points | 20 | 15 | 7 | 0 | 10 |

The market price is the median for the same model, at most two model years apart. `marketBasis` tells where it comes from:

1. `SALES`: sales in the last 365 days (`IH_SALES_WINDOW_DAYS`)
2. `LISTINGS`: selling prices of other vehicles in stock, when there are too few sales
3. `null`: fewer than 3 vehicles in both (`IH_MIN_COMPARABLES`), so there is no market price

## Suggested action

The first rule that applies is used:

| Situation | Suggestion |
|---|---|
| Reserved | Follow up with the client |
| No selling price | Set a price |
| HEALTHY | No action needed |
| Not `AVAILABLE`, for example in maintenance | Resolve it so the vehicle can be sold |
| More than 5 % above the market | Reduce the price by the stated percentage. Says so if the market price is below the purchase price |
| No recent inquiries | Promote the listing or move it to another location |
| Otherwise | Follow up on open inquiries |

## Example

A car bought 120 days ago is offered at ₹12.5 lakh, had no inquiries this month, and similar cars sold for ₹10 lakh:

| Signal | Points |
|---|---|
| Age: 120 days | 0 |
| Demand: 0 inquiries | 0 |
| Price: 25 % above the market | 0 |
| **Total** | **0 — STALE, urgency HIGH** |

Suggestion: *Consider a price reduction of about 20% to match similar vehicles.* (From 12.5 to 10 lakh is −20 %.)

## Good to know

- Points and limits are set by judgement. Review them with the business once real results are visible.
- Mileage, condition and location do not affect the market price, so treat it as a guide.
- After 90 days a vehicle can no longer be HEALTHY, however much interest it gets.
- `SOLD` and `EXPORTED` vehicles are left out.
- Results are not cached. The list needs four queries whatever the size of the inventory.
