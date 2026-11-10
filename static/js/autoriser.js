const $ = (id) => document.getElementById(id);
$("formulaire").addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = $("message");
  message.hidden = true;
  $("bouton").disabled = true;
  try {
    const r = await fetch("/api/autoriser", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: $("code").value.trim() }),
    });
    if (r.ok) { location.href = "/"; return; }
    message.textContent = (await r.json().catch(() => ({}))).erreur || "Code refusé.";
  } catch (err) {
    message.textContent = "Serveur injoignable : réessayez dans un instant.";
  }
  message.hidden = false;
  $("bouton").disabled = false;
  $("code").select();
});
