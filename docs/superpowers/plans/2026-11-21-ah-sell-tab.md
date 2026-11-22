# Вкладка «Продаж із Watch» на аукціоні — план реалізації

> **Стан: призупинено 22.11.2026** на git-тегу `parked/sell-tab-2026-11-22` (повна вкладка з тестами); у робочій версії аддона її немає. Щоб повернути: ще треба зробити перевірки в грі (панель біля показу грошей, ширина таблиці, понад 100 предметів, свідчення `/fmit book` для ключів спорядження); відкладені дрібні зауваження з журналу SDD; з боку застосунку Data.lua v2 / списки (Task 2 плану) і пороги (Task 4); повернення = злити файли `Sell/` з тега назад поверх коду, який змінився відтоді.

> **Для агентів:** обов'язковий скіл: `superpowers:subagent-driven-development` (рекомендовано) або
> `superpowers:executing-plans`, задача за задачею. Кроки — чекбокси (`- [ ]`). Задачі в репозиторії застосунку
> (2, 4) — ще й скіл `wow-market-research` і правила `wowresearchmarket/CLAUDE.md`.

**Мета:** вкладка FMI на аукціоні: скан предметів Watch із сумок, картка з ціною, кількістю, строком, депозитом і
одним попередженням, кнопки Post / Skip; кожне виставлення персонажа — рядок `ap` у журналі.

**Архітектура:** аддон розкладається на модулі зі спільним простором імен (`local _, ns = ...`) і шиною подій;
нова частина — чисті функції ціни й попереджень (`Sell/Price.lua`), доступ до аукціону (`Sell/Book.lua`), черга
(`Sell/Queue.lua`), журнал виставлень (`Post.lua`) і екран (`Sell/UI.lua`, вкладка через LibAHTab). Застосунок
додає в `Data.lua` звичну ціну й фракцію будинку (формат 2).

**Стек:** Lua 5.1 (клієнт WoW), сучасний `C_AuctionHouse`, LibStub + LibAHTab (MIT); тести — Python `unittest` +
`lupa` проти фейку API (`tests/run_tracker.py`); застосунок — Python 3.15, PostgreSQL, pytest.

**Spec:** `docs/superpowers/specs/2026-11-21-ah-sell-tab-design.md` (читати разом із планом).

## Загальні обмеження

- Інтерфейси клієнта: `## Interface: 16001, 120105` (Forever, Retail). Аддон не залежить від інших аддонів.
- Виставлення (`PostItem` / `PostCommodity`) — лише з натиску гравця, одне виставлення на натиск.
- Строки: Forever `{2, 8, 24}` год, Retail `{12, 24, 48}` год. Ціни в мідяках; Retail — від 1 срібла, округлення
  вгору до срібла; Forever — від 1 мідяка, без округлення.
- Комісія аукціону: 5% на аукціоні фракції, 15% на нейтральному (гоблінському) — за фракцією аукціоніста
  (`UnitFactionGroup("npc")`, як у повному скані).
- Пороги — константи в одній таблиці `ns.Sell.T`: `MIN_USUAL = 0.70`, `CHEAP = 0.30`, `HIGH = 2.0`, `STALE_H = 6`,
  `BAIT_UNITS = 0.05`, `BAIT_GAP = 0.80`.
- Тексти англійською через `ns.L` (`Locale.lua`); жодного рядка інтерфейсу поза `ns.L`.
- Ніяких нових глобальних імен, крім уже наявних (`FMITrackerDB`, `FMITracker`, `SLASH_FMITRACKER1`) і прив'язок
  клавіш (`BINDING_HEADER_FMITRACKER`, `BINDING_NAME_FMITRACKER_POST`, `BINDING_NAME_FMITRACKER_SKIP`).
- Аддон: коміт на задачу в `fmi-tracker` (`vX.Y.Z: …` у `CHANGELOG.md` на релізі); тести —
  `python -m unittest discover -s tests -v`, усі зелені перед комітом. Застосунок — за `wowresearchmarket/CLAUDE.md`.
