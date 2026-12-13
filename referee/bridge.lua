-- Lockstep bridge: MAME (system nes) runs only when the referee says so. Commands arrive on stdin, one per line;
-- replies go to stdout prefixed "@@ ". Blocking on stdin inside frame_done pauses the emulated machine.
-- run N MASK : hold joypad 1 buttons for N frames. MASK bits: 1 A, 2 B, 4 Select, 8 Start, 16 Up, 32 Down, 64 Left, 128 Right
-- frame FILE : screen pixels (BGRA); ram FILE : the 2 KB of work RAM ($0000-$07FF); save/load NAME; quit
local m = manager.machine
local fields = {}
for _, p in pairs(m.ioport.ports) do for name, f in pairs(p.fields) do fields[name] = f end end
local names = {"P1 A", "P1 B", "P1 Select", "P1 Start", "P1 Up", "P1 Down", "P1 Left", "P1 Right"}
local function apply(mask)
  for i, n in ipairs(names) do fields[n]:set_value(((mask >> (i - 1)) & 1) ~= 0 and 1 or 0) end
end
local space = m.devices[":maincpu"].spaces["program"]
local remaining = 0
local function reply(s) io.stdout:write("@@ " .. s .. "\n"); io.stdout:flush() end
local function words(line) local t = {} for w in line:gmatch("%S+") do t[#t+1] = w end return t end
local function command_loop()
  while true do
    local line = io.stdin:read("l")
    if line == nil then m:exit(); return end
    local w = words(line)
    local cmd = w[1]
    if cmd == "run" then
      remaining = tonumber(w[2]); apply(tonumber(w[3])); return
    elseif cmd == "frame" then
      local px, wd, h = m.screens[":screen"]:pixels()
      local fh = io.open(w[2], "wb"); fh:write(px); fh:close()
      reply("frame " .. wd .. " " .. h)
    elseif cmd == "ram" then
      local fh = io.open(w[2], "wb"); fh:write(space:read_range(0x0000, 0x07ff, 8)); fh:close()
      reply("ram")
    elseif cmd == "save" then m:save(w[2]); reply("save")
    elseif cmd == "load" then m:load(w[2]); remaining = 0; reply("load")
    elseif cmd == "quit" then m:exit(); return
    else reply("error unknown " .. tostring(cmd)) end
  end
end
emu.register_frame_done(function()
  if remaining > 0 then remaining = remaining - 1 end
  if remaining == 0 then reply("ready " .. tostring(m.screens[":screen"]:frame_number())); command_loop() end
end)
