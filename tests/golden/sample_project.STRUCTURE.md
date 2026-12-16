# sample_project — Struktur File & Penjelasan Logika

> Dihasilkan otomatis oleh `projdoc` v1.3.0 pada <TS>. Jangan edit manual: isi deskripsi lewat `STRUCTURE.notes.json` lalu generate ulang.

---

## 1. Ringkasan

- **Total:** 30 file (0 aset/biner)
- **Bahasa/jenis:** YAML 2 file/17 baris, Ruby 2 file/24 baris, Python 2 file/30 baris, TOML 1 file/12 baris, Dockerfile 1 file/7 baris, Gemfile 1 file/5 baris, Makefile 1 file/7 baris, Markdown 1 file/4 baris, PHP 1 file/13 baris, Gradle 1 file/11 baris, Kotlin 1 file/35 baris, SQL 1 file/3 baris, C# 1 file/32 baris, C/C++/Arduino 1 file/20 baris
- **Package utama:** `com.example`, `Demo.Controllers`, `com.demo`
- **Entry point:** `firmware/main.ino` → setup (L12), `firmware/main.ino` → loop (L17), `flutter/lib/main.dart` → main (L21), `jvm/Service.scala` → App Main (L11), `svc/main.go` → main (L40)
- **Deskripsi:** 0 manual (notes) + 14 dari komentar kode, dari 17 file kode

### Pohon direktori

```
sample_project/  (9 file di root)
├── .github/workflows/  (1 file)
├── api/  (1 file)
├── app/  (2 file)
│   └── src/main/kotlin/com/example/  (1 file)
├── db/  (1 file)
├── dotnet/Controllers/  (1 file)
├── firmware/  (1 file)
├── flutter/lib/  (1 file)
├── game/  (1 file)
├── ios/Sources/  (1 file)
├── jvm/  (1 file)
├── proto/  (1 file)
├── rails/  (2 file)
│   ├── app/models/  (1 file)
│   └── config/  (1 file)
├── rust/src/  (1 file)
├── scripts/  (1 file)
├── server/  (1 file)
├── svc/  (1 file)
├── tests/  (1 file)
└── web/  (2 file)
```

## 2. Build & dependensi

**`Cargo.toml`**
- edition=2021
- `dependencies`: `axum`, `serde`
- `dev-dependencies`: `tokio`

**`Gemfile`**
- ruby 3.2.0
- `gems`: `rails`, `pg`

**`app/build.gradle.kts`**
- Plugin: com.android.application, kotlin(android)
- `root`: `implementation:com.squareup.retrofit2:retrofit:2.11.0`, `implementation:androidx.compose.material3:material3:1.2.1`, `testImplementation:junit:junit:4.13.2`

**`go.mod`**
- go 1.22
- `require`: `github.com/gin-gonic/gin v1.9.1`

**`package.json`**
- scripts: start
- `dependencies`: `express`

**`requirements.txt`**
- `requirements`: `flask`, `requests`

## 3. Route

### 3.1 Route navigasi internal (aplikasi)

| Pola route | Sumber | Builder / catatan | Lokasi |
|---|---|---|---|
| `home` | composable |  | `app/src/main/kotlin/com/example/App.kt:29`, `app/src/main/kotlin/com/example/App.kt:28` |
| `profile/{id}` | composable |  | `app/src/main/kotlin/com/example/App.kt:30` |
| `/home` | GoRouter | `GoRoute` | `flutter/lib/main.dart:18` |

### 3.2 Route server / HTTP (yang didefinisikan project ini)

| Method | Path | Handler | Lokasi |
|---|---|---|---|
| GET | `/api/Users/list` | List | `dotnet/Controllers/UsersController.cs:20` |
| POST | `/api/Users` | Create | `dotnet/Controllers/UsersController.cs:26` |
| GET | `/` | handleRoot | `firmware/main.ino:13` |
| RPC | `/demo.v1.UserService/GetUser` | GetUserRequest -> User | `proto/user.proto:13` |
| GET | `/health` | health#show | `rails/config/routes.rb:3`, `web/server.js:17` |
| POST | `/login` | sessions#create | `rails/config/routes.rb:4`, `svc/main.go:44` |
| RESOURCES | `/users` |  | `rails/config/routes.rb:5` |
| GET | `/todos` | list | `rust/src/lib.rs:30` |
| POST | `/todos` | create | `rust/src/lib.rs:30` |
| GET | `/api/items` | list_items | `server/app.py:8` |
| POST | `/api/items` | create_item | `server/app.py:14` |
| GET | `/users/{id}` | getUser | `svc/main.go:42` |
| POST | `/api/login` |  | `web/server.js:18` |

