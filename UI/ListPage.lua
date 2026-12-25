-- PriceHead: what the pages with a table share (0.32.0): the name, a search, the filters, the table with its sorting and its
-- foot. A page says what its rows are; nothing here knows what they mean.
--
--   ns.ListPage.build(page, spec) -> fill, reset (the search, the filter and the sorting it opens with), home (the first place)
--     spec.title, spec.about, spec.hint (the search), spec.nothing (no row fits), spec.empty (nothing to show, and nothing is looked for;
--                   a text, or function(place, seen) -> text)
--     spec.places = { { id =, label =, when = function() -> show it } ... }: what the page lists one at a time, a choice beside the title;
--                   it opens with the first. nil: one place, no choice
--     spec.filters = { { id =, label =, when = function(rows) -> show it } ... }, the first one is what it opens with; spec.is(row, id)
--     spec.columns  of K.Table, each with by = function(row) -> a number, a text or nil (nil goes last); first = "up": what its
--                   first click does (else the largest first); turned = true: its arrow points the other way (a time: newest = least ago)
--     spec.sort     the id of the column it opens with; spec.sorted = true: the rows come in that order
--     spec.rows(place) -> every row, in the order equal ones keep[, seen: whatever spec.empty and spec.foot want to know]; spec.name(row) -> what the search looks in
--     spec.tip(row) -> what ns.Window.tip shows over the icon and the name; nil: nothing
--     spec.cells(row) -> of K.Table; spec.foot(rows shown, narrowed, place, seen) -> text, label, sum, color; narrowed = true: a filter or a search is on
local _, ns = ...
local K = ns.Kit

-- Small letters: lower() is for a to z alone, and what it does to other bytes is up to the computer. Cyrillic and the Latin letters with marks are two bytes each
local folded = {}                      -- a log has thousands of rows and a few hundred names
local function fold(name)
  if folded[name] then return folded[name] end
  local text = name:gsub("[A-Z]", string.lower):gsub("\195([\128-\150\152-\158])", function(c) return "\195" .. string.char(c:byte() + 32) end)
  text = text:gsub("\208([\144-\175])", function(c)
    local b = c:byte()
    return b < 160 and "\208" .. string.char(b + 32) or "\209" .. string.char(b - 32)
  end)
  folded[name] = text:gsub("\208\129", "\209\145")
  return folded[name]
end

-- Does a word of the name begin with `typed`? A word begins after a space or a sign; "Hyjal's" is one word.
local function begins(name, typed)
  local at = name:find(typed, 1, true)
  while at do
    local before = at > 1 and name:sub(at - 1, at - 1) or " "
    if before:byte() < 128 and not before:find("[%w']") then return true end
    at = name:find(typed, at + 1, true)
  end
  return false
end

