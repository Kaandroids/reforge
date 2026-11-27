async function loadCustomers() {
  const customers = await api("GET", "/customers");
  knownEmails = customers.map((c) => c.email.toLowerCase());
  const body = document.querySelector("#customer-table tbody");
  body.innerHTML = "";
  for (const c of customers) {
    const row = document.createElement("tr");
    row.innerHTML = `<td>${c.name}</td><td>${c.email}</td><td>${c.phone || ""}</td>
      <td><button data-id="${c.id}">Delete</button></td>`;
    row.querySelector("button").addEventListener("click", () => deleteCustomer(c));
    body.appendChild(row);
  }
}

async function deleteCustomer(customer) {
  if (!confirm(`Delete ${customer.name}?`)) return;
  await api("DELETE", `/customers/${customer.id}`);
  loadCustomers();
}

let knownEmails = [];

document.getElementById("customer-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  if (knownEmails.includes(form.email.value.trim().toLowerCase())) {
    document.getElementById("customer-error").textContent = "This email is already in your customer list.";
    return;
  }
  try {
    await api("POST", "/customers", {
      name: form.name.value,
      email: form.email.value,
      phone: form.phone.value,
    });
    form.reset();
    loadCustomers();
  } catch (err) {
    document.getElementById("customer-error").textContent = err.message;
  }
});

loadCustomers();
