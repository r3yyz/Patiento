const $ = (id) => document.getElementById(id);
let etat = null;
let premierChargement = true;
let sallesModifiees = false;
let reglagesModifies = false;

// ---------- Diaporama ----------
async function televerser(fichier) {
  if (!fichier) return;
  await chargerAcces();
  const xhr = new XMLHttpRequest();
  xhr.open("POST", "/api/diaporama");
  xhr.setRequestHeader("X-Patiento-Jeton", jetonAcces);
  xhr.setRequestHeader("X-Nom-Fichier", encodeURIComponent(fichier.name));
  $("barre").hidden = false;
  xhr.upload.onprogress = (e) => {
    if (e.lengthComputable) $("barre").firstElementChild.style.width = `${(100 * e.loaded) / e.total}%`;
  };
  xhr.onloadend = () => {
    $("barre").hidden = true;
    $("barre").firstElementChild.style.width = "0";
    if (xhr.status >= 400) {
      let msg = "Envoi impossible.";
      try { msg = JSON.parse(xhr.responseText).erreur || msg; } catch (e) {}
      notifier(msg, true);
    }
  };
  xhr.send(fichier);
}
$("fichier").addEventListener("change", (e) => { televerser(e.target.files[0]); e.target.value = ""; });
const depot = $("depot");
["dragenter", "dragover"].forEach((t) => depot.addEventListener(t, (e) => { e.preventDefault(); depot.classList.add("survol"); }));
["dragleave", "drop"].forEach((t) => depot.addEventListener(t, (e) => { e.preventDefault(); depot.classList.remove("survol"); }));
depot.addEventListener("drop", (e) => televerser(e.dataTransfer.files[0]));
$("supprimer-diapo").addEventListener("click", async () => {
  if (!confirm("Retirer le diaporama de l'écran ?")) return;
  try { await envoyerJson("/api/diaporama/suppression"); notifier("Diaporama retiré."); }
  catch (err) { notifier(err.message, true); }
});

function rendreDiaporama(e) {
  const c = e.conversion;
  $("statut").hidden = c.etat === "inactif";
  $("statut").className = `statut ${c.etat}`;
  $("statut").textContent = c.message;
  const d = e.diaporama;
  $("supprimer-diapo").hidden = !d.images.length;
  $("info-diapo").textContent = d.images.length
    ? `En ligne : « ${d.source} », ${d.images.length} diapositive(s), mis à jour le ${d.date}.`
    : "Aucun diaporama : l'écran affiche un message de bienvenue.";
  const actuelles = [...$("vignettes").querySelectorAll("img")].map((i) => i.getAttribute("src")).join("|");
  if (actuelles !== d.images.join("|")) {
    $("vignettes").replaceChildren(...d.images.map((src, i) => elt("img", { src, alt: `Diapositive ${i + 1}`, loading: "lazy" })));
  }
}

// ---------- Messages ----------
$("form-message").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    await envoyerJson("/api/messages", { texte: $("texte-message").value, jusqu_au: $("date-message").value });
    ev.target.reset();
    notifier("Message ajouté.");
  } catch (err) { notifier(err.message, true); }
});

function rendreMessages(e) {
  const aujourdhui = new Date().toLocaleDateString("sv-SE");
  $("aucun-message").hidden = e.messages.length > 0;
  $("liste-messages").replaceChildren(...e.messages.map((m) => {
    const expire = m.jusqu_au && m.jusqu_au < aujourdhui;
    const fin = m.jusqu_au ? new Date(m.jusqu_au + "T12:00").toLocaleDateString("fr-FR") : null;
    return elt("li", {},
      elt("div", { class: "appel-texte" }, elt("strong", {}, m.texte), " ",
        elt("span", { class: expire ? "badge" : "badge affiche" }, expire ? "Expiré" : fin ? `Jusqu'au ${fin}` : "Permanent")),
      elt("div", { class: "actions" },
        elt("button", { class: "bouton danger petit", type: "button", onclick: async () => {
          try { await envoyerJson("/api/messages/suppression", { id: m.id }); notifier("Message supprimé."); }
          catch (err) { notifier(err.message, true); }
        } }, "Supprimer")));
  }));
}

