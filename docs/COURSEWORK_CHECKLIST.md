# Coursework requirements checklist

This checklist maps the seven software sections of the WM9QF-15 Coursework Brief to the implemented project and verification evidence.

| Brief section | Implemented outcome | Evidence |
| --- | --- | --- |
| 1. Software design and OOP | Separate classes for loading, cleaning, database access, analytics, the item graph, plotting, exporting and activity logs. Streamlit uses these classes through page functions. | [UML and architecture](DIAGRAMS.md) |
| 2. Loading, cleaning and preparation | Read and validate the required CSV columns. Review missing, invalid, duplicate and standardised fields. Create ISO dates and member-date basket IDs. Retain repeated purchases as units. | [DataLoader](../supermarket/data_loader.py), [DataCleaner](../supermarket/data_cleaner.py), [cleaning decisions](../DEVELOPMENT.md) |
| 3. SQL design and CRUD | Four related tables with keys and indexes. Parameterised insert, read, update, delete and search. Import rollback, foreign-key enforcement and user confirmation for destructive dashboard actions. | [Schema](../supermarket/schema.sql), [repository](../supermarket/basket_repository.py), [ER diagram](DIAGRAMS.md) |
| 4. Basket analytics and AI-ready insights | Distinguish purchased units and stored item rows. Count members, products and baskets. Show most and least purchased products, member activity, daily or monthly trends, size distributions, common item pairs and related products. Combine member, product, date and basket size filters. | [Analytics](../supermarket/basket_analytics.py), [actual report CSV](../outputs/examples/basket-analysis.csv), [query examples](SYSTEM_TESTS.md) |
| 5. Advanced data structure and algorithm | Represent the weighted undirected graph as an adjacency list. Count one co-occurrence per basket and rank with hand-written three-way Quick Sort. Record time and memory complexity. | [Graph](../supermarket/item_graph.py), [Quick Sort](../supermarket/sorting.py), [complexity notes](../DEVELOPMENT.md) |
| 6. Presentation, visualisation and output | Seven Streamlit pages, five Matplotlib charts, CSV downloads and PNG output. Users can preview, import, query, manage and analyse data and get recommendations. | [Dashboard entry point](../app.py), [visualisation service](../supermarket/visualisation.py), [screenshots and chart evidence](SYSTEM_TESTS.md) |
| 7. Extensions | Filtered CSV, analysis CSV, activity logging, invalid input handling, CRUD, TOML configuration, automated tests and a README. | [Exporter](../supermarket/report_exporter.py), [logger](../supermarket/activity_logger.py), [configuration](../config.toml), [README](../README.md) |

## Marking rubric evidence

| Learning outcome | Project evidence |
| --- | --- |
| LO1 · Software engineering, OOP, algorithms and data structures | Component separation, UML, weighted adjacency list, Quick Sort, ranking tests and complexity analysis. |
| LO2 · Intermediate Python software development | Reproducible CSV pipeline, input validation, transaction error handling, dashboard integration, exports and test cases. |
| LO3 · SQL and databases | ER model, primary and foreign keys, indexes, parameterised queries, CRUD, aggregation and integrity checks on the coursework database. |

## Deliverable status

- [x] Python source and installation instructions
- [x] SQLite database and SQL schema
- [x] Exported database records and filtered data
- [x] Actual dashboard screenshots and a screenshot selection list
- [x] Example SQL results, five charts and an analysis report
- [x] Data structure, sorting algorithm and complexity evidence
- [x] System test summary and development record
- [ ] 2,800-word reflective report, reserved for a separate phase
