# projdoc

> 🇬🇧 English documentation: [README.md](README.md)

Membaca seluruh project (folder atau `.zip`) lalu menulis satu dokumen **`STRUCTURE.md`**:

1. Ringkasan (bahasa, entry point, pohon direktori)
2. Build & dependensi (Gradle, package.json, requirements, dll)
3. Route (navigasi internal + route server HTTP)
4. API / endpoint / URL yang dipakai (secret di query string otomatis disamarkan)
5. Struktur file: tiap file → class/fun/def + parameter + deskripsi
6. Peta pemanggilan fungsi (call graph)

Hanya memakai pustaka standar Python 3.8+. Tidak ada yang perlu di-install.

## Bahasa & format yang didukung

| Jenis | Yang diekstrak |
|---|---|
| Kotlin, Java, Python, JS/TS, PHP, C/C++/Arduino | deklarasi, route, API, peta pemanggilan (sejak awal) |
| **Go** | package, struct/interface, func & method, const/var, route (net/http, gin, echo, chi), import |
| **Rust** | struct/enum/trait/impl/mod, fn, const/static, route (actix, rocket, axum), crate, `#[test]` |
| **C#** | namespace, class/record/enum, method/property/field, route ASP.NET (controller & minimal API) |
| **Swift** | class/struct/enum/protocol/extension/actor, func/init/property, route Vapor, `@main` |
| **Dart/Flutter** | class/mixin/enum, fungsi/method/field, widget, route GoRouter & routes map, shelf_router |
| **Ruby** | class/module, def (private/protected), attr_*, konstanta, route Rails/Sinatra |
| **Shell** | fungsi, `export`, panggilan curl/wget |
| **Objective-C, Groovy/Jenkinsfile, Perl, R, PowerShell** | kelas/protocol/method, class/def/stage, package/sub (+route Mojolicious/Dancer), fungsi (+route plumber), function/class |
| **Elixir, Haskell, Clojure, F#, Erlang** | defmodule/def (+route Phoenix), module/data/class/signature, ns/defn/defrecord (+route Compojure), module/type/let, module/-export |
| **Julia, Zig, Nim, Solidity** | module/struct/function, struct/fn/test, proc/type, contract/function/event |
| **Pascal/Delphi, Fortran, MATLAB/Octave, VB.NET** | unit/class/procedure, module/subroutine/function, function/classdef, Class/Sub/Function |
| **CSS/SCSS/Less, GraphQL, Terraform (HCL)** | aturan & `@media`/variabel, type/field (Query/Mutation dicatat sebagai route), resource/variable/module |
| **Scala, Lua, Protobuf** | class/trait/object/def/val; function & require; message/enum/service/rpc (rpc dicatat sebagai route) |
| Build/konfigurasi | Gradle, package.json, requirements, **Cargo.toml, pyproject.toml, go.mod, Gemfile/Podfile, .csproj, pubspec.yaml, Dockerfile, Makefile, docker-compose, GitHub Actions, OpenAPI, Kubernetes** |
| Lain-lain | HTML (+ `.vue`/`.svelte`), XML, JSON, SQL, Markdown, TOML |

## Pemakaian

```bash
python -m projdoc .                      # tulis ./STRUCTURE.md
python -m projdoc composeApp.zip         # langsung dari zip
python -m projdoc . --init-notes         # buat STRUCTURE.notes.json untuk deskripsi manual
python -m projdoc . --todo               # file yang belum punya deskripsi
python -m projdoc . -j 4                 # analisis paralel (default: otomatis untuk project besar)
python -m projdoc -h                     # semua opsi

python doc.py .                          # pembungkus lama, tetap jalan
pip install -e . && projdoc .            # opsional: jadi perintah `projdoc`
```

## Struktur repo

