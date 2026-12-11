
BEGIN;

CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    signup_date DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0)
);

CREATE TABLE orders (
    order_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL
        REFERENCES products(product_id),
    status TEXT NOT NULL DEFAULT 'processing',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO customers (name, email) VALUES
    ('Ava Thompson', 'ava@shopease.example'),
    ('Liam Chen', 'liam@shopease.example'),
    ('Noah Patel', 'noah@shopease.example'),
    ('Emma Garcia', 'emma@shopease.example'),
    ('Olivia Kim', 'olivia@shopease.example');

INSERT INTO products (name, category, price_cents) VALUES
    ('Wireless Mouse', 'Accessories', 2499),
    ('USB-C Hub', 'Accessories', 3999),
    ('Mechanical Keyboard', 'Accessories', 8999),
    ('Webcam', 'Accessories', 4999),
    ('Monitor Stand', 'Accessories', 3499);

INSERT INTO orders (customer_id, product_id, status) VALUES
    (1, 1, 'shipped'),
    (2, 2, 'processing'),
    (3, 3, 'delivered'),
    (4, 4, 'shipped'),
    (5, 5, 'cancelled');

COMMIT;

\getenv agent_password AGENT_APP_DB_PASSWORD
\getenv dashboard_password DASHBOARD_DB_PASSWORD

BEGIN;

CREATE ROLE agent_app
    LOGIN PASSWORD :'agent_password';

GRANT SELECT ON customers, products, orders
    TO agent_app;

GRANT UPDATE (status) ON orders
    TO agent_app;

GRANT DELETE ON customers
    TO agent_app;

CREATE ROLE dashboard_viewer
    LOGIN PASSWORD :'dashboard_password';

GRANT SELECT ON products, orders
    TO dashboard_viewer;

GRANT SELECT (customer_id, signup_date)
    ON customers TO dashboard_viewer;

COMMIT;