- Мета за часом: у грі до 1 грудня 2026; з 2 по 16 грудня великих замін немає.

## На що дивитися при рев'ю

1. **Сумки змінились між сканом і натиском** (продав вендору, переклав, використав) → картка «not in bags any
   more», Post неактивна; з'явилось більше — кількість не росте сама. Тест у задачі 6.
2. **Аукціон закрили посередині** скану чи черги → черга зупинена, жодного виставлення, наступне відкриття — новий
   скан. Тест у задачі 6.
3. **Ні конкурентів, ні звичної ціни** → ціна порожня, Post неактивна до введення ціни. Тест у задачі 3.
4. **Ціна, введена руками, — 0 або менше за мінімум гри** (Retail < 1s) → Post неактивна. Тест у задачі 3
   (`ns.Sell.ValidPrice`).
5. **Один товар у кількох стосах у різних слотах** → одне виставлення на всю кількість. Тест у задачі 6.
6. **Нейтральний аукціон або інша фракція** → комісія 15%, а для чужого будинку дані застосунку не
   використовуються. Тести в задачах 3 і 6.

---

### Task 0 (Задача 0): Перевірка в грі (одноразова, код не лишається)

**Файли:** змінюється `docs/superpowers/specs/2026-11-21-ah-sell-tab-design.md` (розділ «Результати перевірки»).

Виконує власник у Forever за командами, які дає виконавець (`/run`, `/dump`), з аукціоном відкритим. Виконавець
пише команди і записує результати; в аддон нічого не додається.

- [ ] **Крок 1:** порядок продажу товару при однаковій ціні: виставити 1 шт дешевого товару за ціною найнижчого
  лота, другим персонажем чи гравцем купити 1 шт; чий лот зник (`C_AuctionHouse.GetOwnedAuctions`). Результат:
  `LIFO = true | false`.
- [ ] **Крок 2:** `/run C_AuctionHouse.SendSearchQuery(C_AuctionHouse.MakeItemKey(2770), {}, false)` з макросу без
  кліку по UI і з `C_Timer.After(1, …)`: чи приходить `COMMODITY_SEARCH_RESULTS_UPDATED`; що повертає
  `C_AuctionHouse.IsThrottledMessageSystemReady()` між запитами (пауза).
- [ ] **Крок 3:** запит із кроку 2 одразу після відкриття аукціону, поки читається повний скан FMI: чи доходить
  відповідь і чи доводить скан до «scan done».
- [ ] **Крок 4:** після виставлення через вікно Blizzard — які події приходять (`/etrace` чи `/run` з
  `RegisterEvent` на `AUCTION_HOUSE_AUCTION_CREATED`, `OWNED_AUCTIONS_UPDATED`, `AUCTION_HOUSE_POST_WARNING`) і з якими
  аргументами.
- [ ] **Крок 5:** записати результати в дизайн, закомітити (`docs: in-game AH probe results`). Якщо
  `LIFO = false` — у задачі 3 товари теж ідуть «−1 мідяк»; якщо пошук без кліку не працює — зупинитись і
  повернутись до власника (дизайн тоді змінюється).

### Task 1 (Задача 1): Модулі без змін поведінки (0.14.2)

**Файли:**
- Створити: `Core.lua`, `Holdings.lua`, `Ledger.lua`, `Save.lua`, `Scan.lua`, `Disenchant.lua`, `Tooltip.lua`,
  `Slash.lua` (вміст переноситься з `FMITracker.lua` за розділами, що вже позначені в ньому коментарями)
- Видалити: `FMITracker.lua`
- Змінити: `FMITracker.toc` (список файлів у цьому порядку), `.pkgmeta`, `tests/run_tracker.py`
- Тест: `tests/test_addon.py`, `tests/test_modules.py`

**Інтерфейси:**
- Produces: `ns.On(event: string, fn(...))` — підписка на подію; обробники однієї події викликаються в порядку
  підписки (порядок `.toc`, далі порядок у файлі); `ns.DB()`, `ns.now()`, `ns.Log(kind, itemId, name, qty, a, b, c)`,
  `ns.safe(fn, ...)`, `ns.isVariant(link)`, `ns.appData()`, `ns.Scan.reading() -> boolean`; `FMITracker.*` для тестів
  лишається як є.

