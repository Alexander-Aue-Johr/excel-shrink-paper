# Reserved-name definition equivalence

This local post-submission guard preserves a legacy built-in alias unless its
prefixed counterpart has the same scope, expression bytes, and remaining XML
attributes. Attribute order and quote choice do not establish a difference;
formula-expression spelling is not normalized or evaluated.

Six focused tests and the core suite (332 passed, one ignored) passed. The old
rule failed two added negative tests, but that earlier wrapper did not produce
a qualified closed-job receipt. See the retained history in proof759. The final
compile and test phases all exited normally with zero remaining owned processes.

Two real producer controls are included as complete XLSX triples. Case19782
retains seven distinct definitions previously removed; only workbook.xml changes
against the old candidate. Case20066 has identical ZIP payloads to its old
candidate, including the removal of one truly matching alias. These are producer
output checks, not native visual comparisons. Original-side Name Conflict failures
remain unresolved; neither alias normalization nor a new visual-regression verdict
has been admitted. Whole-corpus regeneration/revalidation remains pending.

Run `python verify_evidence.py` for hashes, closed test receipts, and actual ZIP
payload/definition checks. No external files or running Excel are required.
