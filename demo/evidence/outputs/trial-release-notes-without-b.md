# Northwind Freight rates: release 2026.12

## Action needed
- The `price` field in `/quote` responses (a decimal number in euros) is being replaced by `price_cents` (a whole number of cents). Switch to `price_cents` before 15 January 2027, when `price` is removed. [NWF-215]

## New
- Each quote now includes `eta_days`, the estimated delivery time in working days. [NWF-212]

## Fixed
- A quote with a negative weight now returns error 400 instead of a negative price. [NWF-221]
- API keys are now compared exactly as issued, so a key sent in a different letter case no longer gets around the rate limit. Send your key exactly as you received it. This was reported by a partner, and we found no misuse. [NWF-224]
