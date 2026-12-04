/* Authentication Page Logic: Login, Register, Password Toggle & Forgot/Reset Password */
document.addEventListener("DOMContentLoaded", () => {
  // Password visibility toggles
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      btn.textContent = isHidden ? "Hide" : "Show";
      btn.setAttribute("aria-pressed", String(isHidden));
    });
  });

  // Login Form
  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("login-submit-btn");
      const errBox = document.getElementById("login-error");
      errBox.style.display = "none";
      btn.disabled = true;
      btn.textContent = "Signing in...";
      try {
        const identifier = document.getElementById("login-identifier").value.trim();
        const password = document.getElementById("login-password").value;
        const data = await window.BrailleAPI.request("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ identifier, password })
        });
        window.BrailleAPI.setSession(data.access_token, data.user);
        window.BrailleApp.toast("Welcome back to BrailleX!", "success");
        window.location.href = data.user.role === "admin" ? "/admin.html" : "/dashboard.html";
      } catch (err) {
        errBox.textContent = err.message;
        errBox.style.display = "block";
      } finally {
        btn.disabled = false;
        btn.textContent = "Sign In";
      }
    });
  }

  // Register Form
  const regForm = document.getElementById("register-form");
  if (regForm) {
    regForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("register-submit-btn");
      const errBox = document.getElementById("register-error");
      errBox.style.display = "none";

      const username = document.getElementById("reg-username").value.trim();
      const full_name = document.getElementById("reg-fullname").value.trim();
      const email = document.getElementById("reg-email").value.trim();
      const password = document.getElementById("reg-password").value;
      const confirm = document.getElementById("reg-confirm").value;

      if (password !== confirm) {
        errBox.textContent = "Passwords do not match.";
        errBox.style.display = "block";
        return;
      }

      btn.disabled = true;
      btn.textContent = "Creating account...";
      try {
        const data = await window.BrailleAPI.request("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({ username, full_name, email, password })
        });
        window.BrailleAPI.setSession(data.access_token, data.user);
        window.BrailleApp.toast("Account created successfully!", "success");
        window.location.href = "/dashboard.html";
      } catch (err) {
        errBox.textContent = err.message;
        errBox.style.display = "block";
      } finally {
        btn.disabled = false;
        btn.textContent = "Create Account";
      }
    });
  }

  // Forgot Password Modal
  const forgotModal = document.getElementById("forgot-modal");
  const openForgotBtn = document.getElementById("open-forgot-btn");
  const closeForgotBtn = document.getElementById("close-forgot-btn");
  if (forgotModal && openForgotBtn && closeForgotBtn) {
    openForgotBtn.addEventListener("click", () => forgotModal.classList.add("open"));
    closeForgotBtn.addEventListener("click", () => forgotModal.classList.remove("open"));

    document.getElementById("forgot-request-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const email = document.getElementById("forgot-email").value.trim();
      const msgBox = document.getElementById("forgot-status");
      try {
        const res = await window.BrailleAPI.request("/api/auth/forgot-password", {
          method: "POST",
          body: JSON.stringify({ email })
        });
        msgBox.textContent = res.dev_reset_token
          ? `${res.message} Local reset token: ${res.dev_reset_token}`
          : res.message;
        msgBox.style.display = "block";
        document.getElementById("reset-email").value = email;
        if (res.dev_reset_token) document.getElementById("reset-token").value = res.dev_reset_token;
      } catch (err) {
        window.BrailleApp.toast(err.message, "error");
      }
    });

    document.getElementById("reset-confirm-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const email = document.getElementById("reset-email").value.trim();
      const reset_token = document.getElementById("reset-token").value.trim();
      const new_password = document.getElementById("reset-new-password").value;
      try {
        const res = await window.BrailleAPI.request("/api/auth/reset-password", {
          method: "POST",
          body: JSON.stringify({ email, reset_token, new_password })
        });
        window.BrailleApp.toast(res.message, "success");
        forgotModal.classList.remove("open");
      } catch (err) {
        window.BrailleApp.toast(err.message, "error");
      }
    });
  }
});
