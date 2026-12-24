# Repair-conditioned Enron validation — reviewed report

Twelve Enron workbooks, two paths each: R(O) versus R(S(O)), and R(O) versus S(R(O)).
All 24 workflows completed. The supplementary runs confirm 48 native Done rebuild sessions.
All 566 visible-cell reference image pairs are exact RGBA matches.
Of 191 selected region/chart pairs, 189 are exact and two retain pixel differences.

## Researcher review

Both displayed findings were explicitly reviewed by the researcher in the conversation:
**Researcher reviewed — rendering variation; no visual regression**.

| Worksheet | Chart | Changed pixels | Maximum channel delta | Decision |
|---|---|---:|---:|---|
| results | Chart 10 | 12 | 19/255 | Researcher reviewed — rendering variation; no visual regression |
| results | Chart 7 | 2 | 15/255 | Researcher reviewed — rendering variation; no visual regression |

There are now zero unresolved visual findings and zero confirmed visual regressions
within the validated repair-conditioned scope. Twenty-three paths had no pixel or
geometry findings; one has two researcher-reviewed rendering findings. The two raw
pixel differences and all four original review images remain unchanged. Exact
image equality still means755of757observed pairs, not757of757.

Current reviewed report: [reviewed-workflow-report.json](reviewed-workflow-report.json).
Review provenance and exact image hashes: [researcher-review.json](researcher-review.json).
The immutable automated observations remain in workflow-audit.json and chart-findings.json;
their earlier unreviewed statuses record the state before this review and are superseded
by the explicit review record. summary.pre-review.json preserves the earlier report summary.

The review concerns these two chart image pairs, not every cell or hidden state.
Six very-hidden Module1 worksheets have no stored cell values/formulas and were not
visually unhidden. No claim is made for printing, embedded activation, the whole Excel
grid or equivalence to unrepaired inputs. Raw originals remain unchanged. No public
Atlas or Origin update was performed. Both local Post-ICDE paper PDFs were rebuilt, their modified pages visually checked, and previous PDFs backed up. See pdf-deliverables.json; frozen ICDE PDFs remain unchanged.
