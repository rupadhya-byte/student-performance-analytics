const button = document.querySelector("#retryHealth");
const result = document.querySelector("#result");

async function check() {
  button.disabled = true;
  result.textContent = "Checking services…";
  try {
    const response = await facultyRequest("/api/health", { cache: "no-store" });
    const data = await response.json();
    if (!response.ok || data.status !== "ok" || data.database !== "connected") {
      throw new Error("Health check failed");
    }
    result.textContent = "FastAPI and SQLite connected. " +
      (window.Chart ? "Chart.js loaded." : "Chart.js unavailable.");
  } catch {
    result.textContent = "Connection failed. Check the server and database, then try again.";
  } finally {
    button.disabled = false;
  }
}

button.addEventListener("click", check);
check();
