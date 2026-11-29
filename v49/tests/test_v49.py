from __future__ import annotations
import copy, json, sys, tempfile, unittest
from pathlib import Path
try:
    import jsonschema
except ImportError:
    jsonschema=None
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import v49  # noqa: E402

class ReleasePlanTests(unittest.TestCase):
    def setUp(self):
        self.plan=json.loads((ROOT/"examples/release-plan.example.json").read_text(encoding="utf-8"))

    def test_example_valid(self): self.assertEqual([],v49.validate_plan(self.plan))
    def test_schema_accepts_example(self):
        if jsonschema is None: self.skipTest("jsonschema is not installed")
        schema=json.loads((ROOT/"schemas/release-plan.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(self.plan,schema)
    def test_candidate_must_increase(self):
        self.plan["release"]["candidate_version"]="1.2.0"
        self.assertTrue(any("newer than" in x for x in v49.validate_plan(self.plan)))
    def test_rejects_bad_semver(self):
        self.plan["release"]["candidate_version"]="v1.3"
        self.assertTrue(any("stable semantic version" in x for x in v49.validate_plan(self.plan)))
    def test_exactly_one_start_place(self):
        self.plan["places"][0]["role"]="start"
        self.assertTrue(any("Exactly one place" in x for x in v49.validate_plan(self.plan)))
    def test_start_place_matches_default(self):
        self.plan["project"]["default_place_key"]="world"
        self.assertTrue(any("role=start" in x for x in v49.validate_plan(self.plan)))
    def test_duplicate_place_id(self):
        self.plan["places"][0]["place_id"]=self.plan["places"][1]["place_id"]
        self.assertTrue(any("Duplicate place_id" in x for x in v49.validate_plan(self.plan)))
    def test_duplicate_place_key(self):
        self.plan["places"][0]["key"]="lobby"
        self.assertTrue(any("Duplicate place key" in x for x in v49.validate_plan(self.plan)))
    def test_unknown_dependency(self):
        self.plan["places"][1]["depends_on"]=["ghost"]
        self.assertTrue(any("unknown place" in x for x in v49.validate_plan(self.plan)))
    def test_dependency_cycle(self):
        self.plan["places"][0]["depends_on"]=["lobby"]
        self.assertTrue(any("dependency cycle" in x for x in v49.validate_plan(self.plan)))
    def test_place_version_must_increase(self):
        self.plan["places"][0]["target_place_version"]=12
        self.assertTrue(any("must exceed previous_place_version" in x for x in v49.validate_plan(self.plan)))
    def test_artifact_digest_must_be_sha256(self):
        self.plan["places"][0]["artifact_sha256"]="bad"
        self.assertTrue(any("SHA-256" in x for x in v49.validate_plan(self.plan)))
    def test_artifact_path_traversal_rejected(self):
        self.plan["places"][0]["artifact_path"]="../private.rbxl"
        self.assertTrue(any("without traversal" in x for x in v49.validate_plan(self.plan)))
    def test_data_reader_supports_old_and_candidate(self):
        self.plan["compatibility"]["data_contracts"][0]["readable_versions"]=[3]
        self.assertTrue(any("must include current_version" in x for x in v49.validate_plan(self.plan)))
    def test_new_schema_not_written_during_rollback_window(self):
        self.plan["compatibility"]["data_contracts"][0]["write_version"]=3
        self.assertTrue(any("write_version must not advance" in x for x in v49.validate_plan(self.plan)))
    def test_forward_only_cannot_claim_rollback_safe(self):
        item=self.plan["compatibility"]["data_contracts"][0]
        item["strategy"]="forward_only"
        self.assertTrue(any("cannot claim rollback_safe" in x for x in v49.validate_plan(self.plan)))
    def test_compatibility_gates_required(self):
        self.plan["compatibility"]["checks"]["old_servers_compatible"]=False
        self.assertTrue(any("old_servers_compatible must be true" in x for x in v49.validate_plan(self.plan)))
    def test_rollout_percentages_increase(self):
        self.plan["rollout"]["stages"][1]["traffic_percent"]=4
        self.assertTrue(any("increase strictly" in x for x in v49.validate_plan(self.plan)))
    def test_final_rollout_stage_is_100(self):
        self.plan["rollout"]["stages"][-1]["traffic_percent"]=90
        self.assertTrue(any("traffic_percent=100" in x for x in v49.validate_plan(self.plan)))
    def test_rollout_requires_minimum_sessions(self):
        self.plan["rollout"]["stages"][0]["min_sessions"]=0
        self.assertTrue(any("min_sessions must be a positive integer" in x for x in v49.validate_plan(self.plan)))
    def test_each_stage_requires_manual_gate(self):
        self.plan["rollout"]["stages"][0]["manual_approval_required"]=False
        self.assertTrue(any("manual_approval_required must be true" in x for x in v49.validate_plan(self.plan)))
    def test_contradictory_rollout_thresholds(self):
        stage=self.plan["rollout"]["stages"][0]
        stage["max_error_rate"]=0.7; stage["min_success_rate"]=0.8
        self.assertTrue(any("contradictory thresholds" in x for x in v49.validate_plan(self.plan)))
    def test_rollback_matches_previous_version(self):
        self.plan["rollback"]["target_version"]="1.1.0"
        self.assertTrue(any("must equal release.previous_version" in x for x in v49.validate_plan(self.plan)))
    def test_rollback_requires_human_approval(self):
        self.plan["rollback"]["human_approval_required"]=False
        self.assertTrue(any("human_approval_required must be true" in x for x in v49.validate_plan(self.plan)))
    def test_credentials_rejected(self):
        self.plan["project"]["api_key"]="not-allowed"
        self.assertTrue(any("must not contain credentials" in x for x in v49.validate_plan(self.plan)))
    def test_every_evidence_type_is_required(self):
        self.plan["evidence"]=[x for x in self.plan["evidence"] if x["kind"]!="studio_smoke"]
        self.assertTrue(any("Missing required evidence kinds" in x for x in v49.validate_plan(self.plan)))
    def test_failed_evidence_blocks_report(self):
        self.plan["evidence"][0]["status"]="failed"
        self.assertEqual("blocked",v49.build_report(self.plan)["status"])
    def test_pending_evidence_awaits_evidence(self):
        report=v49.build_report(self.plan)
        self.assertEqual("awaiting_evidence",report["status"])
        self.assertFalse(report["external_verification"]["publish_operations_completed"])
    def test_passed_declared_evidence_does_not_authenticate_approval(self):
        for item in self.plan["evidence"]: item["status"]="passed"
        self.plan["rollback"]["rehearsal_status"]="passed"
        self.plan["approvals"]["release_owner_approved"]=True
        self.plan["approvals"]["operations_owner_approved"]=True
        report=v49.build_report(self.plan)
        self.assertEqual("ready_for_release_gate_review",report["status"])
        self.assertFalse(report["external_verification"]["human_approvals_authenticated"])
        self.assertFalse(report["external_verification"]["rollback_executed"])
    def test_failed_rollback_rehearsal_blocks(self):
        self.plan["rollback"]["rehearsal_status"]="failed"
        self.assertEqual("blocked",v49.build_report(self.plan)["status"])
    def test_fingerprint_is_deterministic(self):
        reordered=json.loads(json.dumps(self.plan,sort_keys=True))
        self.assertEqual(v49.fingerprint(self.plan),v49.fingerprint(reordered))
    def test_evidence_does_not_change_design_fingerprint(self):
        changed=copy.deepcopy(self.plan); changed["evidence"][0]["status"]="passed"
        self.assertEqual(v49.fingerprint(self.plan),v49.fingerprint(changed))
    def test_design_change_changes_fingerprint(self):
        changed=copy.deepcopy(self.plan); changed["places"][0]["target_place_version"]=14
        self.assertNotEqual(v49.fingerprint(self.plan),v49.fingerprint(changed))
    def test_compare_reports_compatibility_changes(self):
        changed=copy.deepcopy(self.plan); changed["compatibility"]["minimum_server_version"]="1.1.0"
        result=v49.compare_plans(self.plan,changed)
        self.assertEqual("compared",result["status"])
        self.assertIn("compatibility.minimum_server_version",result["changed_fields"])
        self.assertTrue(result["breaking_compatibility_review_required"])
    def test_compare_blocks_invalid_candidate(self):
        changed=copy.deepcopy(self.plan); changed["places"][0]["place_id"]=0
        self.assertEqual("blocked",v49.compare_plans(self.plan,changed)["status"])
    def test_path_guard_blocks_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in ("../x","a/../../x","C:/x","/tmp/x","folder/../x"):
                with self.subTest(value=value), self.assertRaises(ValueError): v49.safe_path(Path(tmp),value)
    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/"bad.json").write_text('{"k":1,"k":2}',encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"Duplicate JSON key"): v49.load_json(root,"bad.json")

if __name__=="__main__": unittest.main()
