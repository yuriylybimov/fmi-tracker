# Embedded libraries

Copied unchanged; loaded first by `FMITracker.toc` (LibStub, then LibAHTab). The tests run the addon on a fake of both
(`tests/run_tracker.py`) and load these real files once (`tests/test_sell_ui.py`, `test_the_real_libahtab_makes_the_tab`).

| Library | File | Source | Commit | Licence |
|---|---|---|---|---|
| LibAHTab-1-0 (minor 5) | `LibAHTab/LibAHTab.lua` | https://github.com/Auctionator/LibAHTab | `2ddbec58c8be37b2cd911bee7512d597e7dfdfe1` (2026-10-02, "Update for changed Forever constants") | MIT, `LibAHTab/LICENSE` (Copyright (c) 2022 plusmouse) |
| LibStub (minor 2) | `LibStub/LibStub.lua` | the copy in the same repository, `LibStub/LibStub.lua` (last changed in commit `1ab5ca32ae43aff866030dd4dc4a877f37aafcc6`) | `2ddbec58c8be37b2cd911bee7512d597e7dfdfe1` | Public Domain, `LibStub/LICENSE` |

Why LibAHTab: a tab added to the auction house with the standard `PanelTemplates_` functions taints the player's bags,
even in combat after leaving the auction house (https://github.com/Auctionator/LibAHTab/wiki/The-Issue).

To update: clone the repository, copy the two files, update the commit here, run the tests.
