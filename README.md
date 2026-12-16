# projdoc

**One command turns any project (a folder or a `.zip`) into a single, structured `STRUCTURE.md`** — file tree,
declarations, routes, APIs, dependencies and a function call map — for **37 programming languages** plus common
config formats. Pure Python standard library: nothing to install, nothing to configure.

[![CI](https://github.com/hemat-token/projdoc/actions/workflows/ci.yml/badge.svg)](https://github.com/hemat-token/projdoc/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/projdoc)](https://pypi.org/project/projdoc/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)

**Ecosystem:** [source-navigator](https://github.com/hemat-token/source-navigator) · [runbook-tool](https://github.com/hemat-token/runbook-tool) · [reposkel](https://github.com/hemat-token/reposkel) — *4 tools that dogfood each other in CI*

> 🇮🇩 Dokumentasi Bahasa Indonesia: [README.id.md](README.id.md)

Great for: onboarding to an unfamiliar codebase, keeping architecture docs fresh in CI, and giving an AI assistant
a compact, accurate map of your repo (the run prints an estimated token count).

```bash
python -m projdoc .                    # writes ./STRUCTURE.md
python -m projdoc my-app.zip --lang en # straight from an archive, English output
```

## What you get

```text
## 1. Summary

- **Total:** 30 files (0 assets/binary)
- **Languages/types:** YAML 2 files/17 lines, Ruby 2 files/24 lines, Python 2 files/30 lines, TOML 1 file/12 lines, Dockerfile 1 file/7 lines, Gemfile 1 file/5 lines, Makefile 1 file/7 lines, Markdown 1 file/4 lines, PHP 1 file/13 lines, Gradle 1 file/11 lines, Kotlin 1 file/35 lines, SQL 1 file/3 lines, C# 1 file/32 lines, C/C++/Arduino 1 file/20 lines
- **Main packages:** `com.example`, `Demo.Controllers`, `com.demo`
- **Entry points:** `firmware/main.ino` → setup (L12), `firmware/main.ino` → loop (L17), `flutter/lib/main.dart` → main (L21), `jvm/Service.scala` → App Main (L11), `svc/main.go` → main (L40)
- **Descriptions:** 0 manual (notes) + 14 from code comments, out of 17 code files
```

Server routes, HTTP calls, declarations (with visibility and docs), and a compact call map follow, e.g.:

```text
### 3.2 Server / HTTP routes (defined by this project)

| Method | Path | Handler | Location |
|---|---|---|---|
| GET | `/api/Users/list` | List | `dotnet/Controllers/UsersController.cs:20` |
| POST | `/api/Users` | Create | `dotnet/Controllers/UsersController.cs:26` |
| GET | `/` | handleRoot | `firmware/main.ino:13` |
| RPC | `/demo.v1.UserService/GetUser` | GetUserRequest -> User | `proto/user.proto:13` |
| GET | `/health` | health#show | `rails/config/routes.rb:3`, `web/server.js:17` |
| POST | `/login` | sessions#create | `rails/config/routes.rb:4`, `svc/main.go:44` |
| RESOURCES | `/users` |  | `rails/config/routes.rb:5` |
| GET | `/todos` | list | `rust/src/lib.rs:30` |
```

## Features

- **37 languages** — Kotlin, Java, Scala, Groovy, Python, JavaScript/TypeScript, PHP, C/C++, Objective-C, C#, F#, VB.NET,
  Go, Rust, Swift, Dart/Flutter, Ruby, Elixir, Erlang, Clojure, Haskell, Julia, R, Perl, Lua, Shell, PowerShell, Zig, Nim,
  Pascal/Delphi, Fortran, MATLAB/Octave, Solidity, Protobuf, GraphQL, CSS/SCSS/Less, Terraform/HCL.
- **Config & data files** — Gradle, `package.json`, `requirements.txt`, `Cargo.toml`, `pyproject.toml`, `go.mod`,
  `Gemfile`/`Podfile`, `.csproj`, `pubspec.yaml`, Dockerfile, Makefile, docker-compose, GitHub Actions, OpenAPI,
  Kubernetes, SQL, XML, JSON, HTML, Markdown.
- **Routes & APIs** — server routes (Spring MVC, Ktor, Express, Flask/FastAPI, Gin/Echo/chi, axum/actix, ASP.NET, Vapor,
  Rails/Sinatra, Phoenix, Compojure, GraphQL, gRPC…), app navigation routes (Compose, GoRouter), and outgoing HTTP calls.
- **Call map** — where each function is declared and called, matched within the same language family. `compact`
  (default) is one row per function; `full` lists every call with the nearest caller and candidate declarations.
- **Safe by default** — secret-looking values are masked as `***`; nothing is executed; no network access;
  zip-slip entries are skipped.
- **Fast** — single pass, regex-skipping tokenizer, optional parallel analysis for large repos (`-j`).
- **Bilingual output** — `--lang en` or `--lang id` (auto-detected from `PROJDOC_LANG` or your locale).
- **Human notes** — `--init-notes` creates `STRUCTURE.notes.json`; descriptions you write there survive regeneration.

## Usage

```bash
python -m projdoc [PATH] [options]       # PATH: folder or .zip (default: .)

python -m projdoc . --init-notes         # create STRUCTURE.notes.json to fill in descriptions
python -m projdoc . --todo               # list code files that still have no description
python -m projdoc . -o docs/STRUCTURE.md --json structure.json
python -m projdoc . --exclude vendor --exclude '*.generated.*'
python -m projdoc . --call-graph off     # skip the call map (smallest output)
python -m projdoc . --plain -q           # CI-friendly: no animation, prints only the result path
python -m projdoc -h                     # every option
```

| Option | Meaning |
|---|---|
| `--lang {auto,id,en}` | output language |
| `--call-graph {compact,full,off}` | call map format (default `compact`) |
| `-j N` / `--jobs N` | analysis processes (`0` auto, `1` serial) |
| `--layout {table,list}` | how files are listed |
| `--tests {brief,full,hide}` | how test files are shown |
| `--private` | include private/preview/local members |
| `--exclude PATTERN` | ignore files/folders (repeatable) |
| `--json FILE` | also export the raw data |

## How it works

```text
walk files → per-language analyzer (comments/strings masked, then declarations/routes/imports)
          → call map → Markdown renderer (+ optional JSON)
```

Analyzers are regex-and-structure based (not full parsers): they are fast and robust on messy code, but they can
miss unusual constructs (heredocs, Rust raw strings, C# verbatim strings, macro-generated code). The call map is
name-based, not compiler-resolved, and says so in its limitations section. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Adding a language

Usually ~30 minutes and no new module: a comment/string config, a `Spec` with a few regex rules, a sample file.
Details in [CONTRIBUTING.md](CONTRIBUTING.md).

## Development

```bash
python -m unittest discover -s tests -t .
UPDATE_GOLDEN=1 python -m unittest tests.test_cli.Golden   # after an intentional output change
```

## Ecosystem Integrations (Dogfooding)
Project ini **dibangun saling pakai** dengan 3 tools saudara — lihat CI [`.github/workflows/ci.yml`](.github/workflows/ci.yml):

| Tool | Peran di CI projdoc |
|------|---------------------|
| **[source-navigator](https://github.com/hemat-token/source-navigator)** | (opsional) Navigasi Kotlin jika ada file `.kt` di project |
| **[runbook-tool](https://github.com/hemat-token/runbook-tool)** | Analisis log `unittest` sendiri → hasil `ai-task.md` (lihat artifact `runbook-self`) |
| **[reposkel](https://github.com/hemat-token/reposkel)** | Template CI ini di-generate via reposkel `--type python` |

> Artifact CI: `structure-md-self` (self-document), `runbook-self`, `reposkel-demo`.

## License

[MIT](LICENSE)
