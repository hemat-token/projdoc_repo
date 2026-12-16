// Titik masuk aplikasi Flutter.
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

/// Layar utama.
class HomePage extends StatelessWidget {
  const HomePage({super.key});

  final String title = 'Home';

  @override
  Widget build(BuildContext context) {
    return Text(title);
  }
}

final router = GoRouter(routes: [
  GoRoute(path: '/home', builder: (c, s) => const HomePage()),
]);

Future<void> main() async {
  runApp(const HomePage());
}
