# System tests and evidence

Verification date 2026-12-09. The environment used Python 3.12.10, SQLite 3.49.1, Matplotlib 3.10.7 and Streamlit 1.51.0.

## Automated tests

```powershell
& ./.venv/Scripts/python.exe -B -m unittest discover -s tests -v
```

| Suite | Passed | Coverage |
| --- | ---: | --- |
| Existing baseline | 34 | CSV loading and cleaning, schema and CRUD, filters, analytics, graph, Quick Sort, and original CSV command-line integration |
| Reporting and settings | 11 | CSV upload, UTF-8 and structural errors, configuration, input validation, match and empty exports, chart data and PNG files, logs and rollback of invalid quantity changes |
| Streamlit AppTest | 7 | Seven populated pages, initial import and reimport confirmation, missing or invalid input, deletion confirmation, CRUD forms, cross-page refresh, filtering, chart save and database error display |
| **Total** | **52** | **52 run, 52 passed** |

The existing 34 tests also passed before development began. Every UI write test points to an isolated SQLite file. The original CSV and supplied SQLite file had the same SHA-256 before and after verification.

| Input file | SHA-256 |
| --- | --- |
| `data/Supermarket_dataset_PAI.csv` | `009a65ac0b8d8679b2a3fbc6c491aea307a42ad928f348c5add75e899c9c54fd` |
| `data/supermarket.sqlite3` | `398f0095f928841690c50179d5271da361118730751b719cb84b1b2fc2680439` |

## Running application checks

The Streamlit server started at [http://127.0.0.1:8501](http://127.0.0.1:8501). The root returned HTTP 200 and `/_stcore/health` returned `ok`. A local headless Edge session exercised the actual browser interface.

| Browser scenario | Observed result |
| --- | --- |
| Open Dashboard | Six metrics loaded with 38,765 purchased units, 38,006 stored item rows and 14,963 baskets. Both charts loaded. |
| Upload original CSV | File uploaded through the browser, preview displayed 38,765 cleaned rows and database replacement warning was visible. |
| Open Data Management | Member read view showed 3,898 records. |
| Filter baskets | Member 1808, tropical fruit, July 2015 and at least two units returned one basket with three item rows. |
| Open Basket Analytics | Analytics and Common pairs tabs loaded, including the weighted graph. |
| Open recommendations | The default whole milk view displayed five related products and a graph labelled with shared basket counts. |
| Download data, analysis and chart | Both CSV files and one PNG downloaded. The filtered data contained candy, the analysis contained shared basket values and the PNG signature was valid. |
| View Activity log | Browser showed successful export events. |

CRUD and database replacement writes were exercised in AppTest using temporary databases. The browser session against the coursework database used navigation, previews, queries and downloads.

## SQL and real-data results

`PRAGMA integrity_check` returned `ok`. `PRAGMA foreign_key_check` returned zero rows.

```sql
SELECT COUNT(*) AS basket_item_rows, SUM(quantity) AS purchased_units
FROM basket_items;
```

Result `(38006, 38765)`.

```sql
SELECT t.basket_id, i.description, bi.quantity
FROM transactions AS t
JOIN basket_items AS bi ON bi.transaction_id = t.transaction_id
JOIN items AS i ON i.item_id = bi.item_id
WHERE t.member_number = ? AND t.purchase_date = ?
ORDER BY i.description;
```

Bind `(1808, "2015-07-21")` in SQLite. The query returned the following rows.

| Basket ID | Product | Quantity |
| --- | --- | ---: |
| 1808_2015-07-21 | candy | 1 |
| 1808_2015-07-21 | rolls/buns | 1 |
| 1808_2015-07-21 | tropical fruit | 1 |

The full SQLite export contains 38,006 basket item rows. The filtered export contains the three rows above. The analysis CSV contains 135 metric rows. The five chart PNGs were generated directly from the same database. [Basket item records](../outputs/examples/basket-items.csv) · [Filtered CSV](../outputs/examples/filtered-basket-items.csv) · [Analysis CSV](../outputs/examples/basket-analysis.csv)

| Chart | File |
| --- | --- |
| Top 10 Most Frequently Purchased Items | [PNG](../outputs/examples/top-items.png) |
| Top 10 Most Active Members | [PNG](../outputs/examples/active-members.png) |
| Monthly Basket Activity | [PNG](../outputs/examples/monthly-basket-activity.png) |
| Basket Size Distribution | [PNG](../outputs/examples/basket-size-distribution.png) |
| Item Co-occurrence Graph | [PNG](../outputs/examples/item-cooccurrence.png) |

## Screenshot selection

These PNGs are actual captures of the running Streamlit application. For coursework evidence, select screenshots that illustrate different requirements.

| Screen | Evidence to show | Existing capture |
| --- | --- | --- |
| Dashboard | English navigation, counts and real charts | [Dashboard](../outputs/screenshots/dashboard.png) |
| Data Import and Cleaning | Uploaded source file, before and after counts, repeated rows and cleaned preview. Scroll to the confirmation panel to capture the overwrite controls. | [CSV preview](../outputs/screenshots/data-import.png) |
| Data Management | Use a separate database to capture a CRUD result and the deletion checkbox with a selected record. | Suggested additional capture |
| Search and Filter | Member, product, date and size criteria with the matching basket | [Combined search](../outputs/screenshots/filtered-search.png) |
| Basket Analytics | Common pairs and their shared basket counts | [Analytics](../outputs/screenshots/basket-analytics.png) |
| Item Recommendation | Whole milk, Top-K and the edge weights for related products | [Recommendations](../outputs/screenshots/whole-milk-recommendations.png) |
| Reports and Logs | Timestamped analysis and export events | [Logs](../outputs/screenshots/reports-and-logs.png) |
