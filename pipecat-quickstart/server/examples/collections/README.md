# Collections workflow example

This folder preserves the collections-domain policy classifier as a reference
workflow. It is **not imported or enabled** by the generic voice runtime.

The example includes regex-based intent detection and required-field checks
for promise-to-pay, already-paid, callback, dispute, and human follow-up
outcomes. It is a prototype, not a compliance control or production policy
engine. Expand language coverage and add adversarial, multilingual, and
workflow-level tests before using it beyond synthetic demonstrations.

Run the preserved unit tests from this directory:

```bash
python -m unittest -v test_policy
```

The original assignment-only write-up, evaluation workbook, and submission
bundle are not part of the generic project.
