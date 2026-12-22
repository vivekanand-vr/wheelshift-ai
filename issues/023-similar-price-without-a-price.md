# 023 — "similar price" is shown when the source has no price

| Severity | Area | Status | Location |
|---|---|---|---|
| Low | Similarity engine | Open | `app/services/content_similarity.py:218-226` |

## Problem

When the source price is 0 or missing, the price difference is set to 0, which counts as "similar price".

## Reproduced

A car without a selling price got suggestions of ₹10 lakh labelled "similar price".

## Suggested fix

Skip the price reason unless both prices are greater than 0.
