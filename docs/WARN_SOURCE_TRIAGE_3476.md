# WARN source triage for issue #3476

Reviewed 2026-12-02 against the December 1 source ledger. The state landing
pages resolve in the web index. Direct requests from the Cloud workspace to
the collector hosts fail at the HTTPS proxy with CONNECT 403 before reaching
the publishers. The indexed pages do not expose the data returned to the
collectors, so the current payloads and the precise failure points remain
unverified.

| State | Collector and official source | What the evidence shows |
| --- | --- | --- |
| GA | `sources/warn_custom.py::fetch_ga` reads the [TCSG WARN Public View](https://www.tcsg.edu/warn-public-view/) and submits a fresh GravityView nonce to its DataTables AJAX endpoint. The pinned generic scraper uses the same endpoint and also reads a historical CSV. | The public page shows the current table headings, including Submitted Date and Total Number of Affected Employees, without the AJAX rows. The ledger fell back to 2023-04-01 after reaching a 2026-11-16 frontier. Fresh collection could not be verified without the landing script and AJAX response. |
| NY | The pinned `warn-scraper` downloads a Tableau CSV associated with the [NY DOL WARN Dashboard](https://dol.ny.gov/warn-dashboard). `fetch_ny_history` reads the [retired database](https://dol.ny.gov/warn-notices) and linked archived notices. | The state identifies Tableau as the live register and directs January through April 1, 2025 readers to the retired database. The ledger fell from a 2027-03-31 frontier to 2025-06-30. The archive cannot replace the live feed. The current CSV content and whether the workbook view or date mapping changed could not be verified. |
| IL | The pinned `warn-scraper` reads an XLSX export from `apps.illinoisworknet.com/iebs/api/public/export`. [DCEO](https://dceo.illinois.gov/workforcedevelopment/warn.html) links the workNet dashboard and [monthly reports](https://www.illinoisworknet.com/LayoffRecovery/Pages/ArchivedWARNReports.aspx). | The most recent report visible in the indexed archive was October 31, 2026. The ledger's latest parsed effective date was November 5, 2026. The monthly archive alone cannot establish whether the dashboard lists newer notices. The live XLSX response was unavailable for comparison. |

The December 1 [WARN import run](https://github.com/dk-forge/ai-layoff-tracker/actions/runs/46652978803)
concluded successfully. The individual state frontiers in the ledger still
show the collection gaps. A follow-up from a host with access should compare
Georgia's AJAX status and row shape, New York's CSV headers and date range,
and Illinois' XLSX headers and latest notice dates against the dashboard.
Preserve a representative response for any parser regression test and follow
the [collector freshness playbook](RUNBOOK.md) when validating the repair.