## 4. API & endpoint yang dipakai

| Jenis | Method | Endpoint / URL | Konteks | Lokasi |
|---|---|---|---|---|
| retrofit | POST | `auth/login` | login | `app/src/main/kotlin/com/example/App.kt:12` |
| retrofit | GET | `users/{id}` | getUser | `app/src/main/kotlin/com/example/App.kt:9` |
| http-call | GET | `"/api/items` | boot | `web/index.html:2` |
| http-call | GET | `"https://api.weather.test/v2/now?city=" + city + "&apikey=***` | getWeather | `web/server.js:6` |
| http-call | GET | `https://api.example.org/v1/ping` |  | `svc/main.go:37` |
| http-call | POST | `https://hooks.example.org/notify` | curl/wget | `scripts/deploy.sh:8` |
| endpoint-file |  | `api/index.php` | file PHP sebagai endpoint | `api/index.php:1` |
| url |  | `https://api.example.org/v1/` |  | `app/src/main/kotlin/com/example/App.kt:24` |
| url |  | `https://api.example.org/v2` |  | `ios/Sources/UserService.swift:6` |
| url |  | `https://api.weather.test/v2/now?city=` | getWeather | `web/server.js:6` |

## 5. Struktur file & deklarasi

Format deklarasi mencakup class, interface, object, enum, data model, typealias, function/method, property/field, dan konstanta. `·` = anggota container di atasnya; nilai yang terindikasi rahasia disensor sebagai `***`.

### 5.1 `.github`

#### `workflows/`

| File | Fungsi / deklarasi |
|---|---|
| `ci.yml`<br><sub>9 baris</sub> | GitHub Actions: CI<br>jobs: test<br>actions: actions/checkout@v4<br>trigger: [push] |

### 5.2 `api`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `index.php`<br><sub>13 baris</sub> | Input: `$GET` name<br>Tabel DB: users<br>Include: 'db.php'<br>`class UserController`<br>· `public function show($id)`<br>`function helper_fmt($x)` |

### 5.3 `app`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `build.gradle.kts`<br><sub>11 baris</sub> | Konfigurasi build Gradle<br>Plugin: com.android.application, kotlin(android) |

### 5.4 `app/src/main`

#### `kotlin/com/example/`  — package `com.example`

| File | Fungsi / deklarasi |
|---|---|
| `App.kt`<br><sub>35 baris</sub> | Layanan API utama aplikasi.<br>`interface ApiService` — Layanan API utama aplikasi.<br>· `suspend fun getUser(@Path("id") id: Int): User`<br>· `suspend fun login(username: String, password: String): Token`<br>`data class User(val id: Int, val name: String)`<br>· `val id: Int`<br>· `val name: String`<br>`data class Token(val value: String)`<br>· `val value: String`<br>`sealed class Screen(val route: String)`<br>· `val route: String`<br>· `object Home : Screen(" ")`<br>· `object Profile : Screen(" ")`<br>`const BASE_URL = "https://api.example.org/v1/"`<br>`fun AppNav(startDestination: String = "home")` — Titik masuk UI.<br><sub>+2 private/preview/lokal disembunyikan</sub> |

### 5.5 `db`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `schema.sql`<br><sub>3 baris</sub> | SQL: 2 tabel<br>TABLE users(id, name)<br>TABLE items(id, user_id, price) |

### 5.6 `dotnet`

#### `Controllers/`  — package `Demo.Controllers`

| File | Fungsi / deklarasi |
|---|---|
| `UsersController.cs`<br><sub>32 baris</sub> | Controller pengguna ASP.NET.<br>Using: System, Microsoft.AspNetCore.Mvc<br>`public class UsersController : ControllerBase`<br>· `public string Name { get; set; }`<br>· `public UsersController(string conn)`<br>· `public IActionResult List(int limit)`<br>· `public async Task<IActionResult> Create(UserDto dto)`<br>`public enum Role { Admin, User }`<br><sub>+2 private/preview/lokal disembunyikan</sub> |

### 5.7 `firmware`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `main.ino`<br><sub>20 baris</sub> | Include: WiFi.h, WebServer.h<br>#define: LED_PIN=2<br>`void handleRoot()`<br>`void setup()`<br>`void loop()` |

### 5.8 `flutter`

#### `lib/`

