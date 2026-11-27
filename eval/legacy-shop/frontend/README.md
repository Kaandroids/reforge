# ShopLite web

Static pages served by the ShopLite API (`backend/app.py`). No build step.

- `index.html`: log in or register.
- `customers.html`: my customers.
- `orders.html`: my orders; create, cancel, ship, download the invoice.

The access token is kept in `localStorage`. The API client in `js/api.js`
sends it with every request.
