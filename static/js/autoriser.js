document.getElementById("formulaire").addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = document.getElementById("message");
  try {
    const r = await fetch("/api/autoriser", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: document.getElementById("code").value }),
    });
    if (r.ok) { location.href = "/"; return; }
    message.textContent = (await r.json()).erreur || "Erreur.";
  } catch (err) {
    message.textContent = "Serveur injoignable.";
  }
});