// ---------- Salles ----------
function ligneSalle(s = { salle: "", pole: "", praticien: "" }) {
  const ligne = elt("div", { class: "salle-ligne" },
    elt("input", { type: "text", maxlength: "10", value: s.salle, placeholder: "N° salle", "aria-label": "Numéro de salle", required: "" }),
    elt("input", { type: "text", maxlength: "40", value: s.pole || "", placeholder: "Pôle (ex. : Médecine)", "aria-label": "Pôle" }),
    elt("input", { type: "text", maxlength: "60", value: s.praticien, placeholder: "Nom du praticien (ex. : Dr Dupont)", "aria-label": "Praticien" }),
    elt("button", { class: "bouton danger petit", type: "button", onclick: () => { ligne.remove(); sallesModifiees = true; } }, "Retirer"));
  ligne.addEventListener("input", () => { sallesModifiees = true; });
  return ligne;
}
function rendreSalles(e) {
  if (sallesModifiees) return; // ne pas écraser une saisie en cours
  $("lignes-salles").replaceChildren(...e.salles.map(ligneSalle));
}
$("ajouter-salle").addEventListener("click", () => {
  sallesModifiees = true;
  const ligne = ligneSalle();
  $("lignes-salles").append(ligne);
  ligne.querySelector("input").focus();
});
$("form-salles").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const salles = [...$("lignes-salles").children].map((l) => {
    const [n, po, p] = l.querySelectorAll("input");
    return { salle: n.value, pole: po.value, praticien: p.value };
  });
  try {
    await envoyerJson("/api/salles", { salles });
    sallesModifiees = false;
    notifier("Salles enregistrées.");
    rendreSalles(etat);
  } catch (err) { notifier(err.message, true); }
});

// ---------- Liens ----------
function rendreLiens(e) {
  $("liste-liens").replaceChildren(...e.salles.map((s) => {
    const url = `${location.origin}/appel?salle=${encodeURIComponent(s.salle)}`;
    return elt("div", { class: "lien-ligne" },
      elt("div", { class: "lien-texte" },
        elt("strong", {}, [`Salle ${s.salle}`, s.pole, s.praticien].filter(Boolean).join(" · ")),
        elt("code", {}, url)),
      elt("button", { class: "bouton secondaire petit", type: "button", onclick: async () => {
        try { await navigator.clipboard.writeText(url); notifier("Lien copié."); }
        catch (err) { prompt("Copiez le lien :", url); }
      } }, "Copier"),
      elt("a", { class: "bouton secondaire petit", href: `/raccourci/${encodeURIComponent(s.salle)}.url` }, "Raccourci bureau"));
  }));
}

// ---------- Réglages ----------
$("form-reglages").addEventListener("input", () => { reglagesModifies = true; });
function rendreReglages(e) {
  if (reglagesModifies) return;
  $("r-cabinet").value = e.cabinet;
  $("r-duree-appel").value = e.duree_appel;
  $("r-duree-diapo").value = e.duree_diapo;
  $("r-historique").value = e.duree_historique;
  $("r-debut").value = e.horaires.debut;
  $("r-fin").value = e.horaires.fin;
}
$("form-reglages").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    await envoyerJson("/api/reglages", {
      cabinet: $("r-cabinet").value,
      duree_appel: Number($("r-duree-appel").value),
      duree_diapo: Number($("r-duree-diapo").value),
      duree_historique: Number($("r-historique").value),
      horaires: { debut: $("r-debut").value, fin: $("r-fin").value },
    });
    reglagesModifies = false;
    notifier("Réglages enregistrés.");
  } catch (err) { notifier(err.message, true); }
});

if (location.protocol === "https:") {
  fetch("/certificat.crt", { method: "HEAD" }).then((r) => { $("certificat").hidden = !r.ok; }).catch(() => {});
}
ecouterEtat((e) => {
  etat = e;
  $("cabinet").textContent = e.cabinet;
  rendreDiaporama(e);
  rendreMessages(e);
  rendreSalles(e);
  rendreLiens(e);
  rendreReglages(e);
  if (premierChargement && location.hash) { premierChargement = false; document.querySelector(location.hash)?.scrollIntoView(); }
}, $("connexion"));
