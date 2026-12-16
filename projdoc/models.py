"""Model data bersama: Decl, Route, ApiRef, FileInfo."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Decl:
    kind: str            # class, interface, object, enum, fun, const, def, ...
    name: str
    sig: str
    line: int
    doc: str = ""
    level: int = 0       # kedalaman nesting (member class = 1, dst.)
    flags: list = field(default_factory=list)
    hidden: bool = False


@dataclass
class Route:
    kind: str            # nav | const | http
    method: str
    path: str
    target: str
    file: str
    line: int
    note: str = ""


@dataclass
class ApiRef:
    kind: str            # retrofit | http-call | url | endpoint-file
    method: str
    url: str
    file: str
    line: int
    context: str = ""


@dataclass
class FileInfo:
    path: str
    ext: str
    lang: str
    lines: int = 0
    size: int = 0
    package: str = ""
    desc_auto: str = ""
    is_test: bool = False
    is_asset: bool = False
    decls: list = field(default_factory=list)
    routes: list = field(default_factory=list)
    apis: list = field(default_factory=list)
    extras: list = field(default_factory=list)
    error: str = ""
    entry: list = field(default_factory=list)
    hidden_count: int = 0
    deps: dict = field(default_factory=dict)
