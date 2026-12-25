-- PriceHead: what the pages with a table share (0.32.0): the name, a search, the filters, the table with its sorting and its
-- foot. A page says what its rows are; nothing here knows what they mean.
--
--   ns.ListPage(page, spec) -> fill
--     spec.title, spec.about, spec.hint (the search), spec.nothing (no row fits), spec.empty (there are no rows at all)
--     spec.filters = { { id =, label =, when = function(rows) -> show it } ... }, the first one is every row; spec.is(row, id)
--     spec.columns  of K.Table, each with by = function(row) -> a number, a text or nil (nil goes last); first = "up": what its
--                   first click does (else the largest first); turned = true: its arrow points the other way (a time: newest = least ago)
--     spec.sort     the id of the column it opens with; spec.sorted = true: the rows come in that order
--     spec.rows() -> every row, in the order equal ones keep; spec.name(row) -> what the search looks in
--     spec.cells(row) -> of K.Table; spec.foot(rows shown, narrowed) -> text, label, sum, color; narrowed = true: a filter or a search is on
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

-- The rows that fit, sorted: a new list.
local function choose(spec, rows, filter, text, sort, down)
  local out, place, by = {}, {}, nil
  local all, looked = spec.filters[1].id, fold(text:match("^%s*(.-)%s*$"))
  for i, row in ipairs(rows) do
    if (filter == all or spec.is(row, filter)) and (looked == "" or fold(spec.name(row)):find(looked, 1, true)) then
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
  local filter, text, sort, down = spec.filters[1].id, "", spec.sort, true
  local fill, last, list
  local choice = K.Choice(page, spec.filters)
  choice:SetPoint("TOPRIGHT", 0, -49)
  choice:Select(filter)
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
  mark()

  function fill()
    local rows = spec.rows()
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
    tab:SetMessage(#rows == 0 and spec.empty or #list == 0 and spec.nothing or nil)
    tab:SetFoot(spec.foot(list, filter ~= spec.filters[1].id or text:find("%S") ~= nil))
  end
  return fill
end

ns.ListPage = { build = build, choose = choose, fold = fold }
