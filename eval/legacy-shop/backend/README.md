# ShopLite API

Backend of ShopLite, a small order management tool for independent shops:
shop staff keep their customers and take orders for them.

## Running

```sh
pip install -r requirements.txt
python app.py
```

The API listens on port 5000 and stores its data in `shoplite.db` (SQLite).

## Accounts

Staff register with an email address and a password of **at least 8
characters**. Login returns an access token (valid 15 minutes) and a refresh
token (valid 7 days); `POST /api/auth/refresh` exchanges a refresh token for a
new access token, so staff stay logged in during a working day.

## Customers

Each staff member keeps their own customer list. A customer has a name, an
email address and an optional phone number.

## Orders

An order belongs to a customer and has one or more items (product name,
quantity, unit price). Orders of **100 EUR or more** get a 10 % discount.
An order starts as `PENDING`; a pending order can be cancelled. Shipped
orders can be refunded.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | /api/auth/register | Create a staff account |
| POST | /api/auth/login | Log in |
| POST | /api/auth/refresh | New access token from a refresh token |
| GET | /api/customers | List my customers |
| POST | /api/customers | Add a customer |
| DELETE | /api/customers/{id} | Delete a customer |
| GET | /api/orders | List my orders |
| POST | /api/orders | Create an order |
| POST | /api/orders/{id}/cancel | Cancel a pending order |
| POST | /api/orders/{id}/ship | Mark an order shipped |
| GET | /api/orders/{id}/invoice | Download the invoice as PDF |
| GET | /api/reports/monthly | Monthly sales (when reports are enabled) |
