"""新意向只复用已核原图，按各自版本线制表。"""

from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path]):
    import release_intent as intent
    from release_contract import Blocked, InvalidInput, encode


class IntentTests(unittest.TestCase):
    def setUp(self):
        self.projects = {}
        self.packages = {}
        for name, number, deps in (("Base", "2.3.0", []), ("Mid", "2.3.1", ["Base"]),
                                   ("Other", "3.4.0", []), ("Top", "0.1.0", ["Mid", "Other"])):
            self.projects[name] = dict(releaseLine=number.rsplit(".", 1)[0])
            self.packages[name] = dict(packageId=name, version=number, repository="Repo", project=name,
                                       dependencies=[dict(id=k, range=f"[{self.packages[k]['version']}]") for k in deps])

    def targets(self, requested, versions):
        return intent._targets(self.packages, self.projects, requested, versions)

    def test_leaf_linked_and_empty(self):
        current = {name: row["version"] for name, row in self.packages.items()}
        self.assertEqual(self.targets(["Base"], ["2.3.0"]), (current, set()))
        self.assertEqual(self.targets(["Top"], ["0.1.9"]), (current | dict(Top="0.1.9"), {"Top"}))
        self.assertEqual(self.targets(["Base"], ["0.1.1", "2.3.2"]),
                         (current | dict(Base="2.3.2", Mid="2.3.2", Top="0.1.1"), {"Base", "Mid", "Top"}))

    def test_absent_version_unknown_or_duplicate_requests(self):
        with self.assertRaisesRegex(Blocked, "Top.releaseLine.0.1"):
            self.targets(["Base"], ["2.3.2"])
        for names, numbers in (([], ["2.3.2"]), (["Absent"], ["2.3.2"]), (["Top", "Top"], ["0.1.1"]),
                               (["Top"], ["0.1.1", "0.1.2"]), (["Top"], ["0.1.1", "3.4.1"]),
                               (["Base"], ["2.3"]), (["Top"], ["0.1.1+bad"])):
            with self.subTest(names=names, numbers=numbers), self.assertRaises(InvalidInput):
                self.targets(names, numbers)

    def test_only_project_three_roles_of_confirmed_empty_plan(self):
        baseline = dict(packages=list(self.packages.values()), baselineId="base", manifestSha256="0"*64)
        docs = dict(plan=dict(upload=[]), baseline=baseline, source={}, policy={},
                    topology=dict(schemaVersion=3, projects=self.projects),
                    request=dict(target="isolated", versions={}),
                    scenarios=dict(entries=[dict(id="consumer", framework="net10.0", packages=["Base"])]))
        before = deepcopy(docs)
        inputs = dict(baseline=encode(baseline))
        with patch.object(intent.version, "_confirmed_main", return_value=docs) as checked, \
                patch.object(intent.version.topology, "project_tables", return_value=(baseline, {})) as projection:
            def project():
                return intent.project(inputs, {}, roots={}, requested=["Base"], versions=["2.3.2", "0.1.2"])
            raw = project()
            checked.assert_called_once_with(inputs, {}, {})
            self.assertEqual(raw.keys(), {"scenarios", "request", "versions"})
            self.assertEqual(json.loads(raw["request"]), dict(target="isolated", versions=dict(Base="2.3.2")))
            self.assertEqual(json.loads(raw["scenarios"])["entries"][0]["packages"], ["Base", "Mid", "Top"])
            self.assertEqual(projection.call_args.kwargs["targets"]["Top"], "0.1.2")
            self.assertEqual(before, docs)
            projection.return_value = ({}, {})
            with self.assertRaisesRegex(Blocked, "intent.baseline"):
                project()
            docs["plan"]["upload"] = ["Base"]
            with self.assertRaisesRegex(Blocked, "intent.seed"):
                project()
