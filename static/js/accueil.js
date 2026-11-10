ecouterEtat((e) => { document.getElementById("cabinet").textContent = e.cabinet; },
            document.getElementById("connexion"));
// L'écran n'est ouvert qu'à l'administrateur : on masque le lien aux autres rôles.
fetch("/api/moi").then((r) => r.json()).then((m) => {
  if (m.role !== "admin" && m.role !== "ecran") document.getElementById("lien-ecran").remove();
}).catch(() => {});
