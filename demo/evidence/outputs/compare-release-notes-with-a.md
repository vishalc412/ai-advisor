# Northwind Freight rates: release 2026.12

## Action needed
- The `price` field in quote responses (a decimal number in euros) is replaced by `price_cents` (a whole number of cents). Switch to `price_cents` before 15 January 2027, when `price` is removed. [NWF-215]

## New
- Each quote now includes `eta_days`, the estimated delivery time in working days. [NWF-212]

## Fixed
- A quote with a weight below zero now returns error 400 instead of a negative price. [NWF-221]

## Security fixes
- A security fix for API keys. [NWF-224]
