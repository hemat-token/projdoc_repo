"""Konfigurasi & konstanta global: folder/file yang diabaikan, ekstensi, pola regex umum."""
from __future__ import annotations

import re


GENERATED_NAMES = {"STRUCTURE.md", "STRUCTURE.notes.json", "STRUCTURE.json"}

# --------------------------------------------------------------------------- #
# Konfigurasi umum
# --------------------------------------------------------------------------- #
IGNORE_DIRS = {
    ".git", ".svn", ".hg", "node_modules", "build", "dist", "out", "target", ".gradle",
    ".idea", ".vscode", "__pycache__", ".venv", "venv", ".dart_tool", ".next", ".cache",
    "vendor", ".kotlin", "obj", "Pods", ".externalNativeBuild", ".cxx", "captures",
    ".pytest_cache", ".mypy_cache", ".tox", "coverage", "platforms",
    ".build", "DerivedData", ".pub-cache", ".terraform", ".svelte-kit", ".nuxt", ".angular",
    ".turbo", ".bundle", "__MACOSX",
}
IGNORE_FILES = {".DS_Store", "Thumbs.db", "package-lock.json", "yarn.lock", "gradlew",
                "gradlew.bat", "pnpm-lock.yaml", "composer.lock", "poetry.lock", "go.sum",
                "Package.resolved", "bun.lockb"}
IGNORE_SUFFIX = (".min.js", ".min.css", ".map", ".lock", ".class", ".pyc", ".log")
ASSET_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".svg", ".ttf", ".otf", ".woff",
    ".woff2", ".eot", ".mp3", ".mp4", ".wav", ".ogg", ".m4a", ".webm", ".mov", ".jar", ".aar",
    ".so", ".apk", ".aab", ".zip", ".gz", ".tar", ".7z", ".keystore", ".jks", ".pdf", ".db",
    ".sqlite", ".bin", ".dex", ".exe", ".dll", ".psd", ".ai", ".xcf", ".webmanifest",
}
LANG_BY_EXT = {
    ".kt": "kotlin", ".java": "java", ".py": "python", ".js": "js", ".mjs": "js", ".cjs": "js",
    ".jsx": "js", ".ts": "js", ".tsx": "js", ".php": "php", ".c": "c", ".cpp": "c", ".cc": "c",
    ".h": "c", ".hpp": "c", ".ino": "c", ".html": "html", ".htm": "html", ".xml": "xml",
    ".json": "json", ".gradle": "gradle", ".sql": "sql", ".md": "md", ".toml": "toml",
    ".css": "css", ".sh": "sh", ".yml": "yaml", ".yaml": "yaml", ".properties": "props",
    ".txt": "txt", ".ini": "ini",
    # bahasa tambahan
    ".go": "go", ".rs": "rust", ".cs": "csharp", ".swift": "swift", ".dart": "dart",
    ".rb": "ruby", ".rake": "ruby", ".gemspec": "ruby", ".sh": "sh", ".bash": "sh", ".zsh": "sh",
    ".kts": "kotlin", ".mts": "js", ".cts": "js", ".c++": "c", ".cxx": "c", ".hh": "c",
    ".vue": "html", ".svelte": "html", ".dockerfile": "docker", ".mk": "make",
    ".scala": "scala", ".sc": "scala", ".lua": "lua", ".proto": "proto",
    ".m": "matlab", ".mm": "objc", ".ps1": "powershell", ".psm1": "powershell", ".groovy": "groovy",
    ".gvy": "groovy", ".pl": "perl", ".pm": "perl", ".r": "r", ".scss": "scss", ".sass": "scss", ".less": "scss",
    ".ex": "elixir", ".exs": "elixir", ".hs": "haskell", ".clj": "clojure", ".cljs": "clojure", ".cljc": "clojure",
    ".fs": "fsharp", ".fsx": "fsharp", ".fsi": "fsharp", ".jl": "julia", ".zig": "zig", ".sol": "solidity",
    ".tf": "hcl", ".hcl": "hcl", ".vb": "vb", ".pas": "pascal", ".dpr": "pascal", ".pp": "pascal", ".lpr": "pascal",
    ".f90": "fortran", ".f95": "fortran", ".f03": "fortran", ".f08": "fortran", ".f": "fortran", ".for": "fortran",
    ".erl": "erlang", ".hrl": "erlang", ".nim": "nim", ".graphql": "graphql", ".gql": "graphql",
    ".csproj": "xml", ".fsproj": "xml", ".vbproj": "xml",
}
# Nama file khusus (tanpa/dengan ekstensi) -> bahasa.
LANG_BY_NAME = {
    "Dockerfile": "docker", "Containerfile": "docker", "Makefile": "make", "makefile": "make",
    "GNUmakefile": "make", "go.mod": "gomod", "Gemfile": "gemfile", "Podfile": "gemfile",
    "Rakefile": "ruby", "Jenkinsfile": "groovy", "Package.swift": "swift", "requirements.txt": "txt",
}
# Bahasa yang diurai sebagai kode (deklarasi + peta pemanggilan + wajib berdeskripsi).
CODE_LANGS = ("kotlin", "java", "python", "js", "php", "c",
              "go", "rust", "csharp", "swift", "dart", "ruby", "sh", "scala", "lua", "proto",
              "objc", "powershell", "groovy", "perl", "r", "scss", "elixir", "haskell", "clojure", "fsharp",
              "julia", "zig", "solidity", "hcl", "vb", "pascal", "fortran", "matlab", "erlang", "nim", "graphql")
