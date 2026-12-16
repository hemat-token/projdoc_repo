import unittest

from projdoc.scanner import analyze_file, is_test_path, walk_project

from .helpers import FIXTURE, default_opts

OPTS = default_opts()


def info(rel):
    return analyze_file(FIXTURE, rel, OPTS)


def names(fi):
    return [d.name for d in fi.decls]


class Scanner(unittest.TestCase):
    def test_walk_ignores_node_modules(self):
        paths = walk_project(FIXTURE, [], set())
        self.assertIn("server/app.py", paths)
        self.assertFalse(any(p.startswith("node_modules") for p in paths))

    def test_exclude_glob(self):
        paths = walk_project(FIXTURE, ["web"], set())
        self.assertFalse(any(p.startswith("web/") for p in paths))

    def test_is_test_path(self):
        self.assertTrue(is_test_path("src/test/FooTest.kt"))
        self.assertTrue(is_test_path("tests/x.py"))
        self.assertFalse(is_test_path("src/main/Foo.kt"))

    def test_test_file_flagged(self):
        self.assertTrue(info("tests/test_server.py").is_test)


class Kotlin(unittest.TestCase):
    def setUp(self):
        self.fi = info("app/src/main/kotlin/com/example/App.kt")

    def test_package_and_decls(self):
        self.assertEqual(self.fi.package, "com.example")
        for n in ("ApiService", "User", "Screen", "AppNav", "BASE_URL"):
            self.assertIn(n, names(self.fi))

    def test_nav_routes(self):
        paths = {r.path for r in self.fi.routes if r.kind == "nav"}
        self.assertEqual(paths, {"home", "profile/{id}"})

    def test_retrofit_apis(self):
        got = {(a.method, a.url) for a in self.fi.apis if a.kind == "retrofit"}
        self.assertEqual(got, {("GET", "users/{id}"), ("POST", "auth/login")})

    def test_kdoc_becomes_description(self):
        self.assertEqual(self.fi.desc_auto, "Layanan API utama aplikasi.")


class Python(unittest.TestCase):
    def test_flask_routes_and_signature(self):
        fi = info("server/app.py")
        self.assertEqual({(r.method, r.path) for r in fi.routes},
                         {("GET", "/api/items"), ("POST", "/api/items")})
        sig = next(d.sig for d in fi.decls if d.name == "list_items")
        self.assertIn("limit", sig)
        self.assertIn("Repo", names(fi))


class JavaScript(unittest.TestCase):
    def test_express_routes_and_secret_masking(self):
        fi = info("web/server.js")
        self.assertEqual({r.path for r in fi.routes}, {"/health", "/api/login"})
        self.assertTrue(fi.apis)
        self.assertTrue(all("SECRET123" not in a.url for a in fi.apis))


class Others(unittest.TestCase):
    def test_php(self):
        fi = info("api/index.php")
        self.assertIn("UserController", names(fi))
        self.assertTrue(any("Tabel DB: users" in e for e in fi.extras))

    def test_arduino(self):
        fi = info("firmware/main.ino")
        self.assertEqual(len(fi.entry), 2)
        self.assertEqual([(r.method, r.path) for r in fi.routes], [("GET", "/")])

    def test_html_inline_js(self):
        fi = info("web/index.html")
        self.assertTrue(any("boot" in e for e in fi.extras))

    def test_sql(self):
        fi = info("db/schema.sql")
        self.assertEqual(len([e for e in fi.extras if e.startswith("TABLE")]), 2)

    def test_requirements_and_package_json(self):
        self.assertEqual(info("requirements.txt").deps["requirements"], ["flask", "requests"])
        self.assertEqual(info("package.json").deps["dependencies"], ["express"])

    def test_gradle(self):
        deps = info("app/build.gradle.kts").deps["root"]
        self.assertTrue(any("retrofit" in d for d in deps))


