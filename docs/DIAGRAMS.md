# System diagrams

## UML class diagram

`app` represents the Streamlit entry-point module. The chart, export and activity classes take results from the application and handle their respective outputs.

```mermaid
classDiagram
    class app {
        <<module>>
        +main()
    }
    class AppConfig {
        +Path dataset_path
        +Path database_path
        +Path output_dir
        +int top_k
        +int preview_rows
    }
    class DataLoader {
        +load(file_path) DataFrame
        +load_bytes(content) DataFrame
    }
    class DataCleaner {
        +clean(data) tuple
    }
    class DatabaseManager {
        +Path path
        +connect(write)
        +initialise()
    }
    class BasketRepository {
        +DatabaseManager database
        +has_data() bool
        +import_cleaned(cleaned, replace)
        +find_baskets(filters)
        +find_basket_items(filters)
        +get_basket(basket_id)
        +add_basket(member_number, purchase_date)
        +update_basket(basket_id, member_number, purchase_date)
        +delete_basket(basket_id)
    }
    class BasketAnalytics {
        +DatabaseManager database
        +summary(filters)
        +detail_count(filters) int
        +item_frequencies(filters)
        +member_activity(filters)
        +activity_over_time(period, filters)
        +basket_size_distribution(filters)
        +report(top_k, period, recommend, filters)
    }
    class ItemGraph {
        +dict adjacency
        +add_basket(items)
        +common_pairs(top_k)
        +recommend(item, top_k)
    }
    class VisualisationService {
        +top_items(rows) Figure
        +top_members(rows) Figure
        +activity(rows, period) Figure
        +basket_sizes(rows) Figure
        +cooccurrence_graph(rows, focus) Figure
        +png_bytes(figure) bytes
        +save_png(figure, path) Path
    }
    class ReportExporter {
        +Path output_dir
        +filtered_csv(rows, details) bytes
        +analysis_csv(report, detail_rows) bytes
        +save(filename, content) Path
    }
    class ActivityLogger {
        +Path path
        +record(action, subject, outcome)
        +recent(limit) list
    }
    app ..> AppConfig : loads settings
    app ..> DataLoader : import page
    app ..> DataCleaner : import page
    app ..> BasketRepository : manages data
    app ..> BasketAnalytics : gets statistics
    app ..> ItemGraph : recommends
    app ..> VisualisationService : renders charts
    app ..> ReportExporter : exports
    app ..> ActivityLogger : records operations
    BasketRepository --> DatabaseManager : uses
    BasketAnalytics --> DatabaseManager : uses
    BasketAnalytics ..> BasketRepository : builds report graph
    BasketAnalytics ..> ItemGraph : ranks pairs
```

The repository also exposes member, product and basket item CRUD. The functions `build_item_graph` and `quick_sort` are defined in `item_graph.py` and `sorting.py`, respectively.

## SQLite entity relationship diagram

```mermaid
erDiagram
    members ||--o{ transactions : owns
    transactions ||--o{ basket_items : contains
    items ||--o{ basket_items : appears_in
    members {
        integer member_number PK
    }
    items {
        integer item_id PK
        text description UK
    }
    transactions {
        integer transaction_id PK
        integer member_number FK
        text purchase_date
        text basket_id UK "generated"
    }
    basket_items {
        integer transaction_id PK, FK
        integer item_id PK, FK
        integer quantity "positive"
    }
```

`transactions` also has a unique constraint on `(member_number, purchase_date)`. The generated basket ID combines those values. The explicit indexes are `idx_transactions_date` and `idx_basket_items_item`. Deleting a transaction cascades to its basket items. Updating a member number cascades to its transactions.

## System architecture diagram

```mermaid
flowchart LR
    user["Local browser"]
    ui["Streamlit pages"]
    cli["Python CLI"]
    config["TOML configuration"]
    source["Coursework or uploaded CSV"]
    load["DataLoader"]
    clean["DataCleaner"]
    repo["BasketRepository"]
    sqlite[("SQLite database")]
    analytics["BasketAnalytics"]
    graph["ItemGraph / Quick Sort"]
    charts["VisualisationService"]
    export["ReportExporter"]
    logging["ActivityLogger"]
    files["CSV and PNG outputs"]
    log["Local activity log"]

    user --> ui
    config --> ui
    ui --> load
    cli --> load
    source --> load --> clean
    clean -->|valid purchases| repo
    clean -->|preview and rejected rows| ui
    ui -->|CRUD and filters| repo
    repo <-->|parameters and rows| sqlite
    ui --> analytics
    cli --> analytics
    analytics --> sqlite
    repo -->|basket items| graph
    graph --> analytics
    graph -->|related products| ui
    analytics --> charts
    analytics --> export
    charts -->|figures| ui
    charts -->|PNG data| files
    repo --> export --> files
    ui --> logging --> log
```

`DatabaseManager` opens the SQLite connections used by the repository and analytics classes. Both CLI and dashboard use the same cleaning and analysis methods.
