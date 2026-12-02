# BAE duplicate correction review

[Issue #3476](https://github.com/dk-forge/todo/issues/3476) reports that live
rows 188035 (BAE Air Division) and 188390 (BAE Systems) each count 1,000 jobs.
The IDs and the division name did not occur in the tracked code or tests at
`8f9c7d80`. The alert comes from `CrossAliasDuplicateInvariant` in
[`railway/data_integrity.py`](../railway/data_integrity.py), which reads live
`/query` rows. [Its tests](../railway/tests/test_cross_alias_duplicate_guard.py)
cover the detection pattern, and
[`test_move_source_reports.py`](../railway/tests/test_move_source_reports.py)
covers the correction CLI's merge behavior.

## Evidence and keeper

Follow the [correction runbook](RUNBOOK.md). On a host that can reach the blog,
look up both names with `/wp-json/layoffs/v1/query?company=...` and match the
exact IDs. Read `/wp-json/layoffs/v1/event/<row_id>/sources` for each, then
compare their primary sources for announcement date, geography, scope and job
count. Matching names and counts alone are insufficient. The live API was
unreachable from the review environment, so keeper selection is pending
primary-source review.

If both rows describe one event, keep the row whose facts best match the
primary source. The merge preserves the keeper's facts and transfers the
duplicate's source reports. Stop if the evidence points to separate events
or the chosen keeper's facts need an independent correction.

## Signed-off merge procedure

Use the [correction CLI](../railway/apply_correction.py). The current
`apply-correction.yml` dispatch menu has no `merge` option. From an authorized
environment with `WP_API_KEY` and `WP_SITE_URL=https://asktherecruiter.com/blog`,
set `KEEPER_ID` and `DUPLICATE_ID` to the reviewed IDs in that order. Set
`REVIEWED_REASON` to a source-supported explanation suitable for the public
corrections log. Preview the source transfer with:

```bash
python3 railway/apply_correction.py --action merge --ids 188035,188390 \
  --fields "{\"keeper_id\": ${KEEPER_ID:?}, \"duplicate_ids\": [${DUPLICATE_ID:?}]}" \
  --reason "${REVIEWED_REASON:?}"
```

Check that the preview displays the expected sources for both IDs. An
authorized operator can then repeat it with `--apply`. Verify that the
keeper retains the correct facts and both sets of source reports, the
duplicate is gone, and the public corrections log records the reason. Recheck
the live duplicate invariant and the affected aggregate. A confirmed
duplicate accounts for 1,000 excess jobs and one excess entry before unrelated
changes to the aggregate.

If the correction is linked to an open headline slice in
`railway/headline_incidents.json`, follow the runbook's headline incident
procedure after verification. Use `railway/data_integrity.py --close-incident`
with the open slice, reviewer, reason, both row IDs and verified replacement
jobs and entries for that slice. The duplicate invariant itself has no
sticky incident to close with this flag.

This review performed no correction, dry run or incident closure.
