// Small helper file for challenge page interactions
// Contains non-blocking features: search preservation and small utilities
document.addEventListener('DOMContentLoaded', () => {
  // Focus search if query present in URL
  try {
    const url = new URL(window.location.href);
    const q = url.searchParams.get('q');
    if (q) {
      const s = document.getElementById('searchInput');
      if (s) { s.value = q; s.dispatchEvent(new Event('input')); }
    }
  } catch (e) {}
});

// Expose a safe function for future toasts or interactions
function showToast(message, type='info') {
  // Minimal no-dependency toast; kept small and unobtrusive
  try {
    const container = document.getElementById('toast-container');
    if (!container) return;
    const t = document.createElement('div');
    t.className = `toast ${type}`;
    t.innerHTML = `<div class="toast-content"><div class="toast-message">${message}</div></div>`;
    container.appendChild(t);
    setTimeout(()=> t.remove(), 3500);
  } catch (e) {}
}

window.showToast = showToast;
