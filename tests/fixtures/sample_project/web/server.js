const express = require('express');
const app = express();

/** Ambil data cuaca. */
async function getWeather(city) {
  const r = await fetch("https://api.weather.test/v2/now?city=" + city + "&apikey=SECRET123");
  return r.json();
}

const sum = (a, b) => a + b;

class Cache {
  constructor(ttl) { this.ttl = ttl; }
  get(key) { return key; }
}

app.get('/health', (req, res) => res.send('ok'));
app.post('/api/login', (req, res) => res.send('ok'));
module.exports = { getWeather, sum, Cache };
