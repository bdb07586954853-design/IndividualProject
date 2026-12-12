BEGIN;

CREATE TABLE IF NOT EXISTS members (
    member_number INTEGER PRIMARY KEY CHECK (member_number > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS items (
    item_id INTEGER PRIMARY KEY,
    description TEXT NOT NULL UNIQUE CHECK (length(trim(description)) > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id INTEGER PRIMARY KEY,
    member_number INTEGER NOT NULL REFERENCES members(member_number) ON UPDATE CASCADE,
    purchase_date TEXT NOT NULL CHECK (
        purchase_date >= '0001-01-01'
        AND date(purchase_date, '+0 days') IS purchase_date
    ),
    basket_id TEXT GENERATED ALWAYS AS (member_number || '_' || purchase_date) STORED UNIQUE,
    UNIQUE (member_number, purchase_date)
) STRICT;

CREATE TABLE IF NOT EXISTS basket_items (
    transaction_id INTEGER NOT NULL REFERENCES transactions(transaction_id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES items(item_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (transaction_id, item_id)
) STRICT;

CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(purchase_date);
CREATE INDEX IF NOT EXISTS idx_basket_items_item ON basket_items(item_id);

COMMIT;