- [ ] **Крок 1: тести, що падають** у `tests/test_modules.py`:
  `test_toc_lists_every_lua_file_in_the_repo` (кожен `*.lua` поза `tests/` і `Libs/` є в `.toc`, і навпаки);
  `test_no_new_globals` (після `boot()` нових глобальних імен, крім списку з «Загальних обмежень», немає).
- [ ] **Крок 2:** `run_tracker.boot()` читає список файлів із `.toc` і виконує кожен як чанк з аргументами
  `("FMITracker", ns)` (один спільний `ns`), замість одного `FMITracker.lua`. Перевірка: нові тести падають, 64 старі
  ще зелені на старому файлі.
- [ ] **Крок 3:** розкласти код. Єдиний `OnEvent` у `Core.lua` викликає обробники з `ns.On`; для подій, які зараз
  обробляє кілька розділів (`MAIL_SHOW`, `MERCHANT_SHOW`, `BAG_UPDATE_DELAYED`, `PLAYER_LOGIN` тощо), порядок
  викликів той самий, що в нинішньому `if`-ланцюгу. `VERSION = "0.14.2"`.
- [ ] **Крок 4:** `python -m unittest discover -s tests -v` — усі 64 старі і 2 нові зелені.
- [ ] **Крок 5:** у грі (власник): `/reload` у Forever без помилок Lua, підказка з цінами, скан при відкритті
  аукціону, кнопка збереження біля пошти.
- [ ] **Крок 6:** коміт `0.14.2: the addon in modules, no change in the game`.

### Task 2 (Задача 2): Дані застосунку, формат 2 (репозиторій `wowresearchmarket`)

Виконується у вікні, погодженому з власником (там працює інша сесія); одна версія застосунку.

**Файли:**
- Змінити: `game_data.py` (`collect`, `render`, `add_variant`), `tracker.py` (`KINDS`)
- Тест: `tests/test_game_data.py`, `tests/test_tracker.py`

**Інтерфейси:**
- Produces (для аддона): `FMITrackerAppData.v = 2`; `.faction = "Alliance" | "Horde" | "Neutral"` (з
  `sources.house_faction` будинку); `items[id][7] = usual` (мідь, ціле, `history.stats(...)[key]['usual_14d']`; немає —
  `nil`); `vn[name][4] = usual`. Перші 6 полів `items` не змінюються.
- Produces (для застосунку): `tracker.KINDS` містить `'ap'`; рядки `ap` зберігаються в `tracker_log` і віддаються
  `tracker.entries`, на суми журналу угод **не** впливають (облік депозитів — окрема наступна задача).

- [ ] **Крок 1: тести, що падають:** `test_items_carry_the_usual_price_as_the_seventh_value`,
  `test_the_file_says_version_2_and_the_house_faction`, `test_suffix_variants_carry_their_usual_price`;
  `test_ap_lines_are_kept_and_do_not_change_the_ledger_sums`.
- [ ] **Крок 2:** реалізація; `uv run pytest tests/test_game_data.py tests/test_tracker.py` — зелені.
- [ ] **Крок 3:** повний набір перевірок з `CLAUDE.md` застосунку; запис у `CHANGELOG.md`; коміт `vNNN: game data v2
  (usual price, house faction); tracker keeps ap lines`; на Mac — за правилами бандла.
- [ ] **Крок 4:** після перезапуску застосунку `Data.lua` у `_forever_` має `["v"] = 2` і `["faction"] = "Horde"`.

### Task 3 (Задача 3): Ціна й попередження — чисті функції

**Файли:** створити `Sell/Price.lua` (у `.toc` після `Tooltip.lua`); тест `tests/test_sell_price.py`.

