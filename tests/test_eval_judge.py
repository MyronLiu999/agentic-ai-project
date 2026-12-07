import copy
import unittest


class JudgeTests(unittest.TestCase):
    def records(self):
        return [{"run_id": str(n), "task": "fixture", "replies": [f"answer {n}"], "tool_calls": []} for n in range(1, 7)]

    def labels(self):
        from eval.judge import output_digest
        return [{"run_id": str(n), "split": split, "label": label, "reason": "fixture reason",
                 "labeler": "test human", "label_source": "human", "output_sha256": output_digest(self.records()[n-1])}
                for n, split, label in [(1,"examples",True),(2,"tuning",False),(3,"test",True),
                                        (4,"test",True),(5,"test",False),(6,"test",False)]]

    def verdicts(self):
        from eval.judge import output_digest
        return [{"run_id": str(n), "output_sha256": output_digest(self.records()[n-1]), "judge_version": "version-a", "passed": value}
                for n, value in [(3,True),(4,False),(5,False),(6,False)]]

    def test_held_out_rates_use_human_pass_and_fail_denominators(self):
        from eval.judge import validate
        r = validate(self.labels(), self.verdicts(), "version-a", records=self.records())
        self.assertEqual((r["tpr"], r["tnr"], r["test_count"]), (.5, 1.0, 4))
        self.assertTrue(r["usable"])

    def test_near_coin_judge_is_rejected_and_single_class_is_not_validation(self):
        from eval.judge import validate
        verdicts = self.verdicts(); verdicts[-1]["passed"] = True
        self.assertFalse(validate(self.labels(), verdicts, "version-a", records=self.records())["usable"])
        labels = self.labels()
        for row in labels:
            if row["split"] == "test": row["label"] = True
        with self.assertRaises(ValueError): validate(labels, self.verdicts(), "version-a", records=self.records())

    def test_leaked_splits_machine_labels_missing_or_stale_verdicts_are_rejected(self):
        from eval.judge import validate
        labels = self.labels(); labels[2]["output_sha256"] = labels[0]["output_sha256"]
        with self.assertRaises(ValueError): validate(labels, self.verdicts(), "version-a", records=self.records())
        labels = self.labels(); labels[0]["label_source"] = "model"
        with self.assertRaises(ValueError): validate(labels, self.verdicts(), "version-a", records=self.records())
        for key, value in [("judge_version", "changed"), ("output_sha256", "different")]:
            verdicts = self.verdicts(); verdicts[0][key] = value
            with self.assertRaises(ValueError): validate(self.labels(), verdicts, "version-a", records=self.records())
        with self.assertRaises(ValueError): validate(self.labels(), self.verdicts()[:-1], "version-a", records=self.records())

    def test_saved_outputs_are_recomputed_not_just_copied_hashes(self):
        from eval.judge import validate
        records = self.records(); records[2]["replies"] = ["changed answer"]
        with self.assertRaises(ValueError): validate(self.labels(), self.verdicts(), "version-a", records=records)

    def test_judge_version_and_output_binding_change_with_their_inputs(self):
        from eval.judge import judge_version, output_digest
        config = {"model": "model-snapshot", "prompt": "one question", "rubric": "fail unsupported promises", "settings": {"temperature": 0}}
        manifest = {"sha256": "a"*64, "task_sha256": {"tasks/fixture.yaml": "b"*64}}
        changed = copy.deepcopy(config); changed["settings"]["temperature"] = .5
        self.assertNotEqual(judge_version(config, manifest), judge_version(changed, manifest))
        new_task = copy.deepcopy(manifest); new_task["task_sha256"]["tasks/fixture.yaml"] = "c"*64
        self.assertNotEqual(judge_version(config, manifest), judge_version(config, new_task))
        self.assertNotEqual(output_digest({"replies": ["yes"]}), output_digest({"replies": ["no"]}))
