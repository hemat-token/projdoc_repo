"""Registry analyzer: peta bahasa -> fungsi analyzer.

Untuk mendukung bahasa/format baru:
  1. buat modul `analyzers/<nama>.py` berisi `analyze_<nama>(...)`;
  2. daftarkan di salah satu dict di bawah;
  3. petakan ekstensinya di `config.LANG_BY_EXT` (dan label di `config.LANG_LABEL`).
"""
from __future__ import annotations

from ..parsing.masking import Src
from .c_cpp import analyze_c
from .csharp import analyze_csharp
from .dart import analyze_dart
from .data_files import (analyze_dockerfile, analyze_gemfile, analyze_gomod, analyze_gradle, analyze_json,
                         analyze_makefile, analyze_md, analyze_requirements, analyze_sql, analyze_toml,
                         analyze_xml, analyze_yaml)
from .generic import SPECS, analyzer_for
from .go import analyze_go
from .html import analyze_html
from .java import analyze_java
from .javascript import analyze_js
from .kotlin import analyze_kotlin
from .php import analyze_php
from .python_ast import analyze_python
from .ruby import analyze_ruby
from .rust import analyze_rust
from .lua import analyze_lua
from .proto import analyze_proto
from .scala import analyze_scala
from .shell import analyze_sh
from .swift import analyze_swift

# Analyzer berbasis kode: menerima `Src` (teks yang komentar & string-nya sudah di-mask).
SOURCE_ANALYZERS = {
    "kotlin": analyze_kotlin,
    "java": analyze_java,
    "js": analyze_js,
    "php": analyze_php,
    "c": analyze_c,
    "go": analyze_go,
    "rust": analyze_rust,
    "csharp": analyze_csharp,
    "swift": analyze_swift,
    "dart": analyze_dart,
    "ruby": analyze_ruby,
    "sh": analyze_sh,
    "scala": analyze_scala,
    "lua": analyze_lua,
    "proto": analyze_proto,
}

# Bahasa tambahan berbasis spesifikasi deklaratif (generic.py).
for _lang in SPECS:
    SOURCE_ANALYZERS[_lang] = analyzer_for(_lang)

# Analyzer berbasis teks mentah: signature (text, fi, opts).
TEXT_ANALYZERS = {
    "python": analyze_python,
    "html": analyze_html,
    "xml": analyze_xml,
    "json": analyze_json,
    "gradle": analyze_gradle,
    "toml": analyze_toml,
    "sql": analyze_sql,
    "md": analyze_md,
    "yaml": analyze_yaml,
    "docker": analyze_dockerfile,
    "make": analyze_makefile,
    "gomod": analyze_gomod,
    "gemfile": analyze_gemfile,
}


def run_analyzer(lang, name, text, fi, opts) -> None:
    """Pilih analyzer yang cocok untuk `lang`/`name` dan isi `fi` (FileInfo) di tempat."""
    if lang in SOURCE_ANALYZERS:
        SOURCE_ANALYZERS[lang](Src(text, lang), fi, opts)
    elif lang in TEXT_ANALYZERS:
        TEXT_ANALYZERS[lang](text, fi, opts)
    elif name == "requirements.txt":
        analyze_requirements(text, fi)
