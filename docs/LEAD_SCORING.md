# Lead scoring

Rates how likely an inquiry is to become a sale, so that sales staff can start with the best leads. The score is the sum of six signals, from 0 to 100.

**Source:** `app/services/lead_scoring.py`

![Lead scoring model](images/lead-scoring-model.png)

| Label | Score | Setting |
|---|---|---|
| **Hot** | 70 and above | `LS_HOT_THRESHOLD` |
| **Warm** | 40–69 | `LS_WARM_THRESHOLD` |
| **Cold** | below 40 | |

## Signals

**1 · Purchase history (max 30).** Vehicles the client has already bought, from `clients.total_purchases`.

| Purchases | 0 | 1 | 2 | 3 or more |
|---|---|---|---|---|
| Points | 0 | 15 | 22 | 30 |

**2 · Inquiry type (max 20).** How close the request is to buying. Case, spaces and hyphens do not matter: `Test Drive` equals `TEST_DRIVE`.

| Type | Points |
|---|---|
| `TEST_DRIVE`, `TEST_DRIVE_REQUEST` | 20 |
| `PURCHASE_INQUIRY`, `PURCHASE`, `PRICE_NEGOTIATION` | 18 |
| `FINANCING`, `FINANCING_INQUIRY` | 15 |
| `VISIT` | 12 |
| `GENERAL_INFO`, `GENERAL`, `VEHICLE_INFO` | 5 |
| Anything else, or empty | 3 |

The backend stores this field as free text. Unknown values are written to the log, so new ones can be added to `_INQUIRY_TYPE_POINTS`.

**3 · Reservation status (max 15).** The best status among *all* reservations the client ever made, for any vehicle.

| Status | Points |
|---|---|
| `CONFIRMED`, `FULFILLED` (became a sale) | 15 |
| `PENDING` | 10 |
| `EXPIRED`, `CANCELLED` | 6 |
| No reservation | 0 |

**4 · Inquiry frequency (max 15).** The client's inquiries in the last 90 days (`LS_FREQUENCY_WINDOW_DAYS`).

| Inquiries | 0–1 | 2 | 3–4 | 5 or more |
|---|---|---|---|---|
| Points | 3 | 6 | 10 | 15 |

**5 · Response engagement (max 10).** Two parts are added:

| Condition | Points |
|---|---|
| Status is `IN_PROGRESS` or `RESPONDED` | 5 |
| Staff responded in under 2 hours / under 24 hours. A response dated before the inquiry is ignored | 5 / 3 |

**6 · Vehicle price band (max 10).** Selling price of the vehicle in the inquiry.

| Price (₹) | Points |
|---|---|
| Above 15,00,000 | 10 |
| 8,00,000 – 15,00,000 | 7 |
| 4,00,000 – 7,99,999 | 5 |
| Below 4,00,000 | 3 |
| No vehicle, or no price | 2 |

## Example

A client with one earlier purchase and a pending reservation asks for a test drive of a ₹10.8 lakh car. It is their 4th inquiry in 90 days, and staff replied within an hour:

| Signal | Points |
|---|---|
| Purchase history: 1 purchase | 15 |
| Inquiry type: `TEST_DRIVE` | 20 |
| Reservation: `PENDING` | 10 |
| Frequency: 4 inquiries | 10 |
| Response: `RESPONDED`, under 2 hours | 10 |
| Price band: ₹8–15 lakh | 7 |
| **Total** | **72 — Hot** |

## Request flow

![Single and batch requests](images/lead-scoring-flow.png)

Scores are cached for 15 minutes (`CACHE_TTL_LEAD_SCORE`), so a status change can take that long to show. `scoredAt` tells when the score was calculated.

## Good to know

- The lowest possible score is 8, not 0, because three signals have a minimum above zero.
- The points are set by judgement, not learned from past sales. Comparing scores with real conversions would be the natural next step.
- `CLOSED` inquiries can be scored too; they only lose the 5 status points.
- The points above are for the default weights. Other `LS_WEIGHT_*` [settings](CONFIGURATION.md#lead-scoring) scale all steps of a signal.
