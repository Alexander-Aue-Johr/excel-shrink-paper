# Owned logarithmic-chart warning recovery

This local development packet contains five complete portable native report bundles, exact input workbooks, and selected raw failed-attempt receipts. Cases 897003 and 898001 are deliberately mutated negative controls, not SheetShrink regressions. Case 34300 is the subsequent regular-queue retry; the other four are private qualification runs.

Run `python -B verify_packet.py` with Pillow installed. The verifier checks the manifest, exact input hashes, closed native/retention receipts and every retained full RGBA image pair. It also checks the source-value mutation and the saved original/candidate chart caches. It does not rerun Excel or prove uncaptured pixels equal. Repeating native captures requires Windows Excel, the qualified capture runtime and its private-desktop/add-in setup; those prerequisites are not bundled.

The audit documents retain original machine paths as historical provenance. The portable verifier uses only packet-relative paths. Earlier failed controls and the correction of an over-specific interpretation of an owner-check error remain explicit. A warning acknowledgement is separate metadata and cannot waive a pixel finding. None of these artifacts asserts researcher review, completed corpus coverage or completed multi-day stability.
