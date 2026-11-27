document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  try {
    const data = await api("POST", "/auth/login", {
      email: form.email.value,
      password: form.password.value,
    });
    localStorage.setItem("access_token", data.access_token);
    localStorage.setItem("refresh_token", data.refresh_token);
    window.location.href = "orders.html";
  } catch (err) {
    document.getElementById("login-error").textContent = err.message;
  }
});

document.getElementById("register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  if (form.password.value.length < 8) {
    document.getElementById("register-error").textContent = "Password must have at least 8 characters.";
    return;
  }
  try {
    await api("POST", "/auth/register", {
      email: form.email.value,
      password: form.password.value,
    });
    document.getElementById("register-error").textContent = "Account created. You can log in now.";
  } catch (err) {
    document.getElementById("register-error").textContent = err.message;
  }
});