**Інтерфейси:**
- Consumes: результат задачі 0 (`LIFO`).
- Produces:
  - `ns.Sell.T` — пороги з «Загальних обмежень»; `ns.Sell.LIFO: boolean`.
  - `ns.Sell.Cut(faction: string) -> number` — 0.05 або 0.15 (`"Neutral"`).
  - `ns.Sell.Durations(edition: "forever"|"retail") -> {number}`.
  - `ns.Sell.Propose(book, ctx) -> {price=int|nil, alt=int|nil, reason=string}`, де
    `book = {commodity=bool, levels={{price=int, units=int, own=bool}, ...}}` (за зростанням ціни),
    `ctx = {usual=int|nil, edition=string}`; `reason`: `"match" | "undercut" | "own" | "bait" | "usual" | "none"`.
  - `ns.Sell.ValidPrice(price, edition) -> boolean`.
  - `ns.Sell.HoursToSell(book, price, qty, perDay) -> number|nil`.
  - `ns.Sell.Duration(hours: number|nil, edition) -> int`.
  - `ns.Sell.Net(price, qty, cut, deposit) -> int`.
  - `ns.Sell.Warnings(card) -> {{code=string, ...}, ...}` за важливістю; `card = {price, qty, usual, vendor, cut,
    deposit, book, perDay, duration, dataAge, ownUnits, ownPrice}`; коди: `"vendor"`, `"below_min"`, `"cheap"`,
    `"bait"`, `"slow"`, `"high"`, `"own"`, `"stale"`.
  - `ns.Sell.Blocking(code) -> boolean` — `true` для `"vendor"` і `"below_min"` (клавіша Post не виставляє).

- [ ] **Крок 1: тести, що падають** (значення в мідяках):
  - `test_commodity_matches_the_lowest_other_price_when_lifo`: рівні `{600,212}`, `{640,80}`, LIFO → `price=600`, `reason="match"`.
  - `test_commodity_undercuts_by_one_copper_without_lifo` → `599`, `"undercut"`.
  - `test_item_undercuts_by_one_copper`: не товар, `{1500,1}` → `1499`.
  - `test_own_lowest_lot_is_not_undercut`: `{600,20,own}`, `{640,80}` → `600`, `"own"`.
  - `test_bait_offers_the_next_level`: `{200,1}`, `{720,300}`, `{740,100}` → `price=719` (або `720` при LIFO), `alt=199`/`200`, `"bait"`.
  - `test_no_competition_takes_the_usual_price`: рівнів немає, `usual=740` → `740`, `"usual"`.
  - `test_no_competition_and_no_usual_gives_no_price` → `price=nil`, `"none"`.
  - `test_retail_price_rounds_up_to_silver_and_never_below_1s`: `Propose` на Retail дає `600 → 600`, `1499 → 1500`, `50 → 100`; `ValidPrice(99,"retail") == false`, `ValidPrice(1,"forever") == true`, `ValidPrice(0,"forever") == false`.
  - `test_cut_is_15_percent_at_the_neutral_house`: `Cut("Neutral") == 0.15`, `Cut("Horde") == 0.05`.
  - `test_durations_per_edition`: `{2,8,24}` / `{12,24,48}`; `Duration(5,"forever") == 8`, `Duration(30,"forever") == 24`, `Duration(nil,"forever") == 24`.
  - `test_hours_to_sell_counts_cheaper_units_first`: рівні `{600,212}`, `{640,80}`, ціна 600, qty 40, perDay 300 → `(212+40)/300*24 ≈ 20.16`.
  - `test_vendor_pays_more_is_the_first_warning`: price 21, qty 1, vendor 25, cut 0.05, deposit 0 → перший код `"vendor"`, `Blocking("vendor") == true`.
  - `test_below_min_uses_the_higher_of_vendor_and_70_percent_of_usual`: usual 1000, vendor 100, price 690 → `"below_min"`; price 700 → немає `"below_min"`.
  - `test_cheap_and_high_against_usual`: usual 1000: price 690 → `"cheap"` (30%+ нижче); price 2000 → `"high"`; 1999 → немає.
  - `test_slow_when_the_supply_outlasts_the_longest_duration`: `HoursToSell` > 24 (Forever) → `"slow"`.
  - `test_own_and_stale`: `ownUnits=20` → `"own"`; `dataAge=7*3600` → `"stale"`; без `usual` — немає `"below_min"`, `"cheap"`, `"high"`, `"stale"`.
