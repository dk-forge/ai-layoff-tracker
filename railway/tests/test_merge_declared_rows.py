"""A duplicate merge must not orphan a reviewer declaration (todo#3476)."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("php"), "requires PHP")
class MergeDeclaredRows(unittest.TestCase):
    def test_mixed_batch_preserves_both_ends_and_merges_unrelated_duplicate(self):
        db = Path(__file__).resolve().parents[2] / "wordpress-plugin/ai-layoff-tracker/includes/db.php"
        body = db.read_text().split("function alt_api_merge_events(", 1)[1].split("\n}", 1)[0]
        script = """
define('ARRAY_A', 'ARRAY_A');
function alt_db_table(){return 'jobs';}
function alt_events_table(){return 'events';}
function alt_source_reports_table(){return 'reports';}
function get_option($key, $default = false){
    return $key === 'alt_declared_supersets' ? [188754 => ['primary_id' => '188479']] : $default;
}
function alt_event_register_report_for_layoff($id, $row){return 1;}
function alt_event_for_layoff($id){return 1;}
function alt_event_add_report($event, $row){$GLOBALS['added'][] = $row['id'];}
function alt_row_in_us_headline(){return false;}
function alt_db_touch_utc(){return 'now';}
function alt_log_correction(){}
function rest_ensure_response($out){return $out;}
class WP_REST_Request {
    function get_param($name){
        return $name === 'merges'
            ? [['keeper_id'=>188905, 'duplicate_ids'=>[188754, 188479, 42]]] : 'test';
    }
}
class FakeDb {
    function prepare($sql, $id){return $id;}
    function get_row($id, $mode){return ['id'=>$id, 'job_count'=>100];}
    function delete($table, $keys){$GLOBALS['deleted'][] = $keys['id'];}
    function update(){}
}
$wpdb = new FakeDb();
function alt_api_merge_events(""" + body + """
}
$result = alt_api_merge_events(new WP_REST_Request());
echo json_encode([$result, $added, $deleted]);
"""
        result, added, deleted = json.loads(subprocess.check_output(["php", "-r", script]))
        self.assertEqual(result["rejected"], [188754, 188479])
        self.assertEqual(added, [42])
        self.assertEqual(deleted, [42])
        self.assertEqual(result["merged_rows"], [42])
        self.assertEqual(result["net_jobs_removed"], 100)