# Bahasa yang peta pemanggilannya (nama + "(") tidak bermakna.
NO_CALL_LANGS = {"haskell", "clojure", "fsharp", "erlang", "elixir", "graphql", "hcl", "pascal", "fortran",
                 "matlab", "vb", "scss", "perl", "nim", "powershell", "r"}
LANG_LABEL = {
    "kotlin": "Kotlin", "java": "Java", "python": "Python", "js": "JS/TS", "php": "PHP",
    "c": "C/C++/Arduino", "html": "HTML", "xml": "XML", "json": "JSON", "gradle": "Gradle",
    "sql": "SQL", "md": "Markdown", "toml": "TOML", "css": "CSS", "sh": "Shell",
    "yaml": "YAML", "props": "Properties", "txt": "Teks", "ini": "INI",
    "go": "Go", "rust": "Rust", "csharp": "C#", "swift": "Swift", "dart": "Dart", "ruby": "Ruby",
    "objc": "Objective-C", "powershell": "PowerShell", "groovy": "Groovy", "perl": "Perl", "r": "R",
    "scss": "SCSS/Less", "elixir": "Elixir", "haskell": "Haskell", "clojure": "Clojure", "fsharp": "F#",
    "julia": "Julia", "zig": "Zig", "solidity": "Solidity", "hcl": "Terraform/HCL", "vb": "VB.NET",
    "pascal": "Pascal/Delphi", "fortran": "Fortran", "matlab": "MATLAB/Octave", "erlang": "Erlang", "nim": "Nim",
    "graphql": "GraphQL", "scala": "Scala", "lua": "Lua", "proto": "Protobuf", "docker": "Dockerfile", "make": "Makefile", "gomod": "Go module", "gemfile": "Gemfile",
}
SECRET_NAME = re.compile(r"(key|secret|token|passw|pwd|credential|private)", re.I)
SECRET_QUERY = re.compile(
    r"([?&;](?:[\w-]*(?:key|token|secret|passw|pwd|auth|signature|sig)[\w-]*)=)[^&\s\"'#]+", re.I)
URL_RE = re.compile(r"https?://[^\s\"'<>)\\`]+")
SKIP_URL_HOSTS = ("schemas.android.com", "www.w3.org", "xmlns.jcp.org", "java.sun.com",
                  "www.apache.org", "localhost:0", "example.com")
HTTP_VERBS = ("get", "post", "put", "delete", "patch", "head", "options")
TEST_DIR_RE = re.compile(r"^(tests?|__tests__|specs?|[a-z0-9]+(Test|Tests))$")
TEST_FILE_RE = re.compile(
    r"(^test_.*\.py$|_test\.(py|go|rb|dart|sh|lua|exs?|zig|jl|nim|clj|cljs|pl|hs|erl|ps1|R|r)$|_spec\.rb$|Tests?\.(kt|java|cs|swift|fs|vb|groovy|hs|erl|ps1)$|Spec\.kt$"
    r"|\.(test|spec)\.[jt]sx?$|\.bats$)")