- [ ] **Крок 2:** тести падають (`module Sell/Price.lua not found`).
- [ ] **Крок 3:** реалізація в `Sell/Price.lua`; приманка: найнижчий рівень < `BAIT_UNITS` усіх одиниць конкурентів
  **і** його ціна < `BAIT_GAP` × ціна наступного рівня.
- [ ] **Крок 4:** усі тести зелені. Коміт `Sell: price and warnings as pure functions`.

### Task 4 (Задача 4): Пороги на твоїх продажах (репозиторій `wowresearchmarket`, скрипт)

**Файли:** створити `scripts/sell_rules_check.py`; без змін коду застосунку (скрипт лише читає базу).

**Інтерфейси:** `uv run scripts/sell_rules_check.py forever <house>` друкує для кожного власного продажу (`as`) ціну
за одиницю, звичну ціну на день продажу (з `item_days` — та сама зважена медіана, що `usual_14d`, але до дня продажу)
і мінімальну ціну знімка, найближчого до продажу; підсумок — частка продажів, на яких спрацювали б `below_min`,
`cheap`, `high` за порогами з аргументів (`--min 0.70 --cheap 0.30 --high 2.0` за замовчуванням).

- [ ] **Крок 1:** тест `tests/test_sell_rules_check.py::test_shares_on_a_small_fixture` на `fmi_test` (3 продажі, відомі частки).
- [ ] **Крок 2:** реалізація; тест зелений; коміт за правилами застосунку.
- [ ] **Крок 3:** запуск на Mac (власник) на справжній базі; результат і рішення про пороги — у дизайн (розділ
  «Результати перевірки»). Поріг, що спрацьовує на більшості продажів, змінюється в `ns.Sell.T` до релізу.

### Task 5 (Задача 5): Книга лотів із живого аукціону

**Файли:** створити `Sell/Book.lua`; змінити `tests/run_tracker.py` (фейк `C_AuctionHouse`: `MakeItemKey`,
`SendSearchQuery`, `GetCommoditySearchResultsQuantity`, `GetNumCommoditySearchResults`,
`GetCommoditySearchResultInfo`, `GetNumItemSearchResults`, `GetItemSearchResultInfo`, `QueryOwnedAuctions`,
`GetOwnedAuctions`, `IsThrottledMessageSystemReady`, `GetItemCommodityStatus`, події); тест `tests/test_sell_book.py`.

**Інтерфейси:**
- Consumes: `ns.On`, `ns.Scan.reading()`.
- Produces: `ns.Book.Request(itemKey, cb(book|nil, err))` — у черзі запитів, по одному, з повагою до
  `IsThrottledMessageSystemReady` і без старту, поки `ns.Scan.reading()`; `book` — формат із задачі 3, свої лоти
  позначені `own=true` (за `GetOwnedAuctions`); `book.at = ns.now()`. `ns.Book.Cancel()` — очистити чергу (аукціон
  закрито).

- [ ] **Крок 1: тести, що падають:** `test_commodity_levels_are_sorted_and_own_lots_marked`,
  `test_item_results_use_the_full_item_key` (інший суфікс не потрапляє в книгу), `test_requests_wait_for_the_throttle`,
  `test_no_request_while_the_full_scan_is_reading`, `test_closing_the_auction_house_cancels_pending_requests` (cb з
  `err="closed"`).
- [ ] **Крок 2–4:** реалізація; тести зелені; коміт `Sell: order book of one item from the live auction house`.

### Task 6 (Задача 6): Черга продажу

**Файли:** створити `Sell/Queue.lua`; тест `tests/test_sell_queue.py`.

