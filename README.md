# NormaPro Validator
Early-stage prototype, version 0.1.0.

An independent, offline Python validator for structured maintenance-operation catalogs. No proprietary dataset, workshop rates, user records, or production code is included. Examples are entirely fictional.

## Quick start
Python 3.10+; standard library only.
```sh
python validator.py examples/valid.json
python validator.py examples/invalid.csv
python -m unittest discover -s tests -v
```
Exit codes: 0 = no findings; 1 = validation findings; 2 = unreadable or malformed input.

## Catalog schema
UTF-8 JSON array of objects or CSV with headers:
- id: globally unique operation identifier.
- vehicle: explicit applicability scope (e.g. a variant identifier).
- operation: name, unique per scope.
- minutes: integer working minutes (1–10080, a configurable-in-code prototype bound; not a repair norm).
- includes: optional JSON array or semicolon-separated CSV identifiers for operations already included in the parent operation.

Text keys are normalized by case and whitespace. All includes must refer to a unique existing operation within the same scope. The validator reports duplicate keys, conflicting minutes, invalid values, unresolved/ambiguous references, self-references, scope mismatches, individual included durations exceeding the parent duration, and inclusion cycles.

The JSON report contains codes and row numbers, not original records. Input limit: 10 MiB / 20,000 rows. No network requests or external packages.

## Limits
This checks internal consistency, not engineering correctness, source credibility, or actual vehicle applicability. It does not calculate repair prices or infer overlapping labor durations. An inclusion relationship is not proof that a time should be subtracted. Vehicle scope identifiers must already encode the necessary variant distinctions. Integrating with real catalogs requires a separately reviewed adapter.

## License and contribution
The standalone validator is available under the MIT license (see LICENSE). The license does not cover proprietary NormaPro datasets or applications outside this repository.

Bug reports and contributions are welcome after public release. Please submit minimal fictional examples and reproducible steps; do not include proprietary data, customer records, VINs or other personal information. This prototype has no demonstrated external adoption yet.
