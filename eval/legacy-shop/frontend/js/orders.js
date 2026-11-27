async function loadCustomerOptions() {
  const customers = await api("GET", "/customers");
  const select = document.getElementById("customer-select");
  select.innerHTML = customers.map((c) => `<option value="${c.id}">${c.name}</option>`).join("");
}

async function loadOrders() {
  const orders = await api("GET", "/orders");
  const body = document.querySelector("#order-table tbody");
  body.innerHTML = "";
  for (const o of orders) {
    const row = document.createElement("tr");
    // Shops agreed that customers may cancel within 24 hours of ordering.
    const cancellable = Date.now() - Date.parse(o.created_at + "Z") < 24 * 60 * 60 * 1000;
    const actions = o.status === "PENDING"
      ? `${cancellable ? `<button class="cancel">Cancel</button> ` : ""}<button class="ship">Ship</button>`
      : `<a href="/api/orders/${o.id}/invoice">Invoice</a>`;
    row.innerHTML = `<td>${o.created_at.slice(0, 10)}</td><td>${o.customer}</td>
      <td>${o.total.toFixed(2)} EUR</td><td>${o.status}</td><td>${actions}</td>`;
    if (o.status === "PENDING") {
      if (cancellable) row.querySelector(".cancel").addEventListener("click", () => changeStatus(o, "cancel"));
      row.querySelector(".ship").addEventListener("click", () => changeStatus(o, "ship"));
    }
    body.appendChild(row);
  }
}

async function changeStatus(order, action) {
  await api("POST", `/orders/${order.id}/${action}`);
  loadOrders();
}

document.getElementById("add-item").addEventListener("click", () => {
  const first = document.querySelector("#items .item");
  const copy = first.cloneNode(true);
  copy.querySelectorAll("input").forEach((i) => { i.value = i.name === "quantity" ? "1" : ""; });
  document.getElementById("items").appendChild(copy);
});

document.getElementById("order-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const items = [...document.querySelectorAll("#items .item")].map((div) => ({
    product: div.querySelector("[name=product]").value,
    quantity: Number(div.querySelector("[name=quantity]").value),
    unit_price: Number(div.querySelector("[name=unit_price]").value),
  }));
  await api("POST", "/orders", {
    customer_id: Number(document.getElementById("customer-select").value),
    items,
  });
  e.target.reset();
  loadOrders();
});

loadCustomerOptions();
loadOrders();
