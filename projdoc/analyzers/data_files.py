"""Analyzer file non-kode: XML, JSON, Gradle, TOML, SQL, Markdown, requirements.txt."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from ..i18n import t
from ..models import FileInfo
from ..parsing.scanning import match_close, split_top
from ..utils import squash


def analyze_xml(text: str, fi: FileInfo, opts):
    name = Path(fi.path).name
    if name == "AndroidManifest.xml":
        pk = re.search(r'package="([^"]+)"', text)
        perms = re.findall(r'<uses-permission[^>]+android:name="([^"]+)"', text)
        comps = {k: re.findall(rf'<{k}[^>]+android:name="([^"]+)"', text)
                 for k in ("activity", "service", "receiver", "provider")}
        metas = re.findall(r'<meta-data[^>]+android:name="([^"]+)"', text)
        fi.desc_auto = "Manifest Android" + (f" ({pk.group(1)})" if pk else "")
        if perms:
            fi.extras.append(t("an.perm") + ", ".join(p.replace("android.permission.", "") for p in perms))
        for k, v in comps.items():
            if v:
                fi.extras.append(f"{k}: " + ", ".join(v))
        if metas:
            fi.extras.append("meta-data: " + ", ".join(metas))
        if "usesCleartextTraffic=\"true\"" in text:
            fi.extras.append("usesCleartextTraffic=true")
        return
    if name.endswith((".csproj", ".fsproj", ".vbproj")):
        tf = re.findall(r"<TargetFrameworks?>([^<]+)</TargetFrameworks?>", text)
        ot = re.search(r"<OutputType>([^<]+)</OutputType>", text)
        sdk = re.search(r'<Project[^>]+Sdk="([^"]+)"', text)
        fi.desc_auto = ".NET project" + (f" ({sdk.group(1)})" if sdk else "")
        info = ", ".join(x for x in (f"target={tf[0].strip()}" if tf else "", f"output={ot.group(1).strip()}" if ot else "") if x)
        if info:
            fi.extras.append(info)
        pk = re.findall(r'<PackageReference[^>]+Include="([^"]+)"(?:[^>]*Version="([^"]+)")?', text)
        if pk:
            fi.deps["PackageReference"] = [f"{a} {b}".strip() for a, b in pk]
        pr = re.findall(r'<ProjectReference[^>]+Include="([^"]+)"', text)
        if pr:
            fi.deps["ProjectReference"] = pr
        return
    if name == "strings.xml":
        n = len(re.findall(r"<string\s", text))
        fi.desc_auto = t("an.strings", n=n)
        return
    root = re.search(r"<([A-Za-z][\w.:\-]*)", re.sub(r"<\?xml[^>]*\?>|<!--.*?-->", "", text, flags=re.S))
    if root:
        fi.desc_auto = f"XML <{root.group(1)}>"


def analyze_json(text: str, fi: FileInfo, opts):
    name = Path(fi.path).name
    try:
        data = json.loads(text)
    except Exception:
        return
    if name == "package.json" and isinstance(data, dict):
        fi.desc_auto = f"Node package {data.get('name', '')} {data.get('version', '')}".strip()
        for k in ("main", "type"):
            if data.get(k):
                fi.extras.append(f"{k}: {data[k]}")
        if data.get("scripts"):
            fi.extras.append("scripts: " + ", ".join(f"{k}" for k in data["scripts"]))
        for k in ("dependencies", "devDependencies"):
            if data.get(k):
                fi.deps[k] = list(data[k].keys())
        return
    if name == "composer.json" and isinstance(data, dict):
        fi.desc_auto = f"Composer {data.get('name', '')}".strip()
        if data.get("require"):
            fi.deps["require"] = list(data["require"].keys())
        return
    if fi.is_test:
        return
    if isinstance(data, dict):
        keys = list(data.keys())
        fi.desc_auto = "JSON object: " + ", ".join(map(str, keys[:12])) + ("…" if len(keys) > 12 else "")
    elif isinstance(data, list):
        first = data[0] if data else None
        if isinstance(first, dict):
            fi.desc_auto = f"JSON array[{len(data)}] of {{" + ", ".join(list(first.keys())[:10]) + "}"
        else:
            fi.desc_auto = f"JSON array[{len(data)}]"


def analyze_gradle(text: str, fi: FileInfo, opts):
    props = []
    for key in ("namespace", "applicationId", "compileSdk", "minSdk", "targetSdk", "versionName", "versionCode",
                "jvmTarget"):
        mt = re.search(rf"\b{key}\s*[=\s(]\s*\"?([\w.\-]+)\"?", text)
        if mt:
            props.append(f"{key}={mt.group(1)}")
    if props:
        fi.extras.append(", ".join(props))
    plugins = re.findall(r"id\(\s*\"([^\"]+)\"\s*\)|id\s+['\"]([^'\"]+)['\"]|alias\(\s*(libs\.plugins\.[\w.]+)\s*\)", text)
    plugins = [a or b or c for a, b, c in plugins]
    plugins += [f"kotlin({a})" for a in re.findall(r"kotlin\(\s*\"([^\"]+)\"\s*\)", text)]
    if plugins:
        fi.extras.append("Plugin: " + ", ".join(dict.fromkeys(plugins)))
    block = "root"
    deps = defaultdict(list)
    for line in text.split("\n"):
        bm = re.match(r"^\s*(\w+(?:Main|Test|AndroidTest|HostTest))\s*(?:\.dependencies)?\s*\{", line) or \
            re.match(r"^\s*val\s+(\w+)\s+by\s+getting", line)
        if bm:
            block = bm.group(1)
        dm = re.match(r"^\s*(\w*[Ii]mplementation|api|ksp\w*|kapt|compileOnly|runtimeOnly|annotationProcessor)\s*\(?\s*(.+?)\s*\)?\s*$", line)
        if dm and not dm.group(2).startswith(("{", "=")):
            dep = dm.group(2).strip().strip('"')
            deps[block].append(f"{dm.group(1)}:{dep}")
    for blk, lst in deps.items():
        fi.deps[blk] = lst
    fi.desc_auto = t("an.gradle")


def _toml_sections(text: str):
    """Pecah TOML menjadi {nama_seksi: [baris]} (cukup untuk membaca dependensi)."""
    secs, cur = {"": []}, ""
    for line in text.split("\n"):
        h = re.match(r"^\s*\[\[?([^\]]+)\]\]?\s*$", line)
        if h:
            cur = h.group(1).strip()
            secs.setdefault(cur, [])
        else:
            secs[cur].append(line)
    return secs


def _analyze_cargo(text: str, fi: FileInfo):
    secs = _toml_sections(text)
    pk = secs.get("package", [])
    nm = re.search(r'^\s*name\s*=\s*"([^"]+)"', "\n".join(pk), re.M)
    ver = re.search(r'^\s*version\s*=\s*"([^"]+)"', "\n".join(pk), re.M)
    ed = re.search(r'^\s*edition\s*=\s*"([^"]+)"', "\n".join(pk), re.M)
    fi.desc_auto = "Cargo " + ((nm.group(1) + " " + (ver.group(1) if ver else "")).strip() if nm else "workspace")
    if ed:
        fi.extras.append(f"edition={ed.group(1)}")
    for sec in ("dependencies", "dev-dependencies", "build-dependencies", "workspace.dependencies"):
        names = [x.group(1) for l in secs.get(sec, []) for x in [re.match(r"^\s*([A-Za-z0-9_\-]+)\s*=", l)] if x]
        names += [k.split(".", 1)[1] for k in secs if k.startswith(sec + ".")]
        if names:
            fi.deps[sec] = names
    mem = re.search(r"members\s*=\s*\[([^\]]*)\]", "\n".join(secs.get("workspace", [])), re.S)
    if mem:
        fi.extras.append("workspace: " + ", ".join(re.findall(r'"([^"]+)"', mem.group(1))))
    for b in [k for k in secs if k in ("bin", "lib")]:
        n = re.search(r'name\s*=\s*"([^"]+)"', "\n".join(secs[b]))
        if n:
            fi.extras.append(f"{b}: {n.group(1)}")


def _analyze_pyproject(text: str, fi: FileInfo):
    secs = _toml_sections(text)
    proj = "\n".join(secs.get("project", []))
    nm = re.search(r'^\s*name\s*=\s*"([^"]+)"', proj, re.M) or \
        re.search(r'^\s*name\s*=\s*"([^"]+)"', "\n".join(secs.get("tool.poetry", [])), re.M)
    fi.desc_auto = t("an.pyconf") + (f" ({nm.group(1)})" if nm else "")
    dm = re.search(r"^\s*dependencies\s*=\s*\[(.*?)\]", proj, re.M | re.S)
    if dm:
        fi.deps["dependencies"] = [re.split(r"[=<>~! ;\[]", x)[0] for x in re.findall(r'"([^"]+)"', dm.group(1))]
    for sec in secs:
        if sec == "tool.poetry.dependencies" or (sec.startswith("tool.poetry.") and sec.endswith("dependencies")):
            names = [x.group(1) for l in secs[sec] for x in [re.match(r"^\s*([A-Za-z0-9_.\-]+)\s*=", l)] if x and x.group(1) != "python"]
            if names:
                fi.deps[sec.replace("tool.poetry.", "poetry.")] = names
    sc = [x.group(1) for l in secs.get("project.scripts", []) for x in [re.match(r"^\s*([\w.\-]+)\s*=", l)] if x]
    if sc:
        fi.extras.append("scripts: " + ", ".join(sc))


def analyze_toml(text: str, fi: FileInfo, opts):
    name = Path(fi.path).name
    if name == "Cargo.toml":
        return _analyze_cargo(text, fi)
    if name == "pyproject.toml":
        return _analyze_pyproject(text, fi)
    if Path(fi.path).name == "libs.versions.toml":
        libs = re.findall(r"(?m)^([\w\-]+)\s*=\s*\{[^}\n]*module\s*=\s*\"([^\"]+)\"", text)
        libs += [(a, f"{g}:{n}") for a, g, n in
                 re.findall(r"(?m)^([\w\-]+)\s*=\s*\{[^}\n]*group\s*=\s*\"([^\"]+)\"[^}\n]*name\s*=\s*\"([^\"]+)\"", text)]
        fi.desc_auto = f"Version catalog ({len(libs)} library)"
        if libs:
            fi.deps["libs.versions.toml"] = [f"{a} → {b}" for a, b in libs]


def analyze_sql(text: str, fi: FileInfo, opts):
    tabs = []
    for mt in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(\w+)[`\"\]]?\s*\(", text, re.I):
        op = mt.end() - 1
        cl = match_close(text, op, "(", ")")
        cols = []
        for (s, e) in split_top(text, op + 1, cl if cl > 0 else len(text)):
            first = squash(text[s:e]).split(" ")[0].strip("`\"[]")
            if first and first.upper() not in ("PRIMARY", "KEY", "UNIQUE", "CONSTRAINT", "FOREIGN", "INDEX", "CHECK"):
                cols.append(first)
        tabs.append(f"{mt.group(1)}({', '.join(cols[:14])}{'…' if len(cols) > 14 else ''})")
    if tabs:
        fi.desc_auto = t("an.sql", n=len(tabs))
        fi.extras += [f"TABLE {t}" for t in tabs[:25]]


def analyze_md(text: str, fi: FileInfo, opts):
    mt = re.search(r"(?m)^#\s+(.+)$", text)
    if mt:
        fi.desc_auto = squash(mt.group(1))


def analyze_requirements(text: str, fi: FileInfo):
    pk = [re.split(r"[=<>~! ;\[]", l.strip())[0] for l in text.split("\n") if l.strip() and not l.startswith("#")]
    if pk:
        fi.deps["requirements"] = pk
    fi.desc_auto = t("an.pydeps", n=len(pk))


# --------------------------------------------------------------------------- #
# YAML, Dockerfile, Makefile, go.mod, Gemfile/Podfile
# --------------------------------------------------------------------------- #
def _block(lines, start_idx, indent):
    """Baris-baris anak (indentasi > indent) setelah baris ke-start_idx."""
    out = []
    for l in lines[start_idx + 1:]:
        if not l.strip() or l.lstrip().startswith("#"):
            out.append(l)
            continue
        if len(l) - len(l.lstrip()) <= indent:
            break
        out.append(l)
    return out


def _top_keys(lines):
    return [l.split(":", 1)[0] for l in lines if re.match(r"^[A-Za-z_][\w.\-]*\s*:", l)]


def analyze_yaml(text: str, fi: FileInfo, opts):
    name = Path(fi.path).name
    lines = text.split("\n")
    top = _top_keys(lines)
    if re.match(r"^(docker-)?compose([.\-].+)?\.ya?ml$", name) or ("services" in top and "version" in top + ["services"]):
        i = next((k for k, l in enumerate(lines) if re.match(r"^services\s*:", l)), None)
        if i is not None:
            blk = _block(lines, i, 0)
            svc_ind = min((len(l) - len(l.lstrip()) for l in blk if l.strip() and not l.lstrip().startswith("#")), default=2)
            cur, services = None, {}
            for l in blk:
                mt = re.match(r"^\s{%d}([\w.\-]+)\s*:\s*$" % svc_ind, l)
                if mt:
                    cur = mt.group(1)
                    services[cur] = []
                elif cur:
                    services[cur].append(l)
            fi.desc_auto = f"Docker Compose ({len(services)} service)"
            for sv, body in list(services.items())[:20]:
                t = "\n".join(body)
                img = re.search(r"^\s+image\s*:\s*(\S+)", t, re.M)
                bld = re.search(r"^\s+build\s*:\s*(\S+)?", t, re.M)
                ports = re.findall(r"^\s+-\s*[\"']?(\d[\d.:\-/a-z]*)[\"']?\s*$", t[t.find("ports:"):] if "ports:" in t else "", re.M)
                fi.extras.append(f"service {sv}: " + ", ".join(x for x in (
                    f"image={img.group(1)}" if img else "", f"build={bld.group(1) or '.'}" if bld else "",
                    ("ports=" + "/".join(ports[:4])) if ports else "") if x))
            return
    if ".github/workflows/" in fi.path.replace("\\", "/") or ("jobs" in top and ("on" in top or "true" in top)):
        n = re.search(r"^name\s*:\s*(.+)$", text, re.M)
        fi.desc_auto = "GitHub Actions" + (f": {squash(n.group(1)).strip(chr(34) + chr(39))}" if n else "")
        i = next((k for k, l in enumerate(lines) if re.match(r"^jobs\s*:", l)), None)
        if i is not None:
            blk = _block(lines, i, 0)
            ind = min((len(l) - len(l.lstrip()) for l in blk if l.strip() and not l.lstrip().startswith("#")), default=2)
            jobs = [mt.group(1) for l in blk for mt in [re.match(r"^\s{%d}([\w\-]+)\s*:\s*$" % ind, l)] if mt]
            if jobs:
                fi.extras.append("jobs: " + ", ".join(jobs))
        uses = list(dict.fromkeys(re.findall(r"uses\s*:\s*([^\s#]+)", text)))
        if uses:
            fi.extras.append("actions: " + ", ".join(uses[:10]) + ("…" if len(uses) > 10 else ""))
        trig = re.search(r"^(?:on|\"on\"|true)\s*:\s*(.*)$", text, re.M)
        if trig and trig.group(1).strip():
            fi.extras.append("trigger: " + squash(trig.group(1)))
        return
    if name == "pubspec.yaml":
        nm = re.search(r"^name\s*:\s*(\S+)", text, re.M)
        fi.desc_auto = "Pubspec Dart/Flutter" + (f" ({nm.group(1)})" if nm else "")
        for key in ("dependencies", "dev_dependencies"):
            i = next((k for k, l in enumerate(lines) if re.match(rf"^{key}\s*:", l)), None)
            if i is not None:
                names = [mt.group(1) for l in _block(lines, i, 0) for mt in [re.match(r"^\s{2}([\w.\-]+)\s*:", l)] if mt]
                if names:
                    fi.deps[key] = names
        return
    if re.search(r"^(openapi|swagger)\s*:", text, re.M):
        ver = re.search(r"^(?:openapi|swagger)\s*:\s*[\"']?([\d.]+)", text, re.M)
        fi.desc_auto = f"{t('an.openapi')} {ver.group(1) if ver else ''}".strip()
        i = next((k for k, l in enumerate(lines) if re.match(r"^paths\s*:", l)), None)
        if i is not None:
            blk = _block(lines, i, 0)
            path = None
            eps = []
            for l in blk:
                pm = re.match(r"^\s{2}['\"]?(/[^'\":\s]*)['\"]?\s*:\s*$", l)
                if pm:
                    path = pm.group(1)
                    continue
                vm = re.match(r"^\s{4}(get|post|put|delete|patch|head|options)\s*:\s*$", l)
                if vm and path:
                    eps.append(f"{vm.group(1).upper()} {path}")
            if eps:
                fi.extras.append(f"{len(eps)} endpoint: " + ", ".join(eps[:12]) + ("…" if len(eps) > 12 else ""))
        return
    kinds = re.findall(r"(?m)^kind\s*:\s*(\w+)", text)
    if kinds and re.search(r"(?m)^apiVersion\s*:", text):
        names = re.findall(r"(?m)^  name\s*:\s*(\S+)", text)
        fi.desc_auto = "Kubernetes manifest"
        fi.extras.append("resource: " + ", ".join(f"{k}/{n}" for k, n in zip(kinds, names or [""] * len(kinds))))
        return
    if top:
        fi.desc_auto = "YAML: " + ", ".join(top[:10]) + ("…" if len(top) > 10 else "")


def analyze_dockerfile(text: str, fi: FileInfo, opts):
    stages = re.findall(r"(?im)^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", text)
    fi.desc_auto = "Dockerfile" + (f" (base: {stages[-1][0]})" if stages else "")
    if len(stages) > 1:
        fi.extras.append("stage: " + ", ".join(f"{b or '#' + str(i)}←{a}" for i, (a, b) in enumerate(stages)))
    ports = re.findall(r"(?im)^\s*EXPOSE\s+(.+)$", text)
    if ports:
        fi.extras.append("EXPOSE " + " ".join(squash(p) for p in ports))
    for kw in ("ENTRYPOINT", "CMD"):
        mt = re.search(rf"(?im)^\s*{kw}\s+(.+)$", text)
        if mt:
            fi.extras.append(f"{kw} {squash(mt.group(1))[:90]}")
    envs = re.findall(r"(?im)^\s*(?:ENV|ARG)\s+([A-Za-z_]\w*)", text)
    if envs:
        fi.extras.append("ENV/ARG: " + ", ".join(dict.fromkeys(envs)))
    wd = re.findall(r"(?im)^\s*WORKDIR\s+(\S+)", text)
    if wd:
        fi.extras.append("WORKDIR " + wd[-1])


def analyze_makefile(text: str, fi: FileInfo, opts):
    targets, doc = [], {}
    prev_comment = ""
    for line in text.split("\n"):
        if line.startswith("#"):
            prev_comment = line.lstrip("# ").strip()
            continue
        mt = re.match(r"^([A-Za-z0-9_./\-]+)\s*:(?!=)(?:[^#\n]*?(?:##\s*(.*))?)?$", line)
        if mt and not line.startswith(("\t", ".")):
            targets.append(mt.group(1))
            if mt.group(2) or prev_comment:
                doc[mt.group(1)] = mt.group(2) or prev_comment
        if line.strip():
            prev_comment = "" if not line.startswith("#") else prev_comment
    targets = list(dict.fromkeys(targets))
    fi.desc_auto = t("an.make", n=len(targets))
    if targets:
        fi.extras.append("target: " + ", ".join(f"{t}" + (f" — {squash(doc[t])[:50]}" if t in doc else "") for t in targets[:15])
                         + ("…" if len(targets) > 15 else ""))


def analyze_gomod(text: str, fi: FileInfo, opts):
    mod = re.search(r"(?m)^module\s+(\S+)", text)
    gov = re.search(r"(?m)^go\s+(\S+)", text)
    fi.desc_auto = "Go module" + (f" {mod.group(1)}" if mod else "")
    if gov:
        fi.extras.append(f"go {gov.group(1)}")
    reqs = re.findall(r"(?m)^require\s+([^\s(]\S*)\s+(\S+)", text)
    for blk in re.findall(r"(?ms)^require\s*\((.*?)^\)", text):
        reqs += re.findall(r"(?m)^\s*(\S+)\s+(v\S+)(?!.*// indirect)", blk)
    if reqs:
        fi.deps["require"] = [f"{a} {b}" for a, b in dict.fromkeys(reqs)]


def analyze_gemfile(text: str, fi: FileInfo, opts):
    gems = [a or b for a, b in re.findall(r"(?m)^\s*(?:gem|pod)\s+['\"]([^'\"]+)['\"]|^\s*gem\s+([\w\-]+)", text)]
    fi.desc_auto = t("an.gems", kind="CocoaPods" if Path(fi.path).name == "Podfile" else "Ruby (Bundler)", n=len(gems))
    if gems:
        fi.deps["gems"] = list(dict.fromkeys(gems))
    rv = re.search(r"(?m)^\s*ruby\s+['\"]([^'\"]+)['\"]", text)
    if rv:
        fi.extras.append(f"ruby {rv.group(1)}")
