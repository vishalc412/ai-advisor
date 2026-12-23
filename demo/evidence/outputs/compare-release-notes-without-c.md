# Northwind Freight rates: release 2026.12

## Action needed
- The `price` field in `/quote` responses (a float in euros) is replaced by `price_cents` (an integer). The old `price` field is removed on 15 January 2027, so switch to `price_cents` before then. [NWF-215]

## New
- Each quote now includes `eta_days`, the estimated delivery time in working days. [NWF-212]

## Fixed
- A negative weight no longer returns a negative price. It now returns error 400. [NWF-221]
- Security: API keys sent in mixed case no longer skip the rate limit. Keys are now compared exactly. A partner reported this, and no misuse was found. [NWF-224]
