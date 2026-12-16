# Changelog

All notable changes to this project are documented here. Format based on
[Keep a Changelog](https://keepachangelog.com/); versions follow [SemVer](https://semver.org/).

## [1.3.0]

### Added
- **37 code languages** (was 6): Go, Rust, C#, Swift, Dart/Flutter, Ruby, Shell, Scala, Lua, Protobuf, Objective-C,
  PowerShell, Groovy/Jenkinsfile, Perl, R, CSS/SCSS/Less, Elixir, Haskell, Clojure, F#, Julia, Zig, Solidity,
  Terraform/HCL, VB.NET, Pascal/Delphi, Fortran, MATLAB/Octave, Erlang, Nim and GraphQL.
- Config/data formats: `Cargo.toml`, `pyproject.toml`, `go.mod`, `Gemfile`/`Podfile`, `.csproj`, `pubspec.yaml`,
  Dockerfile, Makefile, docker-compose, GitHub Actions, OpenAPI, Kubernetes manifests.
- Declarative analyzer engine (`analyzers/generic.py`): a new language is a `Spec` with a few regex rules.
- **English output:** `--lang {auto,id,en}` (default `auto`: `PROJDOC_LANG`, then system locale).
- `--call-graph {compact,full,off}`; the new **compact** default is ~87% smaller than the old per-call listing.
- Estimated token count in the run summary; `-V/--version`; `-j/--jobs` for parallel analysis.
- Server routes detected for Spring MVC, Ktor, Go, Rust, C#, Swift (Vapor), Dart, Ruby, Elixir, Clojure, Perl, R, GraphQL, Protobuf.

### Changed
- Call-map matching only links calls to declarations in the same language family (e.g. Kotlin ↔ Java), removing
  false cross-language links.
- Masking of comments/strings is faster with byte-identical results for existing languages.
- Call-map construction is ~O(file length) instead of O(files × symbols × length).

### Fixed
- Java files with annotated parameters (e.g. `@PathVariable int id`) no longer fail to parse (`squash(None)` crash);
  `package`/`import` lines are no longer listed as fields.
- Temporary directories from zip extraction are removed on exit; zip-slip entries and `__MACOSX` are skipped.
- Document header no longer says `projdoc.py`; dead code removed; Python 3.8 fallback for `ast.unparse`.

## [1.2.0]
- Initial modular release (Kotlin, Java, Python, JS/TS, PHP, C/C++ analyzers).