| File | Fungsi / deklarasi |
|---|---|
| `main.dart`<br><sub>24 baris</sub> | Titik masuk aplikasi Flutter.<br>Widget: HomePage<br>Import: package:flutter/material.dart, package:go_router/go_router.dart<br>`class HomePage extends StatelessWidget` — Layar utama.<br>· `const HomePage({super.key})`<br>· `final String title = 'Home'`<br>· `Widget build(BuildContext context)`<br>`Future<void> main() async` |

### 5.9 `game`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `util.lua`<br><sub>13 baris</sub> | Utilitas game. Beberapa fungsi bantu.<br>Require: cjson<br>`function M.spawn(x, y)`<br><sub>+1 private/preview/lokal disembunyikan</sub> |

### 5.10 `ios`

#### `Sources/`

| File | Fungsi / deklarasi |
|---|---|
| `UserService.swift`<br><sub>21 baris</sub> | Layanan pengguna untuk iOS.<br>Import: Foundation<br>`final class UserService` — Mengambil data pengguna dari API.<br>· `var cache: [Int: String] = [:]`<br>· `init(session: URLSession)`<br>· `func fetchUser(id: Int) async throws -> String`<br>`enum Mode`<br>· `case light`<br>· `case dark`<br><sub>+2 private/preview/lokal disembunyikan</sub> |

### 5.11 `jvm`

#### `./`  — package `com.demo`

| File | Fungsi / deklarasi |
|---|---|
| `Service.scala`<br><sub>15 baris</sub> | Layanan Scala sederhana.<br>Import: scala.concurrent.Future<br>`trait UserRepo` — Repositori pengguna.<br>· `def find(id: Int): Future[Option[String]]`<br>`object Main extends App`<br>· `val name: String = "demo"`<br><sub>+1 private/preview/lokal disembunyikan</sub> |

### 5.12 `proto`

#### `./`  — package `demo.v1`

| File | Fungsi / deklarasi |
|---|---|
| `user.proto`<br><sub>15 baris</sub> | Definisi layanan pengguna.<br>`message User`<br>· `string id = 1`<br>· `repeated string tags = 2`<br>`enum Role { ROLE_UNKNOWN, ROLE_ADMIN }`<br>`service UserService`<br>· `rpc GetUser(GetUserRequest) returns (User)` |

### 5.13 `rails`

#### `app/models/`

| File | Fungsi / deklarasi |
|---|---|
| `user.rb`<br><sub>17 baris</sub> | Model pengguna.<br>`class User < ApplicationRecord` — Model pengguna.<br>· `ROLES = %w[admin user].freeze`<br>· `attr_accessor :nickname`<br>· `def full_name` — Nama lengkap.<br><sub>+1 private/preview/lokal disembunyikan</sub> |

#### `config/`

| File | Fungsi / deklarasi |
|---|---|
| `routes.rb`<br><sub>7 baris</sub> | Daftar route aplikasi Rails. |

### 5.14 `rust`

#### `src/`

| File | Fungsi / deklarasi |
|---|---|
| `lib.rs`<br><sub>35 baris</sub> | Layanan todo berbasis axum.<br>Crate: axum, serde<br>`pub const MAX_ITEMS: usize = 100`<br>`pub struct Todo`<br>· `pub id: u32`<br>`pub enum Status { Open, Done }`<br>`pub trait Repo`<br>· `fn find(&self, id: u32) -> Option<Todo>`<br>`impl Todo`<br>· `pub fn new(id: u32, title: &str) -> Self` — Buat todo baru.<br>`pub fn app() -> Router`<br><sub>+3 private/preview/lokal disembunyikan</sub> |

### 5.15 `scripts`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `deploy.sh`<br><sub>17 baris</sub> | Skrip deploy ke server.<br>export: APP_ENV, API_TOKEN=***<br>`notify()` — Kirim notifikasi.<br>`build()` |

### 5.16 `server`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `app.py`<br><sub>27 baris</sub> | Server Flask contoh.<br>`def list_items(limit: int = 10, offset: int = 0)  [GET /api/items]` — Daftar item.<br>`def create_item(name: str, price: float = 0.0)  [POST /api/items]` — Buat item baru.<br>`class Repo` — Penyimpanan sederhana.<br>· `def __init__(path: str)`<br>· `def load(key)` |

### 5.17 `svc`

#### `./`  — package `main`

