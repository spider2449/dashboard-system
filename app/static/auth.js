const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");

if (loginForm) {
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorBox = document.getElementById("error-box");
    errorBox.textContent = "";
    const form = new FormData(loginForm);
    try {
      await apiFetch("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: form.get("email"), password: form.get("password") }),
      });
      window.location.href = "/";
    } catch (err) {
      errorBox.textContent = err.message;
    }
  });
}

if (registerForm) {
  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorBox = document.getElementById("error-box");
    const successBox = document.getElementById("success-box");
    errorBox.textContent = "";
    successBox.textContent = "";
    const form = new FormData(registerForm);
    try {
      await apiFetch("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          email: form.get("email"),
          password: form.get("password"),
          display_name: form.get("display_name"),
        }),
      });
      successBox.textContent = "Registration successful. Please wait for admin approval before logging in.";
      registerForm.reset();
    } catch (err) {
      errorBox.textContent = err.message;
    }
  });
}
