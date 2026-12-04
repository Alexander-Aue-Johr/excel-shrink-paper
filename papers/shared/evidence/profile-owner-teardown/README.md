# Bounded profile-owner teardown

This local development packet documents a supervisor lifecycle correction.
It is not a new native workbook comparison, a visual-preservation claim or a
completed 48-hour stability demonstration.

Two production attempts were interrupted when the local Atlas builder crossed
its V: disk reserve. Their resource-stop proofs reported drained owned jobs,
but the immediate exact-owner check still observed a live process. The raw
failed attempt and resource-stop records are retained here. Later safe recovery
certificates were issued only after exact owner exit; the source cases and full
native histories remain external at the paths in the proofs.

The corrected helper validates job/lease ownership first, then waits with a
two-second monotonic deadline and 50-ms polling. It never certifies a genuinely
live owner. PID reuse, identity-query errors, changed lease markers and conflicting
certificates remain fail-closed. A matching existing certificate is idempotent.
No marker is manually freed by this publisher.

## Evidence and limits

The unit suite has 12 cases, using synthetic publisher fixtures and a controlled
clock. Two additional real owned Python processes verify delayed exit, refusal
of a still-live owner, wrong creation identity, process termination and held
process-handle behavior. The successful long-owner control reproduces a live
owner after the job counter reaches zero; one subsequent polling interval
establishes exit. This is a process-lifecycle control, not an Excel fault test.

The first real-process driver asserted immediate process exit after a zero job
count and failed. Its driver/log/closed receipt are preserved as failed evidence.
The corrected driver explicitly waits for the signaled owner and passes. Neither
failed artifact is relabelled as successful. The old helper is included unchanged;
AST comparison confirms its identity-query and lease/job validation functions
are unchanged in the new helper. The older held-handle proof is retained too.

Run `python -B code/tests/test_native_resource_profile_recovery_v2.py -v` on Windows
to replay the isolated unit suite without Excel. The frozen real-process drivers
retain their actual external work paths and need the bounded MemoryJob helpers,
Windows Python/psutil, native_job_receipts and fresh output directories. They do
not provide a portable full-corpus replay. Do not overwrite old experiment roots.

All packet files except manifest.json are checksum-listed. No publication or
researcher review is claimed.