| File | Fungsi / deklarasi |
|---|---|
| `main.go`<br><sub>47 baris</sub> | Server HTTP kecil untuk pengguna.<br>Import: fmt, net/http, github.com/gin-gonic/gin<br>`const Version = "1.0"`<br>`type User struct` — User adalah data pengguna.<br>· `ID int`<br>· `Name string`<br>`type Store interface` — Store menyimpan pengguna.<br>· `Get(id int) (*User, error)`<br>`func NewUser(name string) *User` — NewUser membuat pengguna baru.<br>`func (u *User) Greet(prefix string) string`<br><sub>+3 private/preview/lokal disembunyikan</sub> |

### 5.18 `tests`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `test_server.py`<br><sub>3 baris</sub> | 1 test: `test_list_items` |

### 5.19 `web`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `index.html`<br><sub>10 baris</sub> | Demo<br>JS inline (1 blok): fungsi boot |
| `server.js`<br><sub>20 baris</sub> | Ambil data cuaca.<br>`async function getWeather(city)` — Ambil data cuaca.<br>`sum = (a, b) =>`<br>`class Cache`<br>· `constructor(ttl)`<br>· `get(key)` |

### 5.20 `(root)`

#### `./`

| File | Fungsi / deklarasi |
|---|---|
| `Cargo.toml`<br><sub>12 baris</sub> | Cargo todo 0.1.0<br>edition=2021 |
| `Dockerfile`<br><sub>7 baris</sub> | Dockerfile (base: alpine:3.19)<br>stage: build←golang:1.22, #1←alpine:3.19<br>EXPOSE 8080<br>CMD ["/app"]<br>ENV/ARG: GOFLAGS<br>WORKDIR /src |
| `Gemfile`<br><sub>5 baris</sub> | Dependensi Ruby (Bundler) (2 paket)<br>ruby 3.2.0 |
| `Makefile`<br><sub>7 baris</sub> | Makefile (2 target)<br>target: build — Kompilasi semua, test |
| `README.md`<br><sub>4 baris</sub> | Sample |
| `docker-compose.yml`<br><sub>8 baris</sub> | Docker Compose (2 service)<br>service web: image=nginx:1.25, ports=8080:80<br>service api: build=./svc |
| `go.mod`<br><sub>8 baris</sub> | Go module example.org/svc<br>go 1.22 |
| `package.json`<br><sub>7 baris</sub> | Node package sample-web 1.0.0<br>scripts: start |
| `requirements.txt`<br><sub>3 baris</sub> | Dependensi Python (2 paket) |

---

## 7. Peta Pemanggilan Fungsi

Dokumen ini menunjukkan **di mana fungsi dipanggil** dan **di mana fungsi tujuan dideklarasikan**.

## Ringkasan

- Jumlah deklarasi fungsi: **42**
- Jumlah lokasi pemanggilan terdeteksi: **8**
- File yang memiliki pemanggilan: **5**

Format ringkas: satu baris per fungsi. Jalankan dengan `--call-graph full` untuk rincian per pemanggilan (pemanggil terdekat, kandidat deklarasi, tingkat kecocokan).

| Fungsi | Dideklarasikan di | Dipanggil dari |
|---|---|---|
| `Get()` | `svc/main.go:24` | `svc/main.go:37` |
| `Greet()` | `svc/main.go:32` | `svc/main.go:45` |
| `NewUser()` | `svc/main.go:28` | `svc/main.go:45` |
| `build()` | `flutter/lib/main.dart:11` | `flutter/lib/main.dart:12` |
| `build()` | `scripts/deploy.sh:11` | `scripts/deploy.sh:15` |
| `get()` | `web/server.js:14` | `web/server.js:17` |
| `new()` | `rust/src/lib.rs:23` | `rust/src/lib.rs:30` |
| `notify()` | `scripts/deploy.sh:7` | `scripts/deploy.sh:16` |

## Batasan analisis

- Pemanggilan non-Python (Kotlin/Java/JS/PHP/C/Go/Rust/C#/Swift/Dart/Ruby/Shell dan lainnya) adalah kandidat berdasarkan nama, bukan resolusi compiler.
- Overload atau nama fungsi yang sama dapat menghasilkan beberapa target.
- Pemanggilan melalui reflection, dependency injection, function reference, callback, atau dispatch dinamis mungkin tidak terdeteksi.
- Caller pada bahasa non-Python diperkirakan dari deklarasi fungsi terdekat sebelumnya.
- Ruby: hanya pemanggilan dengan tanda kurung; Shell: hanya pemanggilan di posisi perintah.
- Pemanggilan fungsi yang ditulis melalui reference seperti `::namaFungsi`, reflection, callback, atau dependency injection bisa tidak terdeteksi.
- Untuk kepastian target Kotlin, hasil perlu ditingkatkan dengan analisis simbol dari Kotlin compiler/IDE.
