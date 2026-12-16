# Arsitektur projdoc

## Alur data

```
 path (folder/.zip)
      │  project.resolve_root
      ▼
   root ──scanner.walk_project──► daftar path relatif
      │  scanner.analyze_file  (per file)
      │      └─ analyzers.registry.run_analyzer ─► analyzers/<bahasa>.py
      ▼                                              (memakai parsing/*)
 list[FileInfo]  (models.py: decls, routes, apis, extras, deps)
      │
      ├─ notes.load_notes ──► deskripsi manual (STRUCTURE.notes.json)
      ├─ callgraph.build_call_graph ─► dict peta pemanggilan
      ▼
 render.document.render (+ render.call_graph.render_call_graph_md)
      ▼
 STRUCTURE.md  (+ STRUCTURE.json bila --json)
```

`cli/main.py` hanya merangkai tahap-tahap di atas dan melaporkan progresnya lewat `ui.Term`.

## Lapisan & aturan dependensi

Impor hanya boleh mengarah **ke bawah** (tidak ada siklus):

```
cli ─► render, callgraph, scanner, notes, project, ui
render ─► notes, models, config, utils, version
scanner ─► analyzers.registry ─► analyzers/* ─► parsing/* ─► models, config, utils
ui ─► utils
```

| Lapisan | Boleh bergantung pada |
|---|---|
| `config`, `version`, `models` | (tidak ada) |
| `utils` | `config` |
| `parsing/*` | `models`, `config`, `utils` |
| `analyzers/*` | `parsing/*`, `models`, `config`, `utils` |
| `scanner`, `notes`, `callgraph` | `analyzers`, `parsing`, `models`, `config`, `utils` |
| `render/*` | `notes`, `models`, `config`, `utils`, `version` |
| `cli/*` | semuanya |

Aturan praktis: analyzer **tidak** boleh mengimpor `render` atau `cli`; `render` tidak mengimpor `analyzers`.

## Peta dari skrip tunggal lama (`doc.py`, 2810 baris)

| Bagian lama (baris) | Modul baru |
|---|---|
| 46 VERSION | `version.py` |
| 47–90 konstanta & regex | `config.py` |
| 93–136 helper teks/format | `utils.py` |
| 139–354 `Step`, `Term` | `ui/term.py` |
| 360–410 dataclass | `models.py` |
| 416–608 masking, `Src`, `clean_doc` | `parsing/masking.py` |
| 614–673 `match_close`, `split_top`, `render_params`, `scan_to_body` | `parsing/scanning.py` |
| 676–734 `Node`, `build_parents`, `nodes_to_decls` | `parsing/nodes.py` |
| 737–752 `add_api`, `scan_urls` | `parsing/urls.py` |
| 758–1140 Kotlin | `analyzers/kotlin.py` |
| 1146–1219 Java | `analyzers/java.py` |
| 1225–1425 Python | `analyzers/python_ast.py` |
| 1431–1616 JS/TS | `analyzers/javascript.py` |
| 1622–1720 PHP | `analyzers/php.py` |
| 1726–1807 C/C++/Arduino | `analyzers/c_cpp.py` |
| 1813–1844 HTML | `analyzers/html.py` |
| 1847–1976 XML/JSON/Gradle/TOML/SQL/MD/requirements | `analyzers/data_files.py` |
| 1982–2058 pemindaian + `analyze_file` | `scanner.py` (+ dispatch di `analyzers/registry.py`) |
| 2064–2075 notes | `notes.py` |
| 2081–2201 layout & baris | `render/layout.py`, `render/rows.py` |
| 2204–2381 `render` | `render/document.py` |
| 2388–2524 `build_call_graph` | `callgraph.py` |
| 2527–2594 `render_call_graph_md` | `render/call_graph.py` |
| 2600–2616, 2637–2670 argparse | `cli/parser.py` |
| 2619–2633 `resolve_root` | `project.py` |
| 2636–2811 `main` + Ctrl+C | `cli/main.py` (`main`, `run`) |

## Perubahan yang disengaja saat pemecahan

