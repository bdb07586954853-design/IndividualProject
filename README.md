# Supermarket Basket Data Management and AI-Ready Analytics System

This coursework project validates supermarket purchases, stores baskets in SQLite and analyses item associations. The Streamlit dashboard uses the same back end as the command-line application. Run the commands from the project root.

## Setup

Use Python 3.12. From the project root, create a virtual environment and install the dependencies.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
& ./.venv/Scripts/python.exe -m pip install -r requirements.txt
```

**Linux and macOS**

```sh
python3.12 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

## Run the dashboard

**Windows PowerShell**

```powershell
& ./.venv/Scripts/python.exe -m streamlit run app.py
```

**Linux and macOS**

```sh
./.venv/bin/python -m streamlit run app.py
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501). Use `Ctrl+C` in the terminal to stop the local server. The supplied `data/supermarket.sqlite3` already contains the coursework data.

| Page | What to do |
| --- | --- |
| Dashboard | Check purchased units, stored item rows, basket count, distinct members and products, and average basket size. |
| Data Import and Cleaning | Select the coursework CSV or upload a UTF-8 CSV. Preview source, cleaned and rejected records before importing. Replacing a populated database requires a fresh checkbox confirmation and overwrites manual edits. |
| Data Management | Select Members, Products, Baskets or Basket items, then choose a CRUD action. Read views are paginated. Deletion requires confirmation for the selected record. |
| Search and Filter | Combine member number, exact product name, inclusive date bounds and basket size bounds. View or download matched baskets or their complete item rows. |
| Basket Analytics | Review product and member rankings, daily or monthly activity, basket sizes and common pairs. |
| Item Recommendation | Choose a product and Top-K to rank related products by shared baskets. The graph displays up to 10 neighbours for legibility. |
| Reports and Logs | Download data and an analysis CSV, download or save a chart PNG, and view recent operation status. Choose All baskets or Last search as the export scope. |

A single stored basket item row may represent several purchased units. The default charts and reports use these quantities for purchase frequency and one count per shared basket for co-occurrence.

## Configuration

Edit [config.toml](config.toml). The paths below are relative to the configuration file.

| Setting | Default | Purpose |
| --- | --- | --- |
| `paths.dataset` | `data/Supermarket_dataset_PAI.csv` | Built-in CSV source |
| `paths.database` | `data/supermarket.sqlite3` | SQLite file used by the dashboard |
| `paths.output` | `outputs` | Local PNG saves and `activity.log` |
| `defaults.top_k` | `5` | Initial recommendation count |
| `defaults.preview_rows` | `50` | Preview and management page length |

Set `SUPERMARKET_CONFIG` to use a separate TOML file, such as one pointing to an experimental database. A new database path is initialised when the dashboard opens. The [Streamlit settings](.streamlit/config.toml) control the light-blue theme, localhost binding and usage telemetry. The activity log stores timestamp, level, operation, subject and outcome.

## Command line and tests

**Windows PowerShell**

```powershell
& ./.venv/Scripts/python.exe -m supermarket
& ./.venv/Scripts/python.exe -m unittest discover -s tests -v
```

**Linux and macOS**

```sh
./.venv/bin/python -m supermarket
./.venv/bin/python -m unittest discover -s tests -v
```

The first command reads `data/Supermarket_dataset_PAI.csv` and prints a cleaning summary. Pass an optional CSV path after `supermarket` to check a different file.

Input CSVs use UTF-8, with or without a BOM, and require `Member_number`, `Date` and `itemDescription`. `DataLoader.load(path)` returns the source fields as text. `DataCleaner.clean(data)` returns the cleaned DataFrame, the rejected rows with reasons, and the summary dictionary. The cleaned rows have integer member numbers, ISO dates, standardised item names and IDs such as `1808_2015-07-21`. Rows with the same ID form a basket. Repeated purchases remain separate rows.

## Import and analyse

The supplied database at `data/supermarket.sqlite3` has already been imported. The first command below creates a separate database for local experiments. Use `--replace` with `--import-db` when you intend to overwrite the target database's current basket data.

```powershell
& ./.venv/Scripts/python.exe -m supermarket --import-db data/experiment.sqlite3
& ./.venv/Scripts/python.exe -m supermarket --analyse-db data/supermarket.sqlite3 --recommend "whole milk" --top-k 5
& ./.venv/Scripts/python.exe -m supermarket --analyse-db data/supermarket.sqlite3 --member 1808 --item "tropical fruit" --start-date 2015-07-01 --end-date 2015-07-31 --min-size 2
```

Analysis also accepts `--date` for an exact date, `--max-size` to set an upper limit and `--period day` for daily activity. Results include the most and least purchased items, active members, activity by period, basket sizes and common item pairs. An item filter includes all items from each matching basket.

## Python API

Construct a `DatabaseManager(path)` and call `initialise()` for a new database. Use the same manager to create a `BasketRepository` and a `BasketAnalytics`. Dates passed to the repository use `YYYY-MM-DD`.

| Entity | Create | Read | Update | Delete |
| --- | --- | --- | --- | --- |
| Member | `add_member` | `list_members` | `update_member` | `delete_member` |
| Product | `add_item` | `list_items` | `update_item` | `delete_item` |
| Basket | `add_basket` | `get_basket`, `find_baskets` | `update_basket` | `delete_basket` |
| Basket line | `add_basket_item` | `list_basket_items`, `find_basket_items` | `update_basket_item` | `delete_basket_item` |

Create the member and product before adding a basket line. `add_item` returns the product ID, and `add_basket` and `update_basket` return the current basket ID. Deleting a basket deletes its lines. Delete or reassign dependent rows before deleting a member or product that is in use.

`BasketAnalytics` exposes `summary`, `item_frequencies`, `member_activity`, `activity_over_time` and `basket_size_distribution`. These methods and `build_item_graph(repository, **filters)` accept `member_number`, `item_description`, `purchase_date`, `start_date`, `end_date`, `min_size` and `max_size` in any combination. On the returned graph, call `common_pairs(top_k)` or `recommend(item, top_k)`. Build a fresh graph after database edits.

## Coursework evidence

| Evidence | Location |
| --- | --- |
| Database schema | [schema.sql](supermarket/schema.sql) |
| UML, ER and system architecture | [Diagrams](docs/DIAGRAMS.md) |
| Brief and rubric coverage | [Coursework requirements checklist](docs/COURSEWORK_CHECKLIST.md) |
| Test results, SQL outputs and screenshot suggestions | [System verification](docs/SYSTEM_TESTS.md) |
| Real-data exports and charts | [Basket item records](outputs/examples/basket-items.csv), [filtered CSV](outputs/examples/filtered-basket-items.csv), [analysis CSV](outputs/examples/basket-analysis.csv), [monthly activity PNG](outputs/examples/monthly-basket-activity.png) |
| Development decisions and AI use | [DEVELOPMENT.md](DEVELOPMENT.md) |
