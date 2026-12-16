"""Analyzer Kotlin: class/object/fun/const, navigasi Compose, Retrofit, panggilan HTTP."""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from ..config import SECRET_NAME
from ..models import FileInfo, Route
from ..parsing.masking import Src
from ..parsing.nodes import Node, build_parents, nodes_to_decls
from ..parsing.scanning import match_close, render_params, scan_to_body, split_top
from ..parsing.urls import add_api, scan_urls
from ..utils import clip, squash
from ._common import ktor_routes, spring_routes


RE_KT_PKG = re.compile(r"(?m)^\s*package\s+([\w.]+)")
RE_KT_CLASS = re.compile(
    r"(?m)^[ \t]*((?:@[\w.]+(?:\([^()\n]*\))?[ \t]+)*)"
    r"((?:(?:public|private|protected|internal|abstract|open|final|sealed|data|enum|annotation|"
    r"inline|value|inner|expect|actual|companion|fun)[ \t]+)*)(class|interface|object)\b[ \t]*(\w+)?")
RE_KT_FUN = re.compile(
    r"(?m)^[ \t]*((?:@[\w.]+(?:\([^()\n]*\))?[ \t]+)*)"
    r"((?:(?:public|private|protected|internal|abstract|open|final|inline|expect|actual|override|"
    r"suspend|operator|infix|tailrec|external|noinline)[ \t]+)*)"
    r"fun[ \t]+(?:<[^\n]*?>[ \t]+)?(?:([\w.<>?, ]+?)\.)?(\w+|`[^`\n]+`)[ \t]*\(")
RE_KT_CONST = re.compile(
    r"(?m)^[ \t]*((?:(?:private|internal|public)[ \t]+)?)const[ \t]+val[ \t]+(\w+)"
    r"(?:[ \t]*:[ \t]*[\w<>?.]+)?[ \t]*=[ \t]*([^\n]+)")
RE_KT_ALIAS = re.compile(
    r"(?m)^[ \t]*(?:(?:private|internal|public)\s+)?typealias\s+(\w+)(?:<[^>\n]*>)?\s*=\s*([^\n]+)")
RE_KT_PROP = re.compile(
    r"(?m)^[ \t]*((?:(?:public|private|protected|internal|override|lateinit|const|actual|expect|open|final|"
    r"abstract|external)\s+)*)(val|var)\s+([A-Za-z_][\w`]*)")
RE_KT_CTOR = re.compile(
    r"[ \t]*(?:(?:private|internal|protected|public)[ \t]+)?(?:@\w+(?:\([^)]*\))?[ \t]+)*"
    r"(?:constructor[ \t]*)?\(")
RE_KT_NAV = re.compile(
    r"\b(composable|dialog|bottomSheet|navigation)\s*(?:<[^>\n]*>)?\s*\(\s*(?:route\s*=\s*)?\"([^\"\n]+)\"")
RE_KT_NAV_START = re.compile(r"\b(startDestination)\s*=\s*\"([^\"\n]+)\"")
RE_KT_RETROFIT = re.compile(
    r"@(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\(\s*(?:value\s*=\s*)?\"([^\"\n]*)\"")
RE_KT_HTTPCALL = re.compile(
    r"\b(\w*(?:[Cc]lient|[Hh]ttp|[Kk]tor|[Rr]etrofit|[Aa]pi|[Ss]ervice)\w*)\.(get|post|put|delete|patch|head)"
    r"\s*(?:<[^>\n]*>)?\s*\(")
RE_KT_OKHTTP = re.compile(r"\.url\(\s*([^)\n]{1,120})\)")
ROUTE_OWNER = re.compile(r"(Route|Dest|Nav|Screen|Path|Endpoint)", re.I)
ROUTE_VALUE = re.compile(r"[A-Za-z][\w\-]*(?:/(?:\{\w+\}|[\w\-]+))*(?:\?[\w=&{}\-]+)?")
KT_VIS = ("private", "protected", "internal")


def kt_header_tail(m: str, p: int):
    n = len(m)
    j = p
    while j < n and m[j] in " \t\r\n":
        j += 1
    if j < n and m[j] == "{":
        return "", j, j
    if j < n and (m[j] == ":" or m.startswith("where", j)):
        k, depth, st = j + 1, 0, j + 1
        while k < n:
            ch = m[k]
            if ch in "(<[":
                depth += 1
            elif ch in ")>]":
                depth -= 1
            elif ch == "{" and depth <= 0:
                return squash(m[st:k]), k, k
            elif ch == "\n" and depth <= 0:
                t = k + 1
                while t < n and m[t] in " \t\r\n":
                    t += 1
                prev = m[st:k].rstrip()
                if not (prev.endswith(",") or (t < n and m[t] in ",{") or m.startswith("where", t)):
                    return squash(m[st:k]), -1, k
            k += 1
        return squash(m[st:]), -1, n
    return "", -1, p


