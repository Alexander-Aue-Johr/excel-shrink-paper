# Bounded chart-monitor readiness recovery

This local development packet preserves the readiness sharing-lock failure,
the narrow source change, five focused readiness tests, existing monitor
ownership tests, three closed native controls and all 20 recorded image pairs.
The E4 deletion is a deliberately constructed negative, not a new regression in
the corrected SheetShrink producer.

Run `python -B verify_packet.py` with Pillow installed. Verification checks all
manifest files, exact inputs, closed job receipts, complete RGBA pixel pairs,
the single-record E4 deletion and the CRLF/LF-only baseline source difference.
The verifier uses packet-relative paths. Original machine paths in raw audit
documents are historical provenance.

The five readiness controls can also run on Windows PowerShell with
`powershell -NoProfile -File source/office-capture/tests/targeted-chart-readiness.tests.ps1`.
Native Excel replay requires Excel, the qualified capture runtime and private
desktop/add-in setup; those prerequisites and the executable are not bundled.
The runtime manifest records their original identities. This evidence packet
is not an HTML Atlas export and does not need generated report pages.

A successful native retry does not prove that the file lock occurred again.
The focused tests deliberately hold that lock; the native controls check the
integrated comparison and preservation of the known chart-format negative.
No artifact asserts researcher review, completed corpus validation or a
completed 48-hour stability window.
