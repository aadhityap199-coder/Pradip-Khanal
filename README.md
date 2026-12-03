# Alumina — Aluminium Business Management

A responsive business management app built with Flask, SQLite, HTML, CSS and JavaScript. Includes a dashboard, product and customer records, sales, expenses, payment tracking, search, and sample data.

## Requirements
- Python 3.9 or newer
- pip

## Install and run
1. Open a terminal in this project folder.
2. Optional virtual environment: Windows `py -m venv .venv` then `.venv\\Scripts\\Activate.ps1`; macOS/Linux `python3 -m venv .venv` then `source .venv/bin/activate`.
3. Install: `pip install -r requirements.txt`
4. Start: `python app.py` (Windows may use `py app.py`).
5. Visit http://127.0.0.1:5000

The SQLite file `business.db` is created automatically and filled with sample customers, products, sales, payment and expenses. Keep it to preserve records. To reset, stop the server and remove the database; samples are recreated next start.

## Features
- Dashboard totals: sales, expenses, outstanding balances, and net position.
- Create, edit and delete products and customers.
- Sales invoices with quantity, unit price, calculated total, and inventory checks/decrement.
- Expenses and invoice payments, including partial payments and overpayment prevention.
- Search sales, payments, expenses, products and customers.
- Responsive dark design; amounts use NPR formatting.

Records linked to transactions cannot be deleted, preserving history; set obsolete stock to zero. This starter app is intended for local use. Add authentication, production hosting and backups before public deployment.