def kt_enum_entries(m: str, bopen: int, bclose: int):
    seg_end = bclose
    d, k = 0, bopen + 1
    while k < bclose:
        ch = m[k]
        if ch in "({[":
            d += 1
        elif ch in ")}]":
            d -= 1
        elif ch == ";" and d == 0:
            seg_end = k
            break
        k += 1
    names = []
    for (s, e) in split_top(m, bopen + 1, seg_end):
        mt = re.match(r"\s*(\w+)", m[s:e])
        if mt and mt.group(1) not in ("fun", "val", "var", "private", "override", "companion",
                                       "abstract", "open", "internal", "protected", "const"):
            names.append(mt.group(1))
        else:
            return []
    return names


def analyze_kotlin(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    mt = RE_KT_PKG.search(m)
    fi.package = mt.group(1) if mt else ""
    nodes = []

    def ann_above(pos):
        ln = src.line_of(pos)
        names, start = [], pos
        k = ln - 1
        while k >= 1:
            s = src.mlines[k - 1].strip()
            if s.startswith("@"):
                names += re.findall(r"(?:^|\s)@([\w.]+)", s)
                start = src.line_starts[k - 1]
                k -= 1
            else:
                break
        return names, start

    for mt in RE_KT_CLASS.finditer(m):
        inline_ann, mods, kw, name = mt.groups()
        mods_l = mods.split()
        if not name and "companion" not in mods_l:
            continue
        name = name or "Companion"
        if kw == "object" and "companion" in mods_l and name in ("{", ""):
            name = "Companion"
        ls = m.rfind("\n", 0, mt.start()) + 1
        pos0 = mt.start() + (len(m[mt.start():]) - len(m[mt.start():].lstrip()))
        anns, astart = ann_above(ls)
        anns += re.findall(r"@([\w.]+)", inline_ann)
        p = mt.end()
        gen = ""
        if m[p:p + 1] == "<":
            q = match_close(m, p, "<", ">")
            if q > 0:
                gen = squash(nc[p:q + 1])
                p = q + 1
        params = ""
        c = RE_KT_CTOR.match(m, p)
        if c and (kw == "class"):
            op = c.end() - 1
            cl = match_close(m, op, "(", ")")
            if cl > 0:
                params = render_params(src, op + 1, cl)
                p = cl + 1
        supers, bopen, hend = kt_header_tail(m, p)
        end = hend
        if bopen >= 0:
            bc = match_close(m, bopen, "{", "}")
            end = bc if bc > 0 else hend
        kind = "enum" if "enum" in mods_l else ("fun interface" if "fun" in mods_l else kw)
        shown_mods = [x for x in mods_l if x in
                      ("data", "sealed", "abstract", "open", "inner", "value", "annotation",
                       "expect", "actual", "companion", "private", "internal", "protected")]
        label = kind if kind not in ("class", "interface", "object") else kw
        if kind == "enum":
            label = "enum class"
        head = " ".join(shown_mods + [label]) if kind != "enum" else " ".join(
            [x for x in shown_mods if x != "enum"] + ["enum class"])
        sig = f"{head} {name}{gen}"
        if params or (kw == "class" and c):
            sig += f"({params})"
        if supers:
            sig += f" : {clip(supers, 80)}"
        if kind == "enum" and bopen >= 0:
            ents = kt_enum_entries(m, bopen, end)
            if ents:
                sig += " { " + clip(", ".join(ents), 110) + " }"
        nd = Node(kw, name, sig, astart if astart < mt.start() else mt.start(), max(end, mt.end()),
                  src.line_of(mt.start()), src.doc_before(astart if astart < pos0 else pos0),
                  [], next((v for v in KT_VIS if v in mods_l), ""), container=True)
        if "Preview" in anns:
            nd.flags.append("preview")
        if re.search(r"\b(Activity|Application|Service)\b", supers) or "HiltAndroidApp" in anns:
            nd.flags.append("entry")
            fi.entry.append(f"{name} (L{nd.line})")
        nodes.append(nd)
        # Parameter val/var pada primary constructor juga merupakan property class.
        if kw == "class" and c and cl > 0:
            for ps, pe in split_top(m, op + 1, cl):
                raw = squash(nc[ps:pe])
                pm = re.search(r"\b(val|var)\s+(`[^`]+`|[A-Za-z_]\w*)\s*(?::\s*([^=]+))?", raw)
                if pm:
                    pname = pm.group(2).strip("`")
                    ptype = squash(pm.group(3) or "")
                    psig = f"{pm.group(1)} {pname}" + (f": {clip(ptype, 65)}" if ptype else "")
                    nodes.append(Node("property", pname, psig, ps, pe, src.line_of(ps),
                                      src.doc_before(ps), [], ""))

    for mt in RE_KT_FUN.finditer(m):
        inline_ann, mods, recv, name = mt.groups()
        mods_l = mods.split()
        ls = m.rfind("\n", 0, mt.start()) + 1
        pos0 = mt.start() + (len(m[mt.start():]) - len(m[mt.start():].lstrip()))
        anns, astart = ann_above(ls)
        anns += re.findall(r"@([\w.]+)", inline_ann)
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        params = render_params(src, op + 1, cl)
        p = cl + 1
        k = p
        while k < len(m) and m[k] in " \t":
            k += 1
        ret = ""
        if m[k:k + 1] == ":":
            r0 = k + 1
            d = 0
            r = r0
            while r < len(m):
                ch = m[r]
                if ch in "(<[":
                    d += 1
                elif ch in ")>]" and not (ch == ">" and m[r - 1] == "-"):
                    d -= 1
                elif d <= 0 and (ch in "{=\n"):
                    break
                r += 1
            ret = squash(nc[r0:r])
            ret = re.sub(r"\s+where\b.*$", "", ret)
            k = r
        while k < len(m) and m[k] in " \t":
            k += 1
        end = cl + 1
        expr = ""
        if k < len(m) and m[k] == "{":
            bc = match_close(m, k, "{", "}")
            end = bc if bc > 0 else k
        elif k < len(m) and m[k] == "=":
            ln_end = m.find("\n", k)
            ln_end = len(m) if ln_end < 0 else ln_end
            end = ln_end
            e = squash(nc[k + 1:ln_end])
            if e.startswith('"') or re.match(r'^\w+\([^)]*\)\s*\+\s*"', e):
                expr = " = " + clip(e, 60)
        else:
            ln_end = m.find("\n", cl)
            end = len(m) if ln_end < 0 else ln_end
        fname = name.strip("`")
        shown = [x for x in mods_l if x in ("expect", "actual", "override", "suspend", "inline",
                                            "operator", "infix", "private", "internal", "protected",
                                            "abstract")]
        prefix = []
        if "Composable" in anns:
            prefix.append("@Composable")
        sig = " ".join(prefix + shown + ["fun"]) + " " + (f"{recv}." if recv else "") + fname \
            + f"({params})" + (f": {ret}" if ret else "") + expr
        nd = Node("fun", fname, sig, astart if astart < mt.start() else mt.start(), max(end, mt.end()),
                  src.line_of(pos0), src.doc_before(astart if astart < pos0 else pos0), [],
                  next((v for v in KT_VIS if v in mods_l), ""), container=False)
        if "Composable" in anns:
            nd.flags.append("composable")
        if "Preview" in anns:
            nd.flags.append("preview")
        if "Test" in anns or fname.startswith("test"):
            nd.flags.append("test")
        if fname == "main" and not recv:
            nd.flags.append("entry")
            fi.entry.append(f"main (L{nd.line})")
        # Retrofit / endpoint annotation di atas fungsi
        for rm in RE_KT_RETROFIT.finditer(nc, max(0, nd.start - 400), nd.start + 1):
            pass
        nodes.append(nd)

    consts = []
    for mt in RE_KT_CONST.finditer(nc):
        vis, name, val = mt.groups()
        if not src.in_code(mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))):
            continue
        val = val.strip().rstrip(";")
        shown_val = "***" if SECRET_NAME.search(name) else clip(val, 70)
        nd = Node("const", name, f"const {name} = {shown_val}", mt.start(), mt.end(),
                  src.line_of(mt.start()), src.doc_before(mt.start()), [], "private" if vis.strip() == "private" else "")
        nd.flags.append("const")
        nodes.append(nd)
        consts.append((nd, val))
    for mt in RE_KT_ALIAS.finditer(nc):
        nd = Node("typealias", mt.group(1), f"typealias {mt.group(1)} = {clip(mt.group(2).strip(), 80)}",
                  mt.start(), mt.end(), src.line_of(mt.start()), src.doc_before(mt.start()))
        nodes.append(nd)

    # Properti top-level/anggota class. Variabel lokal di dalam fun akan difilter.
    for mt in RE_KT_PROP.finditer(m):
        mods, kw, raw_name = mt.groups()
        name = raw_name.strip("`")
        line_end = m.find("\n", mt.end())
        line_end = len(m) if line_end < 0 else line_end
        tail = squash(nc[mt.end():line_end])
        typed = re.match(r"\s*:\s*([^=]+?)(?:\s*=\s*(.*))?$", tail)
        typ = squash(typed.group(1)) if typed else ""
        value = squash(typed.group(2)) if typed and typed.group(2) else ""
        if not typ:
            vm = re.match(r"\s*=\s*(.*)$", tail)
            value = squash(vm.group(1)) if vm else ""
        value = " = ***" if SECRET_NAME.search(name) and (value or "=" in tail) else (f" = {clip(value, 55)}" if value else "")
        sig = f"{' '.join(mods.split())} {kw} {name}".strip()
        if typ:
            sig += f": {clip(typ, 65)}"
        sig += value
        vis = next((v for v in KT_VIS if v in mods.split()), "")
        nodes.append(Node("property", name, sig, mt.start(), max(mt.end(), line_end),
                          src.line_of(mt.start()), src.doc_before(mt.start()), [], vis))

    # Secondary constructor Kotlin.
    for mt in re.finditer(r"(?m)^[ \t]*(?:(?:public|private|protected|internal)\s+)*constructor\s*\(", m):
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        host = next((c for c in nodes if c.kind in ("class", "object") and c.start < mt.start() < c.end), None)
        if not host:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        end = match_close(m, bo, "{", "}") if ch == "{" else cl
        sig = f"constructor({render_params(src, op + 1, cl)})"
        nodes.append(Node("constructor", host.name, sig, mt.start(), max(end, mt.end()),
                          src.line_of(mt.start()), src.doc_before(mt.start())))

    order = build_parents(nodes)
    fi.decls = nodes_to_decls(nodes, order, opts, fi)
    # map node->decl untuk relasi route-builder
    name_to_fun = defaultdict(list)
    for nd in nodes:
        if nd.kind == "fun":
            name_to_fun[(nd.parent, re.sub(r"[_]", "", nd.name.lower()))].append(nd)

    def enclosing_name(pos):
        best = None
        for nd in nodes:
            if nd.kind in ("fun", "class", "interface", "object") and nd.start <= pos <= nd.end:
                if best is None or (nd.end - nd.start) < (best.end - best.start):
                    best = nd
        return best.name if best else ""

    # --- route konstanta -------------------------------------------------- #
    for nd, val in consts:
        mv = re.match(r'^"([^"\n]*)"$', val.strip())
        if not mv:
            continue
        v = mv.group(1)
        owner = nodes[nd.parent].name if nd.parent >= 0 else ""
        if v.startswith("http"):
            continue
        looks = ROUTE_VALUE.fullmatch(v) is not None
        if looks and (("/" in v or "{" in v) or ROUTE_OWNER.search(owner)):
            if SECRET_NAME.search(nd.name):
                continue
            builder = name_to_fun.get((nd.parent, nd.name.lower().replace("_", "")), [])
            note = builder[0].sig.replace("fun ", "", 1) if builder else ""
            fi.routes.append(Route("const", "", v, f"{owner}.{nd.name}" if owner else nd.name,
                                   fi.path, nd.line, note))
    # --- navigasi compose ------------------------------------------------- #
    for rx in (RE_KT_NAV, RE_KT_NAV_START):
        for mt in rx.finditer(nc):
            if not src.in_code(mt.start()):
                continue
            fi.routes.append(Route("nav", "", mt.group(2), mt.group(1), fi.path,
                                   src.line_of(mt.start()), ""))
    # --- Retrofit --------------------------------------------------------- #
    for mt in RE_KT_RETROFIT.finditer(nc):
        if not src.in_code(mt.start()):
            continue
        fm = re.search(r"fun\s+(\w+)", nc[mt.end():mt.end() + 400])
        add_api(fi, "retrofit", mt.group(1), mt.group(2), src.line_of(mt.start()),
                fm.group(1) if fm else "")
    # --- Ktor / panggilan HTTP -------------------------------------------- #
    for mt in RE_KT_HTTPCALL.finditer(nc):
        if not src.in_code(mt.start()):
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        arg = squash(nc[op + 1:cl]) if cl > 0 else ""
        first = split_top(m, op + 1, cl) if cl > 0 else []
        a0 = squash(nc[first[0][0]:first[0][1]]) if first else arg
        add_api(fi, "http-call", mt.group(2).upper(), clip(a0, 110), src.line_of(mt.start()),
                enclosing_name(mt.start()))
    for mt in RE_KT_OKHTTP.finditer(nc):
        if src.in_code(mt.start()):
            add_api(fi, "http-call", "", clip(squash(mt.group(1)), 110), src.line_of(mt.start()),
                    enclosing_name(mt.start()))
    scan_urls(src, fi, enclosing_name)
    spring_routes(src, fi)
    ktor_routes(src, fi)
    if any("test" in d.flags for d in fi.decls):
        fi.is_test = True
    # --- deskripsi file ---------------------------------------------------- #
    fi.desc_auto = src.header_comment()
    if not fi.desc_auto:
        stem = Path(fi.path).stem.lower()
        top = [d for d in fi.decls if d.level == 0 and d.doc]
        pick = next((d for d in top if d.name.lower() == stem), None) or (top[0] if top else None)
        if pick:
            fi.desc_auto = pick.doc