class MoreLanguages(unittest.TestCase):
    def test_go(self):
        fi = info("svc/main.go")
        self.assertEqual(fi.package, "main")
        for n in ("User", "Store", "NewUser", "Greet", "main", "Version"):
            self.assertIn(n, names(fi))
        self.assertEqual({(r.method, r.path) for r in fi.routes}, {("GET", "/users/{id}"), ("POST", "/login")})
        self.assertEqual(len(fi.entry), 1)
        self.assertTrue(any("apiKey = ***" in d.sig for d in fi.decls))
        self.assertEqual(len([a for a in fi.apis if "ping" in a.url]), 1)  # tidak ganda (url + http-call)

    def test_rust(self):
        fi = info("rust/src/lib.rs")
        for n in ("Todo", "Status", "Repo", "new", "app", "MAX_ITEMS"):
            self.assertIn(n, names(fi))
        self.assertEqual({(r.method, r.path) for r in fi.routes}, {("GET", "/todos"), ("POST", "/todos")})
        self.assertIn("test", next(d.flags for d in fi.decls if d.name == "it_works"))
        self.assertTrue(next(d.hidden for d in fi.decls if d.name == "secret"))
        self.assertEqual(fi.desc_auto, "Layanan todo berbasis axum.")

    def test_csharp(self):
        fi = info("dotnet/Controllers/UsersController.cs")
        self.assertEqual(fi.package, "Demo.Controllers")
        for n in ("UsersController", "List", "Create", "Name", "Role"):
            self.assertIn(n, names(fi))
        self.assertEqual({(r.method, r.path) for r in fi.routes}, {("GET", "/api/Users/list"), ("POST", "/api/Users")})

    def test_swift(self):
        fi = info("ios/Sources/UserService.swift")
        for n in ("UserService", "fetchUser", "init", "Mode", "light", "dark"):
            self.assertIn(n, names(fi))
        self.assertTrue(next(d.hidden for d in fi.decls if d.name == "decode"))

    def test_dart(self):
        fi = info("flutter/lib/main.dart")
        for n in ("HomePage", "build", "main"):
            self.assertIn(n, names(fi))
        self.assertEqual([(r.kind, r.path) for r in fi.routes], [("nav", "/home")])
        self.assertTrue(any(e.startswith("Widget: HomePage") for e in fi.extras))
        self.assertEqual(len(fi.entry), 1)

    def test_ruby(self):
        fi = info("rails/app/models/user.rb")
        for n in ("User", "full_name", "ROLES", "nickname"):
            self.assertIn(n, names(fi))
        self.assertTrue(next(d.hidden for d in fi.decls if d.name == "secret_token"))
        self.assertFalse(next(d.hidden for d in fi.decls if d.name == "full_name"))
        routes = {(r.method, r.path) for r in info("rails/config/routes.rb").routes}
        self.assertEqual(routes, {("GET", "/health"), ("POST", "/login"), ("RESOURCES", "/users")})

    def test_shell(self):
        fi = info("scripts/deploy.sh")
        self.assertEqual(names(fi), ["notify", "build"])
        self.assertEqual(fi.desc_auto, "Skrip deploy ke server.")
        self.assertTrue(any("API_TOKEN=***" in e for e in fi.extras))

    def test_scala_lua_proto(self):
        sc = info("jvm/Service.scala")
        self.assertEqual(sc.package, "com.demo")
        for n in ("UserRepo", "find", "Main", "helper"):
            self.assertIn(n, names(sc))
        self.assertEqual(len(sc.entry), 1)
        lua = info("game/util.lua")
        self.assertEqual(names(lua), ["dist", "M.spawn"])
        self.assertTrue(lua.desc_auto.startswith("Utilitas game."))
        pb = info("proto/user.proto")
        self.assertEqual([(r.method, r.path) for r in pb.routes], [("RPC", "/demo.v1.UserService/GetUser")])
        self.assertIn("ROLE_ADMIN", next(d.sig for d in pb.decls if d.name == "Role"))

    def test_build_and_config_files(self):
        self.assertEqual(info("go.mod").deps["require"], ["github.com/gin-gonic/gin v1.9.1"])
        cargo = info("Cargo.toml")
        self.assertEqual(cargo.deps["dependencies"], ["axum", "serde"])
        self.assertEqual(info("Gemfile").deps["gems"], ["rails", "pg"])
        self.assertTrue(any(e.startswith("EXPOSE 8080") for e in info("Dockerfile").extras))
        self.assertTrue(any("target: build" in e for e in info("Makefile").extras))
        self.assertEqual(len([e for e in info("docker-compose.yml").extras if e.startswith("service ")]), 2)
        self.assertEqual(info(".github/workflows/ci.yml").desc_auto, "GitHub Actions: CI")


class ServerFrameworks(unittest.TestCase):
    def analyze(self, name, code):
        import tempfile
        from pathlib import Path
        from projdoc.scanner import analyze_file
        with tempfile.TemporaryDirectory() as d:
            Path(d, name).write_text(code, encoding="utf-8")
            return analyze_file(Path(d), name, default_opts())

    def test_spring_mvc_with_class_prefix(self):
        fi = self.analyze("U.java", """package demo;
@RestController
@RequestMapping("/api/users")
public class U {
    @GetMapping("/{id}")
    public User get(@PathVariable int id) { return null; }

    @PostMapping
    public User create(@RequestBody User u) { return u; }

    @RequestMapping(value = "/search", method = RequestMethod.GET)
    public List<User> search() { return null; }
}
""")
        self.assertEqual(fi.error, "")
        self.assertEqual([(r.method, r.path, r.target) for r in fi.routes],
                         [("GET", "/api/users/{id}", "get"), ("POST", "/api/users", "create"),
                          ("GET", "/api/users/search", "search")])
        self.assertNotIn("demo", [d.name for d in fi.decls])

    def test_kotlin_spring_and_ktor(self):
        fi = self.analyze("K.kt", """@RestController
@RequestMapping("/v2")
class K {
    @DeleteMapping("/items/{id}")
    fun remove(@PathVariable id: Int) {}
}

fun Application.module() {
    routing {
        get("/health") { call.respond("ok") }
        route("/api") {
            post("/login") { }
        }
    }
}
""")
        self.assertEqual({(r.method, r.path) for r in fi.routes},
                         {("DELETE", "/v2/items/{id}"), ("GET", "/health"), ("POST", "/api/login")})


if __name__ == "__main__":
    unittest.main()
