// Small progressive enhancements; every feature also works without JavaScript.
document.addEventListener("DOMContentLoaded", () => {
  // Mobile navigation toggle
  const toggle = document.querySelector("[data-toggle-nav]");
  if (toggle) toggle.addEventListener("click", () => document.getElementById("nav-links").classList.toggle("open"));

  // Confirmation dialog before destructive / important actions
  document.querySelectorAll("[data-confirm]").forEach((btn) => {
    btn.addEventListener("click", (e) => { if (!window.confirm(btn.dataset.confirm)) e.preventDefault(); });
  });

  // Print e-ticket
  document.querySelectorAll("[data-print]").forEach((b) => b.addEventListener("click", () => window.print()));

  // Live total on the booking form (the server recalculates; this is display only)
  const form = document.querySelector("[data-booking-form]");
  if (form) {
    const inputs = form.querySelectorAll("input[data-price]");
    const out = form.querySelector("[data-total]");
    const max = parseInt(form.dataset.max, 10);
    const fmt = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
    const update = () => {
      let total = 0, count = 0;
      inputs.forEach((i) => { const q = parseInt(i.value, 10) || 0; total += q * parseFloat(i.dataset.price); count += q; });
      out.textContent = fmt.format(total) + (count > max ? ` (max ${max} tickets)` : "");
    };
    inputs.forEach((i) => i.addEventListener("input", update));
    update();
  }
});
