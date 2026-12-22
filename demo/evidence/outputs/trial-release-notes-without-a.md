# Northwind Freight rates: release 2026.12

## Action needed
- Quote responses now give the price as `price_cents`, a whole number of cents, in place of `price`, a decimal amount in euros. The old `price` field is removed on 15 January 2027, so switch to `price_cents` before then. [NWF-215]

## New
- Each quote now includes `eta_days`, the estimated delivery time in working days. [NWF-212]

## Fixed
- A parcel weight below zero no longer returns a negative price. The request is now rejected with error 400. [NWF-221]
- Security: API keys sent in mixed case could skip the rate limit. Keys are now compared exactly. This was reported by a partner, and no misuse was found. [NWF-224]
