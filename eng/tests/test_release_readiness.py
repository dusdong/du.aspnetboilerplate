"""离线样例只使用内存归档及公开索引，不依赖私有目录。"""

from contextlib import redirect_stdout
from copy import deepcopy
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import release_readiness as rr
finally:
    sys.path.pop(0)

SIGNAL = "Du.Abp.AspNetCore.SignalR"
URL = "https://github.com/dusdong/aspnetboilerplate.git"
COMMIT = rr.login.GITLINKS[rr.stable.CLASSIC]
PACKAGE = dict(version="10.6.0", repository=URL, baseCommit=COMMIT,
               dependencies={"Du.Abp": "[10.6.0]"}, dll=dict(path="lib/net10.0/SignalR.dll"))
XML = f"""<package xmlns="urn:test"><metadata>
<id>{SIGNAL}</id><version>10.6.0</version>
<repository type="git" url="{URL}" commit="{COMMIT}"/>
<dependencies><group targetFramework="net10.0">
<dependency id="Du.Abp" version="[10.6.0]" exclude="Build,Analyzers"/>
</group></dependencies></metadata></package>"""


def parse(xml=XML, package=PACKAGE, kind="snupkg"):
    with ZipFile(BytesIO(), "w") as archive:
        archive.writestr(SIGNAL + ".nuspec", xml)
        return rr.read_nuspec(archive, SIGNAL, package, kind)


class MaterialsTests(unittest.TestCase):
    def test_signalr_order_is_not_the_nuspec(self):
        data = json.loads(rr.checked_file(rr.INDEX, "index", rr.INDEX_SHA))
        main, symbols = data["archives"][2:4]
        self.assertEqual(main["dependencies"], PACKAGE["dependencies"])
        self.assertEqual(symbols["dependencies"], {SIGNAL: "[10.6.0]"})
        self.assertEqual(parse(), parse(kind="nupkg"))
        self.assertEqual(parse()["dependencies"]["Du.Abp"]["version"], "[10.6.0]")
        self.assertEqual(parse()["repository"]["commit"], COMMIT)

    def test_empty_group(self):
        xml = XML.replace(XML.splitlines()[4], "")
        self.assertEqual(parse(xml, PACKAGE | {"dependencies": {}})["dependencies"], {})

    def test_ambiguous_identity_or_group(self):
        for original, duplicate in (("</id>", "</id><id>other</id>"),
                                    ("</group>", '</group><dependency id="other"/>')):
            with self.assertRaises(rr.Difference):
                parse(XML.replace(original, duplicate))

    def test_identity_framework_and_asset_changes(self):
        for old, new, field in (
            (SIGNAL, "", "id"), ("<version>10", "<version>11", "version"),
            ("net10.0", "net8.0", "targetFramework"), (XML.splitlines()[2], "", "repository.count"),
            (COMMIT, "0" * 40, "repository.commit"), (URL, "", "repository.url"),
            ("[10.6.0]", "[10.6.1]", "Du.Abp.version"), ("Build,Analyzers", "Build", "Du.Abp.exclude"),
            ("exclude=", 'include="Runtime" exclude=', "Du.Abp.include"),
            (XML.splitlines()[4], XML.splitlines()[4] * 2, "dependency"),
        ):
            with self.subTest(field=field), self.assertRaises(rr.Difference) as failure:
                parse(XML.replace(old, new))
            self.assertEqual(failure.exception.detail["field"], field)

    def test_graph_covers_direct_and_transitive_edges(self):
        graph = {"Du.Abp": "10.6.0", "Du.Base": "1.0.0"}
        packages = {SIGNAL: PACKAGE, "Du.Abp": PACKAGE | {"dependencies": {"Du.Base": "[1.0.0]"}},
                    "Du.Base": dict(version="1.0.0", dependencies={})}
        self.assertEqual(rr.compare_graph(SIGNAL, packages, graph), graph)
        for invalid in (None, {}, {"Du.Abp": "10.6.0"}, graph | {"Du.Abp": "10.6.1"}, graph | {"Du.Base": "1.0.1"}):
            with self.subTest(invalid=invalid), self.assertRaises(rr.Difference):
                rr.compare_graph(SIGNAL, packages, invalid)
        self.assertIsNone(rr.compare_graph(rr.stable.ENGINE, packages, None))

    def test_revision_pair_and_reuse(self):
        name = rr.stable.TELEMETRY
        pair = deepcopy(PACKAGE) | dict(reused=False, nupkg=dict(path="main", sha256="1"),
                              snupkg=dict(path="symbols", sha256="2"))
        parent = {name: pair, rr.stable.ENGINE: {"nupkg": {"sha256": "3"}}, SIGNAL: PACKAGE}
        revision = deepcopy(parent)
        revision[name]["dependencies"][rr.stable.INSTRUMENTATION] = "1.22.0-beta.1"
        revision[name]["nupkg"]["sha256"] = "4"
        revision[name]["snupkg"]["sha256"] = "5"
        rr.check_revision(parent, revision)
        for target, patch_value in ((SIGNAL, {"dll": {"sha256": "x"}}), (rr.stable.ENGINE, {}),
                                    (name, {"dependencies": {}}), (name, {"snupkg": pair["snupkg"]}),
                                    (name, {"nupkg": pair["nupkg"]}), (name, {"baseCommit": "x"})):
            with self.subTest(target=target, change=patch_value), self.assertRaises(rr.Difference):
                rr.check_revision(parent, revision | {target: revision[target] | patch_value if patch_value else {}})

    def test_mismatched_archive_rejected_before_parsing(self):
        with self.assertRaises(rr.Difference) as failure:
            rr.checked_file(rr.INDEX, "归档", "0" * 64)
        self.assertEqual(failure.exception.detail["actual"], rr.INDEX_SHA)

    def test_execution_pointer_drift(self):
        with patch.object(rr, "git", return_value=b"head"), patch.object(
                rr, "gitlinks", return_value=rr.login.GITLINKS), self.assertRaises(rr.Difference) as failure:
            rr.sources({"releaseCommit": "prod"}, {}, {})
        self.assertEqual(failure.exception.detail["subject"], "execution")

    def test_offline_git_restored_on_failure(self):
        with patch.dict(os.environ, {"GIT_ALLOW_PROTOCOL": "local"}):
            with self.assertRaisesRegex(ValueError, "stop"), rr.offline_git():
                self.assertEqual(os.environ["GIT_ALLOW_PROTOCOL"], "")
                self.assertEqual(os.environ["GIT_NO_LAZY_FETCH"], "1")
                raise ValueError("stop")
            self.assertEqual(os.environ["GIT_ALLOW_PROTOCOL"], "local")

    def test_cli_wrong_versions_no_location_leak(self):
        output = StringIO()
        with patch.object(rr.inventory, "inventory") as verify, redirect_stdout(output):
            code = rr.main(["--versions", str(rr.INDEX), "--final", ".", "--revision", "."])
        verify.assert_not_called()
        self.assertEqual(code, 1)
        self.assertNotIn(str(rr.INDEX), output.getvalue())
        report = json.loads(output.getvalue())
        self.assertEqual(report["differences"][0]["subject"], "versions")
        self.assertFalse(report["writeOperations"])
        self.assertFalse(report["materialsVerified"])
