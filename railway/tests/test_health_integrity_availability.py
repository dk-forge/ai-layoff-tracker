"""Exercise the public health renderer with offline REST responses."""
import json
import subprocess
import unittest

from jsrun import NODE, PLUGIN, require_node


class HealthIntegrityAvailability(unittest.TestCase):
    def render(self, integrity):
        require_node(self)
        script = """
const fs = require('node:fs');
const vm = require('node:vm');
const integrity = JSON.parse(process.argv[2]);
const elements = new Map();
const responses = {
  'quality-status': {source_health: {example: {status: 'degraded'}}},
  'integrity-status': integrity,
  status: {},
  'review-queue': {total: 3},
  'benchmarks/recall': [],
  'dataset-releases': {},
  'source-runs': {runs: []},
};
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), {
  altHealthData: {apiUrl: '/'},
  document: {
    getElementById(id) {
      if (id.startsWith('alt-widget-')) return null;
      if (!elements.has(id)) elements.set(id, {addEventListener() {}});
      return elements.get(id);
    },
  },
  fetch: async url => {
    const data = responses[url.slice(1).split('?')[0]];
    return {ok: data !== null, json: async () => data};
  },
  setInterval() {},
  setTimeout() {},
  console,
});
setImmediate(() => console.log(JSON.stringify(Object.fromEntries(elements))));
"""
        result = subprocess.run(
            [NODE, "-e", script, str(PLUGIN / "assets/health.js"), json.dumps(integrity)],
            capture_output=True, text=True, check=True, timeout=5,
        )
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_failed_integrity_request_leaves_counts_unavailable(self):
        elements = self.render(None)
        summary = elements["alt-health-summary"]["innerHTML"]
        self.assertEqual(summary.count("<b>Unavailable</b>"), 3)
        self.assertIn("<b>1</b><span>degraded source</span>", summary)
        backlogs = elements["alt-health-backlogs"]["innerHTML"]
        self.assertIn("Integrity counts are unavailable", backlogs)
        self.assertIn("3 high-impact records queued", backlogs)
        self.assertNotIn("0 retained excerpts pending", backlogs)

    def test_reported_zero_still_displays_as_zero(self):
        elements = self.render({
            "canonical_events": 42,
            "source_reports": 50,
            "source_report_hashes_remaining": 0,
            "canonical_events_without_linked_source_reports": 0,
            "metadata_completeness": {
                "rows_missing_industry": 0,
                "us_rows_missing_job_location_state": 0,
            },
        })
        summary = elements["alt-health-summary"]["innerHTML"]
        self.assertIn("<b>42</b><span>canonical entries</span>", summary)
        self.assertIn("<b>50</b><span>retained reports</span>", summary)
        self.assertIn("<b>0</b><span>evidence hashes pending</span>", summary)
        self.assertIn("0 retained excerpts pending", elements["alt-health-backlogs"]["innerHTML"])
