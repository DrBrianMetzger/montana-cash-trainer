# CoinPoker High Stakes import workflow

The package starts with the 411-hand Two Plus Two sample. It uses the Python 3.10+ standard library. Run the commands from this directory.

## Build and publish the starting database

```sh
python workflow.py build
python workflow.py publish
```

The build writes `work/review/hands.jsonl`, `report.json`, and `issues.jsonl`. The report includes per-page results and per-player counts, including 150 BB and 200 BB thresholds restricted to hands with that player's hole cards shown. Counts may overlap between players. Effective depth is the smaller starting stack for each pair of players observed acting postflop. Preflop-only hands have no qualified depth.

Publishing writes a content-versioned JSONL file and updates `work/published/CURRENT`. Keep the `work` directory between runs. An identical batch adds zero new hands after publishing. To redo indexing with more players, edit `sources.json` and rebuild. Imports retain complete formatted hands for all seats, including players outside the configured roster.

## Add source pages

```sh
python workflow.py fetch "January 2025" 2 3
python workflow.py ingest "https://forumserver.twoplustwo.com/29/news-views-gossip/january-2025-high-stakes-thread-1844145/index2.html" saved-page.html
python workflow.py build
```

Use explicit page numbers with `fetch`. The inbox retains the cached page and status for each URL. If the forum blocks programmatic fetching, save a page you can access as HTML and use `ingest`. You can also ingest a UTF-8 text file containing complete Pokeit-formatted hands, one hand after another. Review `work/review/report.json` and `work/review/issues.jsonl` before publishing. A failed fetch or rejected hand does not remove published hands.

The parser supports formatted CoinPoker NLHE posts. Raw client logs and multiple-runout formats are outside this parser's coverage. The workflow matches reposts by normalized seating and action. It checks card collisions, street structure, pot progression and action amounts against starting stacks. Full pot and side-pot reconstruction is outside the current validation. Source amounts are reconstructed from the normalized values in the seed. Forum highlights are a selected sample for decision drills.

## Connect the separate trainer room

```python
from pathlib import Path
from trainer import decisions, load_hands, reveal

hands = load_hands(Path("work"))
spots = list(decisions(hands, "PR0DIGY", minimum_bb=150, street_name="river"))
spot = spots[0]
# Render the spot and collect the guess before calling reveal.
answer = reveal(hands, spot["decision_id"])
```

`decisions` exposes only prior actions and the currently visible board. `reveal` returns the recorded action and source links. Set `require_cards=False` for action-only drills. The adapter is ready for a separate Streamlit room. This package contains no changes to the existing Streamlit app.