**Інтерфейси:**
- Consumes: `ns.Book.Request/Cancel`, `ns.Sell.*`, `ns.appData()`, `FMITrackerDB.sell` (ціна вендора з гри).
- Produces:
  - `ns.Queue.Build() -> {entry, ...}`: предмети з `appData().watch` у сумках персонажа, які можна продати
    (`C_Item.IsBound` = false і `GetItemCommodityStatus` ≠ невідомо); товар — один запис на всю кількість з усіх
    слотів; не товар чи варіант — запис на кожну річ; порядок — за `Net` запропонованої ціни, від більшої.
    `entry = {itemKey, itemId, name, qty, locations={ItemLocation,...}, commodity, variantName|nil}`.
  - `ns.Queue.Start()`, `ns.Queue.Current() -> card|nil` (`card` — формат із задачі 3 плюс `entry`, `proposal`,
    `warnings`, `state`), `ns.Queue.Set(field, value)` (`"price"`, `"qty"`, `"duration"` — перераховує попередження й
    депозит), `ns.Queue.Post(fromKey: boolean)`, `ns.Queue.Skip()`, `ns.Queue.Summary() -> {posted, gold, deposit,
    skipped}`; колбек `ns.Queue.onChange(fn)` для екрана.
  - Для варіанта звична ціна — `appData().vn[variantName][4]`, `perDay` немає.
  - Звична ціна й `perDay` — з `appData()` лише коли `appData().faction` = фракція аукціоніста (або `appData().v < 2`
    — тоді без звичної ціни); інакше `card.otherHouse = true`.

- [ ] **Крок 1: тести, що падають:**
  - `test_queue_is_watch_items_in_bags_ordered_by_what_they_bring`;
  - `test_bound_items_and_bank_are_left_out`;
  - `test_a_commodity_in_two_stacks_is_one_post_of_the_total` (фейк `PostCommodity` отримує qty = сума);
  - `test_each_gear_piece_is_its_own_card_with_its_full_key`;
  - `test_post_by_key_does_nothing_on_a_blocking_warning` (`Post(true)` при `"vendor"` → жодного виклику `Post*`; `Post(false)` → виклик);
  - `test_items_gone_from_bags_disable_post` (`state="gone"`, `Post` нічого не робить);
  - `test_closing_the_auction_house_stops_the_queue_without_posting`;
  - `test_old_book_is_requested_again_when_its_card_opens` (`book.at` старший за 60 с → новий `Request`);
  - `test_other_house_data_is_not_used` (фракція даних `"Alliance"`, аукціоніст `"Horde"` → `usual=nil`, `otherHouse=true`; аукціоніст `"Neutral"` → `cut=0.15`);
  - `test_summary_counts_posted_gold_deposit_and_skipped`.
- [ ] **Крок 2–4:** реалізація (депозит — `C_AuctionHouse.CalculateCommodityDeposit` / `CalculateItemDeposit`);
  тести зелені; коміт `Sell: the queue from Watch items in bags to Post or Skip`.

### Task 7 (Задача 7): Рядок `ap` для кожного виставлення

Не залежить від задач 3–6: можна паралельно з ними.

**Файли:** створити `Post.lua`; змінити `docs/FORMAT.md` (тип `ap`), `README.md` (що записується); тест
`tests/test_post_log.py`.

**Інтерфейси:**
- Consumes: результат задачі 0, крок 4 (події після виставлення); `ns.Log`.
- Produces: рядок `ts|ap|itemId|name|qty|unitPrice|deposit|hours|character` після підтвердження гри; джерело —
  `hooksecurefunc(C_AuctionHouse, "PostItem"/"PostCommodity", …)` (аргументи) + подія підтвердження; без
  підтвердження за 10 с — нічого не пишеться.

- [ ] **Крок 1: тести, що падають:** `test_a_confirmed_commodity_post_is_one_ap_line`,
  `test_a_post_through_the_blizzard_window_is_logged_too` (виклик `PostItem` не з FMI),
  `test_a_post_the_game_refused_is_not_logged`, `test_retail_hours_are_12_24_48_and_forever_2_8_24`.
- [ ] **Крок 2–4:** реалізація; тести зелені; коміт `Post: every auction you post is an ap line (deposit, price, duration)`.

### Task 8 (Задача 8): Екран — вкладка FMI

