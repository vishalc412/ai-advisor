# Northwind Freight rates: release 2026.12

## Action needed
- In quote responses, `price` (a decimal amount in euros) is replaced by `price_cents` (a whole number of cents). The old `price` field is removed on 15 January 2027, so switch to `price_cents` before then. [NWF-215]

## New
- Each quote now includes `eta_days`, the estimated delivery time in working days. [NWF-212]

## Fixed
- A quote for a weight below zero now returns error 400 instead of a negative price. [NWF-221]
- A security fix for API keys. [NWF-224]
