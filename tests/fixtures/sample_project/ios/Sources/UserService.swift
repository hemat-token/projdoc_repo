// Layanan pengguna untuk iOS.
import Foundation

/// Mengambil data pengguna dari API.
final class UserService {
    private let baseURL = URL(string: "https://api.example.org/v2")!
    var cache: [Int: String] = [:]

    init(session: URLSession) {
        self.session = session
    }

    func fetchUser(id: Int) async throws -> String {
        return "x"
    }

    private func decode(_ data: Data) -> String { "" }
}

enum Mode { case light, dark }
