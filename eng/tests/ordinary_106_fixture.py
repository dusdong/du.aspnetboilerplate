"""同一隔离账上的普通主符演练。生产进程在每次登记落盘后暂停，父进程独立复核。"""

from collections import Counter
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
try:
    import successor_106_fixture as fixture
    import stable_106_inventory as inventory
    import stable_106_resumed as resumed
    import test_106_workflow as workflow
    from existing_106_proof import digest, utc
    from verify import VerificationError, require, sha256
finally:
    del sys.path[:2]

stable, chain, retry = fixture.stable, fixture.chain, fixture.retry
issuer, preflight, consume = chain.issuer, retry.preflight, chain.consume
put, HEAD = fixture.put, workflow.HEAD
CHECK_OUTPUT, POPEN, RUN = subprocess.check_output, subprocess.Popen, subprocess.run


def stages(root, bundle=None, versions=None):
    """独占空目录。调用者每次拿到的是阶段名、索引摘要、合成历史信任根摘要。"""
    command = [sys.executable, "-ESB", __file__, "--generate", root]
    if bundle or versions:
        command.extend([bundle, versions])
    with subprocess.Popen(command, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        try:
            for line in process.stdout:
                yield tuple(json.loads(line))
                print("next", file=process.stdin, flush=True)
            require(process.wait() == 0, "普通主符演练失败")
        finally:
            process.stdin.close()


@contextmanager
def frozen(root, pin):
    pins = stable.load(root / "fixture.json", pin)
    if "synthetic" not in pins:
        yield
        return
    path = root / "synthetic.json"
    stable.load(path, pins["synthetic"])
    with patch.object(stable, "INDEX", path), patch.object(stable, "INDEX_SHA", pins["synthetic"]):
        yield


def reopen(root, trust, pin):
    with frozen(root, trust), fixture.isolated(root, trust):
        data = resumed.review(root, root / "ordinary.json", pin)
        return data | dict(target="isolated", externalReads=False, externalWrites=False)


class Meter:
    """只在独占子进程观察读取、落盘及复核调用，暂停等待父进程另计。"""

    def __init__(self):
        self.parts = []
        self.begin("history")
        sys.addaudithook(self.audit)

    def begin(self, phase):
        self.phase = phase
        self.start = time.monotonic()
        self.counts = Counter()
        self.files = Counter()
        self.checks = []
        self.digests = Counter()

    def end(self):
        self.parts.append(dict(phase=self.phase, seconds=time.monotonic() - self.start,
                               counts=dict(self.counts), checks=self.checks,
                               repeatedHashes=self.digests.total() - len(self.digests),
                               reads=self.files.total(), repeated=self.files.total() - len(self.files)))

    def audit(self, event, args):
        if event == "open" and not (args[2] & (os.O_WRONLY | os.O_RDWR)):
            self.files[args[0]] += 1
        if event.startswith("socket."):
            raise AssertionError("禁止联网")


class Hosted(unittest.TestCase):
    """替换托管 API、签发响应、可信时钟、NuGet 和消费进程，实际执行发行命令。"""

    def setup(self, root, temp, meter, bundle, versions):
        self.root, self.temp, self.meter = root, temp, meter
        self.work = root / "ledger"
        self.bundle, self.versions = bundle, versions
        self.index = stable.load(root / "successor.json") | dict(schemaVersion=4, readerSha256=resumed.reader_sha())
        self.release = stable.Release()
        book = self.book()
        self.first = book.records[0]["binding"]
        self.labels = book.expected_labels()
        self.git = workflow.Repository(self.first["tagObject"], self.first["tagCommit"])
        self.git.workflow[self.first["workflowCommit"]] = workflow.OLD
        self.git.workflow["5" * 40] = workflow.NEW
        self.user = dict(id=3461709, login=stable.oidc.OWNER)
        self.repo = dict(id=1469580541, owner=self.user, full_name=stable.oidc.REPO,
                         default_branch="main", permissions={"push": True})
        self.workflows = [dict(id=i, path=str(p.relative_to(stable.ROOT)), state="active") for i, p in enumerate(
            sorted((stable.ROOT / ".github/workflows").glob("publish-*.yml")), 1)]
        self.runs, self.jobs, self.logs = [], {}, {}
        self.actions = Counter()
        self.now = utc("2026-01-03T00:00:00Z")
        claims = stable.load(root / "10/issuer.json")
        for role in issuer.ROLES:
            claim = claims[role]
            at = claim["stepStartedAt"]
            line = issuer.PREFIX + json.dumps(claim["event"], separators=(",", ":"))
            self.remember(book.records[9]["binding"], role, int(claim["jobId"]), at, [line])
        self.enterContext(patch.dict(os.environ, dict(GH_TOKEN="offline", GIT_NO_LAZY_FETCH="1",
            GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0", TMPDIR=str(temp), PATH=os.defpath), clear=True))
        for obj, key, value in (
            (stable, "ISSUER_TAG", (self.first["scope"], "v10.6.0", self.git.tag, self.git.target)),
            (stable, "timestamp", lambda: self.now.isoformat()),
            (stable, "github_write", self.write), (stable.oidc, "github", self.github),
            (preflight, "command", self.command), (subprocess, "check_output", self.git_command),
            (subprocess, "run", self.dotnet), (issuer, "exchange", self.exchange),
            (issuer, "now", lambda: self.now), (issuer, "clock", self.clock),
            (issuer, "local_log", self.log), (stable.public, "verify_main", self.main_response),
            (stable.public, "verify_symbols", self.symbol_response),
            (stable.public, "OfficialNuGet", lambda timeout: self)):
            self.enterContext(patch.object(obj, key, value))
        if self.bundle == temp / "bundle":
            self.enterContext(patch.object(preflight, "inventory", self.synthetic))
            self.enterContext(patch.object(inventory, "inventory", self.synthetic))

    def book(self):
        return stable.Ledger(self.release, self.work)

    def synthetic(self, bundle, versions):
        self.assertEqual((bundle, versions), (self.bundle, self.versions))
        return stable.load(stable.INDEX, stable.INDEX_SHA)

    def command(self, *args):
        self.meter.counts["gitSimulated" if args[0] == "git" else "ghSimulated"] += 1
        return workflow.queues.PreflightTests.command(self, *args)

    def git_command(self, cmd, **kwargs):
        if cmd[:2] == ["git", "--no-replace-objects"] and cmd[4] in ("cat-file", "ls-tree", "show"):
            self.meter.counts["git"] += 1
            with patch.object(subprocess, "Popen", POPEN), patch.object(subprocess, "run", RUN):
                return CHECK_OUTPUT(cmd, **kwargs)
        self.meter.counts["gitSimulated"] += 1
        return workflow.EntryTests.git_command(self, cmd, **kwargs)

    def remember(self, binding, role, job_id, at, lines):
        login = role == "login"
        mode = stable.login.MODE if login else stable.MODE
        number = binding["loginRun" if login else "runId"]
        self.binding = binding
        _, jobs, job, _, _ = workflow.jobs.IssuerTests.job(self, role, mode)
        job["id"] = job_id
        for row in jobs["jobs"]:
            row["head_sha"] = binding["workflowCommit"]
            for step in row["steps"]:
                step.update(started_at=at, completed_at=at)
        self.logs[str(job_id)] = "".join(at + " " + line + "\n" for line in lines).encode()
        self.jobs[number] = (binding, login, at, jobs)
        self.runs.append(workflow.queues.PreflightTests.run_row(self, int(number)) | dict(
            head_sha=binding["workflowCommit"], updated_at=at))

    def github(self, endpoint, **kwargs):
        self.meter.counts["apiGET"] += 1
        if endpoint.startswith("actions/runs/"):
            number = endpoint.split("/")[2]
            b, login, at, jobs = self.jobs[number]
            if endpoint.endswith("/jobs"):
                return jobs
            title = stable.oidc.run_title(stable.login.MODE if login else stable.MODE,
                                          "" if login else b["intent"], self.release.batch)
            run = workflow.queues.PreflightTests.run_row(self, int(number))
            actor, repo = self.user, dict(full_name=stable.oidc.REPO)
            return run | dict(event="workflow_dispatch", head_branch="main", head_sha=b["workflowCommit"],
                display_title=title, actor=actor, triggering_actor=actor, repository=repo, head_repository=repo,
                created_at=at, updated_at=at, status="completed" if jobs else "in_progress",
                conclusion="success" if jobs else None)
        if "/runs?branch=" in endpoint:
            return dict(total_count=1, workflow_runs=[self.github("actions/runs/" + self.binding["runId"])])
        if endpoint.startswith("releases/assets/"):
            self.assertEqual(endpoint, "releases/assets/" + self.binding["assetId"])
            kwargs["download"].write_bytes(self.archive.read_bytes())
            return
        if endpoint.startswith("contents/eng/"):
            self.assertIn(endpoint.split("=")[-1], (HEAD, "5" * 40))
            return dict(type="file", sha="7" * 40)
        self.case = self
        return workflow.EntryTests.github(self, endpoint, **kwargs)

    def log(self, job):
        self.meter.counts["logs"] += 1
        return self.logs[job]

    def clock(self):
        self.meter.counts["clock"] += 1
        return self.now

    def write(self, endpoint, method, data):
        if method == "POST":
            self.meter.end()
            self.meter.begin("dispatch" + self.pos)
        self.actions[method] += 1
        self.meter.counts[method] += 1
        row = self.book().records[-1]
        b = row["binding"]
        self.assertEqual(b["sequence"], self.n)
        if method == "POST":
            self.assertEqual(endpoint, stable.hosted.DISPATCH_PATH)
            self.assertEqual(data["inputs"]["intent"], b["intent"])
            self.inputs = data["inputs"]
            number = str(8000 + self.n)
            self.jobs[number] = (b, False, self.at, None)
            return dict(workflow_run_id=number)
        self.assertTrue(row["permitAttempted"])
        self.assertEqual(endpoint, "releases/assets/" + b["assetId"])
        self.assertEqual(data["label"], stable.permit(b))
        self.labels[b["fileName"]] = data["label"]
        return dict(id=b["assetId"], **data)

    def exchange(self):
        self.actions["exchange"] += 1
        return "offline", self.at[:10] + "T01:00:00.0000000Z"

    def dotnet(self, command, **kwargs):
        if command == ["dotnet", "--version"]:
            return SimpleNamespace(returncode=0, stdout=stable.oidc.SDK)
        self.assertEqual(command[:3], ["dotnet", "nuget", "push"])
        self.assertEqual(Path(command[3]).name, self.archive.name)
        self.actions["cli"] += 1
        self.assertEqual("--no-symbols" in command, self.n == 11)
        url = "https://www.nuget.org/api/v2/" + ("package" if self.n == 11 else "symbolpackage")
        self.actions["PUT"] += 1
        return SimpleNamespace(returncode=0, stdout=f"PUT {url}\nCreated {url} 1ms\n")

    def get(self, url):
        self.meter.counts["nuget"] += 1
        url = preflight.fetch.endpoint(url)
        return dict(url=url, effectiveUrl=url, httpStatus=404), None

    def main_response(self, client, dotnet, directory, name, version, main, **kwargs):
        self.meter.counts["nuget"] += 1
        if name == consume.probe.MAIL and self.n == 11 and not self.indexed:
            main.update(fixture.observation(self.binding)["main"])
            raise stable.public.Pending()
        main.update(downloadSha256=("a" if name == consume.probe.CORE else "c") * 64)
        if self.n == 12 and name == consume.probe.MAIL:
            main.update(fixture.observation(self.binding)["main"])
        return directory

    def symbol_response(self, client, dotnet, directory, archive, dll, pdb, symbols):
        self.meter.counts["nuget"] += 1
        if not self.indexed:
            symbols.update(fixture.observation(self.binding)["symbols"])
            raise stable.public.Pending()
        symbols.update(debug=dict(name="Abp.MailKit.pdb"), pdbSha256=pdb,
                       dllSha256=self.release.packages[consume.probe.MAIL]["dll"]["sha256"])

    def invoke(self, entry, *args, code=0):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            actual = entry(list(map(str, args)))
        self.assertEqual(actual, code, err.getvalue() or out.getvalue()[-500:])
        return out.getvalue()

    def pause(self, label):
        self.meter.end()
        book = self.book()
        self.index.update(ledgerSha256=book.ledger_sha,
                          filesSha256=digest(stable.encoded(chain.history._history(book)[0])))
        name = label + str(self.n)
        pin = put(self.root / "ordinary.json", self.index)
        put(self.root / (name + ".json"), self.index)
        put(self.root / "cost.json", self.meter.parts)
        print(json.dumps([name, pin, self.trust]), file=sys.__stdout__, flush=True)
        require(sys.stdin.readline().strip() == "next", "父进程已停止")
        self.meter.begin("after-" + name)

    def observe(self, frame, event, result):
        code = frame.f_code
        if code is stable.Ledger.save.__code__ and event == "return":
            row = frame.f_locals["self"].records[-1]
            if row["status"] == "intent":
                self.actions["register"] += int("runId" not in row["binding"])
                self.pause("permit" if row["permitAttempted"] else
                           "dispatched" if "runId" in row["binding"] else "intent")
        elif code is resumed.prerequisite.__code__:
            if event == "call":
                self.check_start = time.monotonic()
                self.check_counts = self.meter.counts.copy()
                self.check_reads = self.meter.files.total()
            elif event == "return":
                parent = frame.f_back
                while parent.f_code.co_name not in ("_submit", "plan", "candidate", "inspect", "item", "main"):
                    parent = parent.f_back
                self.meter.checks.append(dict(line=parent.f_lineno, entry=parent.f_code.co_name,
                    pin=frame.f_locals["args"].acceptance_sha256, seconds=time.monotonic() - self.check_start,
                    counts=dict(self.meter.counts - self.check_counts), reads=self.meter.files.total() - self.check_reads))
        elif code is sha256.__code__ and event == "call":
            self.meter.counts["sha256"] += 1
            self.meter.digests[frame.f_locals["path"]] += 1

    def run_job(self, role, number, inputs):
        login = role == "login"
        mode = stable.login.MODE if login else stable.MODE
        job = self.temp / number
        job.mkdir()
        put(job / "event.json", dict(inputs=inputs))
        with patch.dict(os.environ, GITHUB_REPOSITORY=stable.oidc.REPO, GITHUB_REF="refs/heads/main",
                GITHUB_RUN_ATTEMPT="1", GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_JOB=mode,
                GITHUB_RUN_ID=number, GITHUB_EVENT_PATH=str(job / "event.json"), RUNNER_TEMP=str(job),
                GITHUB_WORKFLOW_REF=f"{stable.oidc.REPO}/{stable.login.WORKFLOW}@refs/heads/main",
                GITHUB_SHA=HEAD, GITHUB_WORKFLOW_SHA=HEAD), redirect_stdout(StringIO()) as output:
            if not login:
                self.assertEqual(stable.main(["prepare"]), 0)
            self.assertEqual(issuer.hosted(), 0, output.getvalue())
        self.remember(self.binding, role, int(number) * 10, self.at, output.getvalue().splitlines())

    def run_data(self, number):
        b, login, at, jobs = self.jobs[number]
        run = self.github("actions/runs/" + number)
        url = f"https://github.com/{stable.oidc.REPO}/actions/runs/{number}"
        rows = []
        for job in jobs["jobs"]:
            steps = [row | dict(startedAt=at, completedAt=at) for row in job["steps"]]
            rows.append(job | dict(steps=steps, databaseId=job["id"], url=url + "/job/" + str(job["id"])))
        return dict(jobs=rows, status=run["status"], conclusion=run["conclusion"], createdAt=at, updatedAt=at,
                    headSha=b["workflowCommit"], event="workflow_dispatch", headBranch="main", attempt=1,
                    displayTitle=run["display_title"], url=url)

    def report(self, spec):
        folder, symbol = self.folder, self.n == 12
        evidence, remote, files = fixture.component.HandoffTests.public_files(folder, consume.probe.MAIL, symbol)
        spec.public = evidence
        spec.public_sha256 = put(evidence / "observation.json", dict(files=files, draft=None,
            binding=retry.report.target(self.release, self.binding)))
        spec.remote = remote
        spec.remote_sha256 = sha256(remote) if remote else None
        spec.sources_root = remote.parent if remote else None
        spec.work = self.work
        spec.ledger_sha256 = sha256(self.work / "ledger.json")
        (folder / "snapshot.json").write_bytes((self.work / "ledger.json").read_bytes())
        spec.command = "report"
        report = retry.report.execute(spec)
        self.assertEqual(report["upload"]["targetRequests"], 1)
        self.assertEqual(report["upload"]["cliStarts"], 1)
        entry = dict(report=self.pos, missingDisposition=None, closeSha256=None,
                     reportSha256=put(folder / "report.json", report))
        if not symbol:
            target = self.root / "retry-11"
            args = SimpleNamespace(main=folder, main_sha256=entry["reportSha256"], command="run",
                                   external=None, output=target)

            def simulate(work, name, manifest, archives, evidence, bundle, external):
                work.mkdir()
                return put(work / "receipt.json", consume.probe.inspect(work, name, archives, evidence))

            with patch.object(consume.probe, "run", simulate):
                receipt = consume.consumption(args, consume.probe.MAIL, report)
            entry.update(consumption=target.name, consumptionSha256=receipt["receiptSha256"])
        self.index["items"][self.pos] = entry
        self.pause("verified")
        if self.n == 11:
            current = self.book()
            request = self.root / "ordinary.json"
            args = SimpleNamespace(work=self.work, sequence=12, login_run=None, acceptance=request,
                                   acceptance_sha256=sha256(request), evidence_root=self.root,
                                   ledger_sha256=current.ledger_sha, pair_ledger_sha256=current.pair.ledger_sha)
            with self.assertRaisesRegex(VerificationError, "未关"):
                preflight.candidate(args, {})
        return entry

    def close(self, entry, plan, spec):
        folder = self.folder
        spec.command = "issuer"
        with self.assertRaises(issuer.TermPending) as waiting:
            retry.report.execute(spec)
        self.meter.counts["expiryWait"] += 1
        self.meter.counts["virtualWaitSeconds"] = (waiting.exception.until - self.now).total_seconds()
        self.now = waiting.exception.until
        pin = put(folder / "issuer.json", retry.report.execute(spec))
        (folder / "scope.txt").write_text("已核本件范围")
        entry["closeSha256"] = put(folder / "close.json", dict(intent=self.binding["intent"],
            reportSha256=entry["reportSha256"], consumptionSha256=self.index["items"]["11"]["consumptionSha256"],
            approvalSha256=sha256(plan), authorized=True, outsideWrites=0, historyUnchanged=True,
            applicable=True, scopeSha256=sha256(folder / "scope.txt"), issuerSha256=pin, rule=issuer.RULE))
        book = self.book()
        rows = {}
        if self.n == 12:
            main = self.index["items"]["11"]
            first = stable.load(self.root / "11/report.json", main["reportSha256"])
            args = SimpleNamespace(main=self.root / "11", main_sha256=main["reportSha256"], command="replay",
                receipt=self.root / main["consumption"], receipt_sha256=main["consumptionSha256"])
            rows["11"] = dict(consumption=consume.consumption(args, consume.probe.MAIL, first))
        fact = chain.successor(book, self.n, self.index["items"], self.root, rows, live=True)
        entries = {self.pos: entry}
        if self.n == 12:
            entries["11"] = {key: main[key] for key in ("report", "reportSha256")}
        name = "check-" + self.pos + ".json"
        check = dict(fact=fact, entries=entries, ledgerSha256=book.ledger_sha, verifiedPrefix=self.n,
                     pairLedgerSha256=book.pair.ledger_sha, actionsAllowed=False)
        self.index["closures"][self.pos] = dict(reference=name, sha256=put(self.root / name, check))
        self.assertEqual(self.actions, Counter(exchange=2, POST=1, PATCH=1, register=1, cli=1, PUT=1))
        put(self.root / ("actions-" + self.pos + ".json"), dict(self.actions))
        self.pause("closed")
        # 独立进程已核过历史关闭。原进程另核当次签发来源和复核时钟。
        path = self.root / "ordinary.json"
        result = json.loads(self.invoke(chain.gate.main, "--work", self.work, "--acceptance", path,
            "--acceptance-sha256", sha256(path), "--evidence-root", self.root,
            "--ledger-sha256", book.ledger_sha, "--pair-ledger-sha256", book.pair.ledger_sha, "--verify-issuer"))
        self.assertTrue(result["complete"])
        self.assertIsNone(result["reviewCandidate"])
        self.assertFalse(result["actionsAllowed"])
        self.assertEqual(result["firstBlock"]["sequence"], self.n + 1)
        self.assertEqual(result["items"][self.pos]["close"]["status"], "verified")
        self.meter.end()
        put(self.root / ("confirmed-" + self.pos + ".json"), result)
        put(self.root / "cost.json", self.meter.parts)

    def item(self, n):
        self.n, self.pos = n, str(n)
        self.actions.clear()
        self.meter.begin("prepare" + self.pos)
        self.at = f"2026-01-0{n - 8}T00:00:00Z"
        self.now = utc(self.at)
        self.indexed = False
        self.folder = self.root / self.pos
        self.folder.mkdir()
        item = list(self.release.items.values())[n - 1]
        self.archive = self.bundle / item["path"]
        login = str(7000 + n)
        self.binding = self.release.approval(dict(workflowCommit=HEAD, tagObject=self.git.tag, tagCommit=self.git.target,
            fileName=self.archive.name, loginRun=login, draftId="200", assetId=str(300 + n)))
        path = self.root / ("closed" + str(n - 1) + ".json")
        inputs = ["--work", self.work, "--acceptance", path, "--acceptance-sha256", sha256(path),
            "--evidence-root", self.root, "--ledger-sha256", self.index["ledgerSha256"],
            "--pair-ledger-sha256", self.index["pairLedgerSha256"]]
        materials = ["--bundle", self.bundle, "--versions", self.versions]
        options = [*inputs, *materials, "--sequence", n, "--workflow-commit", HEAD]
        before = self.temp / ("before" + self.pos)
        after = self.temp / ("after" + self.pos)
        self.invoke(preflight.main, *options, "--output", before)
        self.run_job("login", login, dict(mode=stable.login.MODE, workflow_commit=HEAD, archive=self.archive.name))
        report = before / "report.json"
        self.invoke(preflight.main, *options, "--output", after, "--before", report, "--before-sha256", sha256(report),
                    "--login-run", login)
        planned = self.invoke(stable.main, "plan", *inputs, "--tag-commit", self.git.target, "--tag-object", self.git.tag,
            "--workflow-commit", HEAD, "--login-run", login, "--archive", self.archive.name,
            "--draft-id", "200", "--asset-id", str(300 + n))
        self.assertEqual(planned, (after / "approval.json").read_text())
        plan = self.folder / "approval.json"
        plan.write_text(planned)
        self.index["attempts"][self.pos] = self.pos
        submit = ["submit", *inputs, *materials, "--approval", plan, "--approval-sha256", sha256(plan)]
        self.invoke(stable.main, *submit)
        self.meter.end()
        self.meter.begin("runner" + self.pos)
        previous = self.actions.copy()
        self.invoke(stable.main, *submit, code=1)
        self.assertEqual(previous, self.actions)
        self.meter.counts["reentry"] += 1
        self.binding = self.book().records[-1]["binding"]
        self.run_job("upload", self.binding["runId"], self.inputs)
        spec = SimpleNamespace(command="cli")
        for field, data in (("binding", self.binding), ("login", self.run_data(login)),
                            ("run", self.run_data(self.binding["runId"]))):
            path = self.folder / (field + ".json")
            setattr(spec, field, path)
            setattr(spec, field + "_sha256", put(path, data))
        spec.cli = self.folder / "cli.txt"
        spec.cli.write_bytes(retry.report.execute(spec))
        spec.cli_sha256 = sha256(spec.cli)
        self.invoke(stable.main, "reconcile", "--work", self.work, "--archive", self.archive.name, code=2)
        self.pause("accepted")
        previous = self.actions.copy()
        self.invoke(stable.main, *submit, code=1)
        self.assertEqual(previous, self.actions)
        self.meter.counts["reentry"] += 1
        self.indexed = True
        self.meter.counts["indexWait"] += 1
        self.invoke(retry.verify.main, "wait", "--work", self.work, "--ledger-sha256", self.index["ledgerSha256"],
            "--binding", spec.binding, "--binding-sha256", spec.binding_sha256, "--seconds", 60, "--rounds", 1)
        entry = self.report(spec)
        self.close(entry, plan, spec)


def generate(root, *materials):
    require(root.is_absolute() and root.resolve() == root and not any(root.iterdir()), "须指定空目录")
    meter = Meter()
    with ExitStack() as stack:
        temp = Path(stack.enter_context(TemporaryDirectory(dir=root.parent))).resolve()
        if materials:
            bundle, versions = materials
        else:
            index = stable.load(stable.INDEX, stable.INDEX_SHA)
            bundle, versions = temp / "bundle", temp / "versions.json"
            for item in index["archives"][10:12]:
                path = bundle / item["path"]
                path.parent.mkdir(parents=True)
                path.write_bytes(b"x" * item["bytes"])
                item["sha256"] = sha256(path)
            put(versions, {})
            synthetic = put(temp / "synthetic.json", index)
            stack.enter_context(patch.object(stable, "INDEX", temp / "synthetic.json"))
            stack.enter_context(patch.object(stable, "INDEX_SHA", synthetic))
        for name, pin, trust in fixture.stages(root, through=10):
            pass
        require(name == "closed10", "起点必须是已关十行")
        if not materials:
            put(root / "synthetic.json", index)
            trust = put(root / "fixture.json", stable.load(root / "fixture.json", trust) | dict(synthetic=synthetic))
        stack.enter_context(fixture.isolated(root, trust, ordinary=True))
        host = Hosted()
        stack.callback(host.doCleanups)
        host.trust = trust
        host.setup(root, temp, meter, bundle, versions)
        host.n = 10
        host.pause("closed")
        # 仅跟踪目标代码，不替换被测方法。子进程退出时一并卸载。
        monitor = sys.monitoring
        tool = monitor.PROFILER_ID
        monitor.use_tool_id(tool, "ordinary-106")
        start, stop = monitor.events.PY_START, monitor.events.PY_RETURN
        monitor.register_callback(tool, start, lambda *args: host.observe(sys._getframe(1), "call", None))
        monitor.register_callback(tool, stop, lambda *args: host.observe(sys._getframe(1), "return", None))
        for method, events in ((stable.Ledger.save, stop), (resumed.prerequisite, start | stop), (sha256, start)):
            monitor.set_local_events(tool, method.__code__, events)
        for n in (11, 12):
            host.item(n)


if __name__ == "__main__":
    if sys.argv[1] == "--generate":
        generate(*map(Path, sys.argv[2:]))
    else:
        try:
            print(stable.encoded(reopen(Path(sys.argv[1]), *sys.argv[2:])).decode(), end="")
        except consume.ERRORS as error:
            print("普通复核停止", type(error).__name__, file=sys.stderr)
            sys.exit(1)
