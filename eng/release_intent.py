"""从已核的无变化计划生成同一生产输入的换版意向。最终选件仍由 plan_main 重算。"""

import release_version as version
from release_contract import API_VERSION, encode
from release_mapping import VERSION, match, require, valid
from release_selection import _graph, _order


def _targets(packages, projects, requested, versions):
    valid(isinstance(requested, list) and requested and all(isinstance(n, str) for n in requested)
          and len(set(requested)) == len(requested) and set(requested) <= packages.keys(), "intent.package")
    valid(isinstance(versions, list) and versions, "intent.versions")
    lines = {}
    for number in versions:
        match(number, VERSION, "intent.version")
        line = ".".join(number.split(".")[:2])
        valid(line not in lines, "intent.releaseLine")
        lines[line] = number
    graph = _graph(packages)
    targets, changed, used = {}, set(), set()
    for name in _order(graph):
        old = packages[name]["version"]
        dependencies = graph[name] & changed
        if name in requested or dependencies:
            line = projects[name]["releaseLine"]
            require(line in lines, f"{name}.releaseLine.{line}")
            used.add(line)
            targets[name] = lines[line]
            if targets[name] != old:
                changed.add(name)
        else:
            targets[name] = old
    valid(used == lines.keys(), "intent.unusedVersion")
    return targets, changed


def project(inputs, pins, *, roots, requested, versions):
    """只返回需要替换的三个角色，保留基线、来源、工程、锁、工具和场景断言。"""
    docs = version._confirmed_main(inputs, pins, roots)
    topology, baseline = docs["topology"], docs["baseline"]
    require(topology["schemaVersion"] == 3 and not docs["plan"]["upload"]
            and not docs["request"]["versions"], "intent.seed")
    entries = docs["scenarios"]["entries"]
    require(len(entries) == 1 and entries[0]["id"] == "consumer", "intent.scenarios")
    packages = {r["packageId"]: r for r in baseline["packages"]}
    targets, changed = _targets(packages, topology["projects"], requested, versions)
    previous, table = version.topology.project_tables(
        roots=roots, source=docs["source"], policy=docs["policy"], baseline_id=baseline["baselineId"],
        manifest_sha256=baseline["manifestSha256"], topology=topology, main=True, targets=targets,
        projects={k: (p["repository"], p["project"]) for k, p in packages.items()})
    require(encode(previous) == inputs["baseline"], "intent.baseline")
    request = docs["request"] | dict(versions={n: targets[n] for n in requested})
    consumers = [n for n in packages if n in changed or n in requested]
    scenarios = docs["scenarios"] | dict(entries=[entries[0] | dict(packages=consumers)])
    return dict(request=encode(request), scenarios=encode(scenarios), versions=encode(table))
