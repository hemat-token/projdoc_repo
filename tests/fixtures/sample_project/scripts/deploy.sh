#!/bin/bash
# Skrip deploy ke server.
export APP_ENV=production
export API_TOKEN=abc123

# Kirim notifikasi.
notify() {
  curl -X POST https://hooks.example.org/notify -d "$1"
}

build() {
  echo "build"
}

build
notify "selesai"