```
projdoc/
├─ doc.py                      pembungkus kompatibel (python doc.py ...)
├─ pyproject.toml              packaging + perintah `projdoc`
├─ projdoc/
│  ├─ __main__.py              python -m projdoc
│  ├─ version.py               VERSION (satu-satunya sumber)
│  ├─ config.py                konstanta: folder/ekstensi diabaikan, regex umum
│  ├─ utils.py                 helper teks & format angka/durasi/ukuran
│  ├─ models.py                Decl, Route, ApiRef, FileInfo
│  ├─ project.py               buka folder / ekstrak .zip
│  ├─ scanner.py               walk_project, analyze_file
│  ├─ notes.py                 STRUCTURE.notes.json (deskripsi manual)
│  ├─ callgraph.py             bangun peta pemanggilan fungsi
│  ├─ cli/
│  │  ├─ parser.py             argparse (build_parser, help_rows)
│  │  └─ main.py               pipeline + run()
│  ├─ ui/term.py               banner, runbook, progress, spinner
│  ├─ parsing/                 alat bersama semua analyzer
│  │  ├─ masking.py            mask komentar/string, kelas Src
│  │  ├─ scanning.py           match_close, split_top, render_params
│  │  ├─ nodes.py              Node → Decl
│  │  └─ urls.py               deteksi URL/API
│  ├─ analyzers/               satu file per bahasa/format
│  │  ├─ registry.py           peta bahasa → analyzer  ← titik tambah bahasa
│  │  ├─ kotlin.py  java.py  python_ast.py  javascript.py  php.py  c_cpp.py
│  │  ├─ go.py  rust.py  csharp.py  swift.py  dart.py  ruby.py  shell.py
│  │  ├─ _common.py            helper bersama analyzer (finish, innermost, indent_end, ...)
│  │  ├─ html.py
│  │  └─ data_files.py         XML/.csproj, JSON, Gradle, TOML/Cargo/pyproject, SQL, MD, requirements,
│  │                            YAML, Dockerfile, Makefile, go.mod, Gemfile
│  └─ render/
│     ├─ layout.py             pengelompokan & pohon direktori
│     ├─ rows.py               baris tabel/daftar per file
│     ├─ document.py           render() – perakit STRUCTURE.md
│     └─ call_graph.py         render peta pemanggilan
├─ tests/                      57 test (unittest) + fixture + golden
└─ docs/ARCHITECTURE.md        alur data & aturan dependensi
```

## Pengembangan

```bash
python -m unittest discover -s tests -t .     # jalankan semua test
UPDATE_GOLDEN=1 python -m unittest discover -s tests -t .   # perbarui snapshot (setelah perubahan output yang disengaja)
python -m pyflakes projdoc                    # cek cepat (opsional)
```

### Menambah bahasa lewat spesifikasi deklaratif (paling cepat)

Bahasa yang struktur deklarasinya bisa ditangkap regex cukup ditulis sebagai `Spec` di
`projdoc/analyzers/generic.py` (daftar `Rule`: jenis, regex dengan grup `n`, gaya akhir blok
`line|brace|indent|until|paren`), plus aturan komentar/string di `parsing/masking.py::CFG`,
ekstensi di `config.LANG_BY_EXT`, dan satu sampel di `tests/generic_samples.py`. Selesai — tanpa menulis analyzer baru.

### Menambah bahasa baru (analyzer penuh) (contoh: Go — sudah ada, pakai `go.py` sebagai referensi)

1. Buat `projdoc/analyzers/go.py` dengan `analyze_go(src, fi, opts)` – isi `fi.decls`, `fi.routes`, `fi.apis`.
   Lihat `java.py` sebagai contoh paling sederhana; pakai `Src`, `build_parents`, `nodes_to_decls`.
2. Daftarkan di `analyzers/registry.py` (`SOURCE_ANALYZERS["go"] = analyze_go`).
3. Petakan ekstensi di `config.LANG_BY_EXT` (atau nama file di `LANG_BY_NAME`), label di `config.LANG_LABEL`,
   tambahkan ke `config.CODE_LANGS` dan aturan komentar/string di `parsing/masking.py::CFG`.
4. Tambah file contoh ke `tests/fixtures/sample_project/`, test di `tests/test_analyzers.py`,
   lalu `UPDATE_GOLDEN=1` untuk memperbarui snapshot.

### Mengubah isi dokumen

Semua teks/tabel dokumen ada di `render/` (`document.py` untuk kerangka, `rows.py` untuk baris file).
Menambah opsi CLI: `cli/parser.py`; perilakunya di `cli/main.py`.
