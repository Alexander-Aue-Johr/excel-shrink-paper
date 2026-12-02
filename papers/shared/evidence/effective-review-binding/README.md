# Effective-identity review annotation controls

Review lookup uses the effective current producer candidate. Evidence verification still checks the actual observed candidate, report digest and explicit identical-ZIP-payload reuse certificate. Confusing the two identities can lose an existing review annotation after valid reuse.

Run `python test_review_binding.py` here. It extracts only digest/bind functions from the frozen machine-bound exporter, runs them against exact archived bytes from two retained native reports in an isolated temporary directory, rejects six mutations, and compares eight prior worksheet annotations against the actual completed export. The source-report paths in the test are aliases of those same archived bytes; raw provenance records retain their original paths.

This test does not execute the full exporter, reopen Excel, requalify the native method, clear raw differences, or assign researcher review. The two compressed reports and two evidence documents are fixture payloads, not a standalone Atlas. The complete export and its browser/image navigation were checked separately.
