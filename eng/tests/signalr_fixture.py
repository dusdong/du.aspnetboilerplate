"""为隔离的既存登记演练提供匿名归档、还原图及探针进程替身。"""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import existing_106 as existing
import publish_106_stable as stable
import signalr_delivery as delivery
import test_existing_106 as fixture
from existing_106_proof import KNOWN, digest
from verify import sha256


def simulated_probe(work, env, log, args):
    log.write_text("offline")
    step = next(k for k, command in delivery.STEPS.items() if command == args)
    if step == "sdk":
        log.write_text(delivery.public.tools.SDK)
    if step == "restore":
        out = work / delivery.OUT
        out.mkdir(parents=True)
        cache = Path(env["NUGET_PACKAGES"])
        (work / "obj").mkdir()
        graph, lock, libs, urls = {}, {}, {}, []
        loaded = []
        for package in (delivery.CORE, delivery.HUB, delivery.LOG):
            key = package + "/10.6.0"
            dll = package.removeprefix("Du.") + ".dll"
            leaf = "lib/net10.0/" + dll
            raw = b"offline"
            (out / dll).write_bytes(raw)
            archive = cache / key.lower() / (package.lower() + ".10.6.0.nupkg")
            archive.parent.mkdir(parents=True)
            with ZipFile(archive, "w") as z:
                z.writestr(leaf, raw)
            urls.append("OK https://api.nuget.org/v3-flatcontainer/" + key.lower() + "/" + archive.name)
            graph[key] = dict(type="package", dependencies={delivery.CORE: "[10.6.0]"},
                              compile={leaf: {}}, runtime={leaf: {}})
            lock[package] = dict(type="Transitive" if package == delivery.CORE else "Direct",
                                 requested="[10.6.0, 10.6.0]", resolved="10.6.0", contentHash="test")
            libs[key] = dict(sha512="test")
        log.write_text("\n".join(urls))
        restore = dict(sources={delivery.SOURCE: {}}, configFilePaths=[str(work / "NuGet.Config")],
                       packagesPath=str(cache), frameworks={"net10.0": dict(projectReferences={})})
        asset = dict(project=dict(restore=restore), targets={"net10.0": graph}, libraries=libs)
        (work / "obj/project.assets.json").write_bytes(stable.encoded(asset))
        (work / "packages.lock.json").write_bytes(stable.encoded(dict(dependencies={"net10.0": lock})))
        (out / "Probe.deps.json").write_bytes(stable.encoded(dict(runtimeTarget=dict(name="test"), targets=dict(test=graph))))
        (out / "Probe.dll").write_bytes(b"offline")
        (out / "probe.log").write_text("INFO probe\n")
        for path in out.glob("*.dll"):
            loaded.append(dict(standard=True, name=path.stem, path=str(path), sha256=sha256(path)))
        runtime = dict(completed=1, lines=["INFO probe"], connections=["a", "b"], loaded=loaded)
        (work / "runtime.json").write_bytes(stable.encoded(runtime))
    return dict(command=["dotnet", *args], startedAt=fixture.timestamp(), finishedAt=fixture.timestamp(),
                logSha256=sha256(log), exitCode=0)


class SignalCase:
    def __init__(self, case):
        self.case = case
        case.enterContext(patch.dict(os.environ, PATH=os.defpath))
        case.prepare_links(register=False)
        self.public = {}
        self.main = None
        index = stable.load(stable.INDEX)
        for name in (delivery.HUB, delivery.CORE, delivery.LOG):
            index["packages"][name]["dll"]["sha256"] = digest(b"offline")

        def load(path, *args):
            return index if path == stable.INDEX else stable.load(path, *args)

        def capture(book, args, binding, root):
            if book is not None:
                return fixture.sample_capture(book, args, binding, root)
            root.mkdir()
            record = dict(binding=binding, startedAt=fixture.timestamp(), finishedAt=fixture.timestamp(),
                          draft=None, files=[fixture.original(root, "download")])
            raw = stable.encoded(record)
            (root / "observation.json").write_bytes(raw)
            return raw

        def verify_downloads(*_):
            if self.main is None:
                self.main = sha256(next(self.public[3].glob("probe/cache/du.abp.aspnetcore.signalr/*/*.nupkg")))
            return {delivery.MAIN: dict(downloadSha256=self.main)}

        case.enterContext(patch.object(delivery, "load", load))
        case.enterContext(patch.object(existing.public, "capture", capture))
        case.enterContext(patch.object(existing.public, "verify_downloads", verify_downloads))
        self.steps = case.enterContext(patch.object(existing.public.tools, "execute", side_effect=simulated_probe))
        case.enterContext(patch.object(existing, "ask_recheck", side_effect=AssertionError))

    def command(self, *argv, code=0):
        with redirect_stdout(StringIO()) as output:
            self.case.assertEqual(stable.main(list(map(str, argv))), code, self.case.error.getvalue())
        return output.getvalue()

    def verify(self, n):
        cli = []
        for i, (status, code) in enumerate(KNOWN[n]):
            prefix = str(self.case.root / f"cli-{n}-{i}")
            url = "https://www.nuget.org/api/v2/" + ("package" if n == 3 else "symbolpackage")
            Path(prefix + ".stdout.txt").write_text(
                f"Pushing {self.case.names[n-1]} to '{url}'...\nPUT {url}/\n{status} {url} 5ms\n")
            Path(prefix + ".stderr.txt").touch()
            Path(prefix + ".exit").write_text(str(code))
            cli.append(prefix)
        self.public[n] = self.case.root / f"delivery-{n}"
        reuse = [] if n == 3 else ["--reuse", self.public[3]]
        result = self.command("verify-signalr", "--sequence", n, "--cli", *cli, "--bundle", self.case.bundle,
                              "--output", self.public[n], *reuse)
        self.case.assertEqual(result, self.command("verify-signalr", "--sequence", n, "--replay", self.public[n]))
        return json.loads(result)

    def observe(self, n, code=0):
        self.args = ["--sequence", n, "--work", self.case.work, "--action", "register",
                     "--bundle", self.case.bundle, "--versions", self.case.versions, "--revision", self.case.revision]
        self.root = self.case.root / f"case-{n}"
        self.root.mkdir(exist_ok=True)
        self.proof = self.root / "proof.json"
        self.command("observe-existing", *self.args, "--output", self.root / "first", "--delivery", self.public[n],
                     code=code)

    def plan(self, code=0):
        proof = ["--proof", self.proof, "--proof-sha256", sha256(self.proof)]
        plan = self.root / "plan.json"
        result = self.command("plan-existing", *self.args, *proof, code=code)
        if code:
            return
        plan.write_text(result)
        self.record_args = ["record-existing", *self.args, *proof, "--approval", plan, "--approval-sha256", sha256(plan)]
        self.confirm = dict(schemaVersion=2, planSha256=sha256(plan), operator=json.loads(result)["operator"],
                            exclusiveFrom=fixture.timestamp(-120), checkedThrough=fixture.timestamp(),
                            reviewed="隔离演练本次队列与发布者记录", pending=[], conflicts=[], suspicious=[])
        return json.loads(result)

    def record(self, code=0, **changes):
        check = self.root / "check.json"
        check.write_bytes(stable.encoded(self.confirm | changes))
        self.command(*self.record_args, "--recheck", check, code=code)