Logika parsing/render **tidak diubah**. Output `STRUCTURE.md` dan JSON identik byte-per-byte dengan skrip lama
(diverifikasi pada beberapa kombinasi opsi, input folder & zip). Hanya tiga penyesuaian kecil:

1. `analyze_file` memakai registry (`if/elif` panjang → dict) agar menambah bahasa cukup di satu tempat.
2. `build_parser()` dipisah dari `main()`.
3. Contoh perintah di ringkasan CLI mengikuti cara menjalankan (`python -m projdoc`, `python doc.py`, atau `projdoc`).

## Perubahan v1.3

- **Bahasa baru:** Go, Rust, C#, Swift, Dart, Ruby, Shell + YAML, Dockerfile, Makefile, go.mod, Gemfile, Cargo.toml,
  pyproject.toml, .csproj. Konfigurasi komentar/string tiap bahasa ada di `parsing/masking.py::CFG`;
  daftar bahasa kode di `config.CODE_LANGS` (dipakai deskripsi wajib, ringkasan, dan peta pemanggilan).
- **Masking lebih cepat:** loncat langsung ke karakter penting dengan regex dan membangun hasil dari rentang
  (bukan `list(text)` + loop per karakter). Keluarannya identik byte-per-byte dengan versi lama (diuji diferensial + fuzz).
- **Peta pemanggilan:** satu regex per file (bukan satu regex per nama fungsi) + `bisect` untuk nomor baris/caller.
  Dari O(file × simbol × panjang) menjadi ~O(panjang); hasil identik. Shell dikenali lewat posisi perintah.
- **Analisis paralel:** `scanner.analyze_all` memakai `ProcessPoolExecutor` untuk project >= 300 file (`-j N` / `-j 1`);
  urutan hasil tetap dan otomatis jatuh ke serial jika pool tidak tersedia.
- **Perbaikan:** folder temp hasil ekstrak zip dihapus otomatis (`atexit`), entri zip-slip dan `__MACOSX` dilewati,
  header dokumen tidak lagi menulis `projdoc.py`, variabel/ekspresi mati dibersihkan.

- **Mesin analyzer deklaratif (`analyzers/generic.py`):** 21 bahasa tambahan (Objective-C, PowerShell, Groovy, Perl, R,
  CSS/SCSS, Elixir, Haskell, Clojure, F#, Julia, Zig, Solidity, Terraform, VB.NET, Pascal, Fortran, MATLAB, Erlang, Nim,
  GraphQL) didefinisikan sebagai `Spec` berisi `Rule` regex; mesin yang sama menghitung akhir blok, visibilitas,
  route, import, dan deskripsi. Ekstensi ambigu `.m`/`.h` ditentukan dari isi file (`scanner._refine_lang`).
  Bahasa yang peta pemanggilannya tidak bermakna dicatat di `config.NO_CALL_LANGS`.

- **Dua bahasa keluaran:** semua teks tampilan ada di `messages.py` (`kunci -> (Indonesia, Inggris)`), diakses lewat
  `i18n.t()`; bahasa dipilih dengan `--lang`/`PROJDOC_LANG`/locale dan diatur ulang di tiap proses worker.
  Test memastikan placeholder kedua bahasa sama dan keluaran Inggris tidak memuat templat Indonesia.
- **Peta pemanggilan ringkas (default):** satu baris per fungsi (≈87% lebih kecil dari mode `full`); pencocokan
  hanya dalam satu keluarga bahasa (`callgraph.FAMILY`); pemindaian per file berjalan paralel dan tidak lagi
  menyimpan seluruh teks sumber di memori.
- **Server route baru:** Spring MVC & Ktor (`_common.spring_routes/ktor_routes`), plus route per bahasa lain.

## Catatan teknis untuk pengembangan lanjutan

- `cli/main.py::main` (~160 baris) masih bisa dipecah per tahap bila pipeline bertambah.
- Analyzer baru berbasis regex (seperti Java/PHP): cukup akurat untuk dokumentasi, bukan parser penuh
  (mis. heredoc Ruby/Shell, raw string Rust `r#"..."#`, string verbatim C# `@"..."` belum ditangani khusus).
