--[[ Utilitas game.
  Beberapa fungsi bantu. ]]
local json = require("cjson")

-- Hitung jarak.
local function dist(a, b)
  return math.abs(a - b)
end

function M.spawn(x, y)
  return {x = x, y = y}
end
