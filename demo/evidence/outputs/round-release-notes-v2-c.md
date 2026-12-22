# Northwind Freight rates: release 2026.12

## Action needed
- The `price` field in `/quote` responses (a float in euros) is replaced by `price_cents` (an integer). `price` is removed on 15 January 2027, so switch to `price_cents` before then. [NWF-215]

## New
- Each quote now includes `eta_days`, the estimated delivery time in working days. [NWF-212]
- Quote responses now include `price_cents`, the price as an integer number of cents. [NWF-215]

## Fixed
- A quote with a weight below zero now returns error 400 instead of a negative price. [NWF-221]
- A security fix for API keys. [NWF-224]
