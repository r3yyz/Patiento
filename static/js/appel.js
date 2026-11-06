const salle = new URLSearchParams(location.search).get("salle");
const $ = (id) => document.getElementById(id);
let etat = null;
let decalage = 0;
let salleInconnueSignalee = false;

const civilite = () => document.querySelector("input[name=civilite]:checked")?.value || "";

function phrase() {
  const civ = civilite();
  const nom = $("nom").value.trim().replace(/\s+/g, " ");
  const ini = $("precision").value.trim().toUpperCase();
  if (!civ || !nom) return "";
  const accord = civ === "Mme" ? "attendue" : "attendu";
  return `${civ} ${nom}${ini ? " " + ini + "." : ""} est ${accord} en salle ${salle}`;
}

function majApercu() {
  const p = phrase();
  $("apercu").textContent = p || "L'aperçu du message s'affichera ici.";
  $("apercu").classList.toggle("vide-apercu", !p);
}

function afficherChoix(e) {
  $("page-choix").hidden = false;
  $("page-appel").hidden = true;
  $("titre").textContent = "Appel patient";
  $("sous-titre").textContent = e.cabinet;
  const conteneur = $("choix-salles");
  conteneur.replaceChildren(...e.salles.map((s) =>
    elt("a", { href: `/appel?salle=${encodeURIComponent(s.salle)}` },
      elt("strong", {}, `Salle ${s.salle}`),
      elt("span", { class: "aide" }, [s.pole, s.praticien || "Praticien non renseigné"].filter(Boolean).join(" · ")))));
}

function statutBadge(a) {
  if (a.statut === "affiche") return elt("span", { class: "badge affiche" }, "À l'écran");
  if (a.statut === "attente") return elt("span", { class: "badge attente" }, "En attente");
  const maintenant = Date.now() / 1000 + decalage;
  return elt("span", { class: "badge" }, `Affiché ${ilYa(maintenant - a.affiche_a)}`);
}

function afficherAppels(e) {
  const s = e.salles.find((x) => x.salle === salle);
  if (!s) {
    $("page-appel").hidden = true;
    $("page-choix").hidden = false;
    afficherChoix(e);
    if (!salleInconnueSignalee) notifier(`La salle ${salle} n'existe pas.`, true);
    salleInconnueSignalee = true;
    return;
  }
  $("page-choix").hidden = true;
  $("page-appel").hidden = false;
  $("titre").textContent = `Salle ${salle}`;
  $("sous-titre").textContent = [s.pole, s.praticien].filter(Boolean).join(" · ") || e.cabinet;
  document.title = `Appel – salle ${salle}`;
  $("titre-liste").textContent = `Appels de la salle ${salle}`;

  const appels = [e.actuel, ...e.attente, ...e.recents].filter((a) => a && a.salle === salle);
  $("aucun-appel").hidden = appels.length > 0;
  $("liste-appels").replaceChildren(...appels.map((a) =>
    elt("li", {},
      elt("div", { class: "appel-texte" }, elt("strong", {}, a.identite), statutBadge(a)),
      elt("div", { class: "actions" },
        elt("button", { class: "bouton secondaire petit", type: "button", onclick: () => action("/api/rappel", a.id, "Patient rappelé.") }, "Rappeler"),
        elt("button", { class: "bouton danger petit", type: "button", onclick: () => action("/api/annulation", a.id, "Appel annulé.") }, "Annuler")))));
}

async function action(url, id, message) {
  try { await envoyerJson(url, { id }); notifier(message); }
  catch (err) { notifier(err.message, true); }
}

$("formulaire").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const bouton = $("bouton-appeler");
  bouton.disabled = true;
  try {
    const appel = await envoyerJson("/api/appel", {
      salle, civilite: civilite(), nom: $("nom").value, precision: $("precision").value,
    });
    notifier(`Appel envoyé : ${appel.identite}`);
    $("formulaire").reset();
    majApercu();
    $("civ-mme").focus();
  } catch (err) {
    notifier(err.message, true);
  } finally {
    bouton.disabled = false;
  }
});
["civilite", "nom", "precision"].forEach((id) => $(id).addEventListener("input", majApercu));

ecouterEtat((e) => {
  etat = e;
  decalage = e.maintenant - Date.now() / 1000;
  if (!salle) afficherChoix(e); else afficherAppels(e);
}, $("connexion"));
// Rafraîchit les « il y a x min » sans attendre le serveur.
setInterval(() => { if (etat && salle) afficherAppels(etat); }, 30000);
