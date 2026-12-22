# Northwind Freight rates: release 2026.12

## Action needed
- The quote response field `price` (a decimal number in euros) is replaced by `price_cents` (a whole number of euro cents). The old `price` field is removed on 15 January 2027, so switch to `price_cents` before then. [NWF-215]

## New
- Each quote now includes `eta_days`, the estimated delivery time in working days. [NWF-212]

## Fixed
- A quote with a negative weight no longer returns a negative price. It now returns error 400. [NWF-221]
- Security: an API key sent in mixed case could skip the rate limit. Keys are now compared exactly. A partner reported this, and we found no sign of misuse. [NWF-224]