**Файли:** створити `Libs/LibStub/LibStub.lua`, `Libs/LibAHTab/LibAHTab.lua` (+ `LICENSE` кожної, з
`github.com/Auctionator/LibAHTab`), `Locale.lua`, `Sell/UI.lua`, `Bindings.xml`; змінити `FMITracker.toc`
(`Libs/…` першими, `Locale.lua` після `Core.lua`), `.pkgmeta` (Libs не ігноруються); тест `tests/test_sell_ui.py`.

**Інтерфейси:**
- Consumes: `ns.Queue.*`, `ns.Sell.Blocking`, `ns.L`.
- Produces: вкладка `"FMI"` через `LibAHTab:CreateTab("FMITrackerSell", frame, "FMI")` при
  `PLAYER_INTERACTION_MANAGER_FRAME_SHOW` з `Enum.PlayerInteractionType.Auctioneer`; глобальні функції прив'язок не
  потрібні — `Bindings.xml` викликає `FMITracker.sellPost()` і `FMITracker.sellSkip()`.

Вигляд і склад — як ескіз у дизайні: черга рядками зверху, картка знизу (рівні ціни до 5, рядок даних застосунку,
поля кількості, ціни — `MoneyInputFrameTemplate` — і строку з депозитом, «you get», одне речення попередження з
іконкою «i» для решти, кнопки Post/Skip). Тексти попереджень — у `ns.L` за кодами задачі 3. Кнопка Post: звичайна;
з попередженням — жовта; з `Blocking` — «Post anyway»; без ціни чи `ValidPrice = false` — неактивна. Стани вкладки:
немає даних застосунку / Watch порожній / жодного предмета Watch у сумках — одне речення.

- [ ] **Крок 1: тести, що падають** (фейк віджетів записує тексти й стан кнопок):
  `test_tab_is_created_once_when_the_auction_house_opens`, `test_card_shows_one_warning_and_the_rest_behind_i`,
  `test_post_button_states` (звичайна / жовта / «Post anyway» / неактивна), `test_empty_states_say_what_to_do`,
  `test_every_visible_string_comes_from_the_locale_table`.
- [ ] **Крок 2–4:** реалізація; тести зелені; коміт `Sell: the FMI tab at the auction house`.
- [ ] **Крок 5:** у грі (власник), Forever і Retail: вкладка, скан, Post/Skip на товарі й спорядженні, клавіші, бій і
  сумки після аукціону без помилки блокування; знімок екрана вкладки для перевірки вигляду.

### Task 9 (Задача 9): Реліз 0.15.0

**Файли:** змінити `CHANGELOG.md`, `README.md` (розділ «Selling from Watch», рядок «never posts» → що саме і як),
`FMITracker.toc` (`## Version: 0.15.0`), заголовок `Core.lua`.

- [ ] **Крок 1:** рев'ю окремим агентом, який не бачив роботи: diff від `73ccfa0`, дизайн, план, «На що дивитися при
  рев'ю»; лише читання. Кожна знахідка — тест, що падає, виправлення, позначка в плані.
- [ ] **Крок 2:** перевірки з дизайну «Перевірки в грі перед релізом» — усі пройдені (власник, Forever і Retail).
- [ ] **Крок 3:** повний набір тестів зелений; коміт `0.15.0: sell from Watch at the auction house`; тег `v0.15.0`
  (робить реліз на GitHub через `release.yml`).
- [ ] **Крок 4:** позначити в плані «Зроблено» з відхиленнями; оновити `docs/STATE.md` застосунку (рядок FMI Tracker)
  за його правилами.

## Порядок і паралельність

0 → 1 → (2 у погодженому вікні застосунку) ‖ (3 → 5 → 6) ‖ 7 → 8 → 4 (пороги до релізу) → 9. Задачі 3, 5 і 7 мають
окремі файли й тести — можна вести паралельними агентами після задачі 1; кожен агент чіпає лише свої файли, а
`tests/run_tracker.py` (спільний фейк) змінює лише задача 5, задача 7 додає свої фейки в тест.