-- What a search finds: every typed word, in any order, begins a word of the name: "fel" is Felcloth and Pressed Felt Robe, not
-- Lifeless. When no row at all is found so, whatever the filter, the words are looked for anywhere. nil: nothing is looked for
local function finder(spec, rows, text)
  local words = {}
  for word in fold(text):gmatch("%S+") do words[#words + 1] = word end
  if #words == 0 then return nil end
  local function by(has)
    local known = {}                                     -- a log has thousands of rows and a few hundred names
    return function(row)
      local name = spec.name(row)
      if known[name] == nil then
        known[name] = true
        for _, word in ipairs(words) do
          if not has(fold(name), word) then known[name] = false; break end
        end
      end
      return known[name]
    end
  end
  local fits = by(begins)
  for _, row in ipairs(rows) do if fits(row) then return fits end end
  return by(function(name, word) return name:find(word, 1, true) ~= nil end)
end

-- The rows that fit, sorted: a new list.
local function choose(spec, rows, filter, text, sort, down)
  local out, place, by, fits = {}, {}, nil, finder(spec, rows, text)
  for i, row in ipairs(rows) do
    if spec.is(row, filter) and (not fits or fits(row)) then
      out[#out + 1], place[row] = row, i
    end
  end
  if spec.sorted and sort == spec.sort and down then return out end
  for _, c in ipairs(spec.columns) do if c.id == sort then by = c.by end end
  local value = {}
  for _, row in ipairs(out) do value[row] = by(row) end
  table.sort(out, function(a, b)
    local x, y = value[a], value[b]
    if x ~= y then
      if x == nil or y == nil then return y == nil end
      if down then return x > y end
      return x < y
    end
    return place[a] < place[b]
  end)
  return out
end

local loads = 0                         -- a name that has come late is looked in and sorted anew
ns.On("ITEM_DATA_LOAD_RESULT", function() loads = loads + 1 end)

local function build(page, spec)
  K.Label(page, 17.5, "white", spec.title, "medium"):SetPoint("LEFT", page, "TOPLEFT", 0, -11)
  K.Label(page, 12.5, "faint", spec.about):SetPoint("LEFT", page, "TOPLEFT", 0, -29)
  local filter, text, sort, down                       -- reset() below sets them
  local fill, last, list
  local place, places = nil, nil
  local choice = K.Choice(page, spec.filters)
  choice:SetPoint("TOPRIGHT", 0, -49)
  if spec.places then
    places = K.Choice(page, spec.places)
    places:SetPoint("TOPRIGHT", 0, -4)
  end
  local search = K.Search(page, spec.hint)
  search:SetPoint("TOPLEFT", 0, -49)
  search:SetPoint("RIGHT", choice, "LEFT", -12, 0)
  local tab = K.Table(page, spec.columns)
  tab:SetPoint("TOPLEFT", 0, -90)
  tab:SetPoint("BOTTOMRIGHT")

  local function again()
    ns.safe(fill)
    tab:Top()
  end
  function choice.onSelect(id) filter = id; again() end
  if places then function places.onSelect(id) place = id; again() end end
  function search.onChange(typed) text = typed; again() end
  local function mark()
    for _, c in ipairs(spec.columns) do
      if c.id == sort then
        local points = down
        if c.turned then points = not points end
        tab:SetSort(sort, points)
      end
    end
  end
  function tab.onSort(id)
    if id == sort then down = not down
    else
      for _, c in ipairs(spec.columns) do if c.id == id then sort, down = id, c.first ~= "up" end end
    end
    mark()
    again()
  end
  local function home()
    if not places then return end
    place = spec.places[1].id
    places:Select(place)
    for _, p in ipairs(spec.places) do if p.when then places:Offer(p.id, p.when() and true or false) end end
    tab:Top()
  end
  local function reset()
    filter, text, sort, down = spec.filters[1].id, "", spec.sort, true
    choice:Select(filter)
    home()
    search:Clear()
    mark()
    tab:Top()
  end
  function tab.onTip(anchor, i) ns.Window.tip(anchor, i and spec.tip and spec.tip(list[i]) or nil) end
  reset()

  function fill()
    local rows, seen = spec.rows(place)
    for _, f in ipairs(spec.filters) do
      if f.when then
        local there = f.when(rows) and true or false
        if not there and filter == f.id then
          filter = spec.filters[1].id
          choice:Select(filter)
        end
        choice:Offer(f.id, there)
      end
    end
    local asked = table.concat({ filter, sort, tostring(down), loads, text }, "\n")
    if rows ~= last or list.asked ~= asked then              -- the same rows and the same question: the same list
      last, list = rows, choose(spec, rows, filter, text, sort, down)
      list.asked = asked
    end
    tab:SetRows(#list, function(i) return spec.cells(list[i]) end)
    local narrowed = filter ~= spec.filters[1].id or text:find("%S") ~= nil
    tab:SetMessage(#list == 0 and (narrowed and #rows > 0 and spec.nothing or type(spec.empty) == "function" and spec.empty(place, seen) or spec.empty) or nil)
    tab:SetFoot(spec.foot(list, narrowed, place, seen))
  end
  return fill, reset, home
end

ns.ListPage = { build = build, choose = choose, fold = fold }
