const salle = new URLSearchParams(location.search).get("salle");
const $ = (id) => document.getElementById(id);
let etat = null;
let moi = {};
let decalage = 0;
let salleInconnueSignalee = false;

const civilite = () => document.querySelector("input[name=civilite]:checked")?.value || "";
const format = () => ($("discret").checked ? "numero" : (etat?.format_appel || "civilite_nom"));
const sallesPermises = () => (etat?.salles || []).filter((s) => !moi.salles || moi.salles.includes(s.salle));

function phrase() {
  const fmt = format();
  const nom = $("nom").value.trim().replace(/\s+/g, " ");
  const ini = $("precision").value.trim().toUpperCase();
  if (fmt === "numero") {
    const n = $("numero").value.trim();
    return n ? `N° ${n}, salle ${salle}` : "";
  }
  if (fmt === "initiale_nom") return ini && nom ? `${ini}. ${nom}, salle ${salle}` : "";
  const civ = civilite();
  if (!civ || !nom) return "";
  return `${civ} ${nom}${ini ? " " + ini + "." : ""} est ${civ === "Mme" ? "attendue" : "attendu"} en salle ${salle}`;
}

function majApercu() {
  const p = phrase();
  $("apercu").textContent = p || "L'aperçu du message s'affichera ici.";
  $("apercu").classList.toggle("vide-apercu", !p);
}

// Affiche seulement les champs utiles au format d'appel en vigueur.
function majFormulaire() {
  const fmt = format();
  const nomAffiche = fmt !== "numero";
  $("formulaire").dataset.format = fmt;
  $("civilite").hidden = fmt !== "civilite_nom";
  document.querySelectorAll("input[name=civilite]").forEach((r) => { r.required = fmt === "civilite_nom"; });
  $("champ-nom").hidden = !nomAffiche;
  $("nom").required = nomAffiche;
  $("champ-precision").hidden = !nomAffiche;
  $("precision").required = fmt === "initiale_nom";
  $("precision").placeholder = fmt === "initiale_nom" ? "obligatoire" : "facultatif";
  $("champ-precision").title = fmt === "initiale_nom" ? "" : "À remplir seulement en cas d'homonymes";
  $("champ-numero").hidden = nomAffiche;
  $("numero").required = !nomAffiche;
  $("champ-prononciation").hidden = !nomAffiche || etat?.annonce_vocale !== "complete";
  majApercu();
}

function afficherChoix() {
  $("page-choix").hidden = false;
  $("page-appel").hidden = true;
  $("titre").textContent = "Appel patient";
  $("sous-titre").textContent = etat.cabinet;
  const salles = sallesPermises();
  $("choix-salles").replaceChildren(...(salles.length ? salles.map((s) =>
    elt("a", { href: `/appel?salle=${encodeURIComponent(s.salle)}` },
      elt("strong", {}, `Salle ${s.salle}`),
      elt("span", { class: "aide" }, [s.pole, s.praticien || "Praticien non renseigné"].filter(Boolean).join(" · "))))
    : [elt("p", { class: "vide" }, "Aucune salle n'est autorisée pour ce poste.")]));
}

function statutBadge(a) {
  if (a.statut === "affiche") return elt("span", { class: "badge affiche" }, "À l'écran");
  if (a.statut === "attente") return elt("span", { class: "badge attente" }, "En attente");
  const maintenant = Date.now() / 1000 + decalage;
  return elt("span", { class: "badge" }, `Affiché ${ilYa(maintenant - a.affiche_a)}`);
}

function afficherAppels() {
  const e = etat;
  const s = sallesPermises().find((x) => x.salle === salle);
  if (!s) {
    afficherChoix();
    if (!salleInconnueSignalee) notifier(`La salle ${salle} n'existe pas ou n'est pas autorisée pour ce poste.`, true);
    salleInconnueSignalee = true;
    return;
  }
  $("page-choix").hidden = true;
  $("page-appel").hidden = false;
  $("titre").textContent = `Salle ${salle}`;
  $("sous-titre").textContent = [s.pole, s.praticien].filter(Boolean).join(" · ") || e.cabinet;
  document.title = `Appel – salle ${salle}`;
  $("titre-liste").textContent = `Appels de la salle ${salle}`;
  majFormulaire();

  const appels = [e.actuel, ...e.attente, ...e.recents].filter((a) => a && a.salle === salle);
  $("aucun-appel").hidden = appels.length > 0;
  $("liste-appels").replaceChildren(...appels.map((a) =>
    elt("li", {},
      elt("div", { class: "appel-texte" }, elt("strong", {}, a.identite), statutBadge(a)),
      elt("div", { class: "actions" },
        elt("button", { class: "bouton secondaire petit", type: "button", onclick: () => action("/api/rappel", a.id, "Patient rappelé.") }, "Rappeler"),
        elt("button", { class: "bouton danger petit", type: "button", onclick: () => action("/api/annulation", a.id, "Appel annulé.") }, "Annuler")))));
}

function afficherVerrou() {
  // Aucun nom de patient ne reste dans la page d'un poste verrouillé.
  $("formulaire").reset();
  majApercu();
  $("liste-appels").replaceChildren();
  const notification = document.querySelector(".notification");
  if (notification) { notification.textContent = ""; notification.classList.remove("visible"); }
  $("page-choix").hidden = true;
  $("page-appel").hidden = true;
  $("page-verrou").hidden = false;
  $("titre").textContent = "Poste verrouillé";
  $("sous-titre").textContent = moi.nom || "";
  const liste = moi.utilisateurs || [];
  $("verrou-aucun").hidden = liste.length > 0;
  $("form-verrou").hidden = liste.length === 0;
  const choisi = $("verrou-utilisateur").value;
  $("verrou-utilisateur").replaceChildren(...liste.map((u) => elt("option", { value: u.id }, u.nom)));
  if (liste.some((u) => u.id === choisi)) $("verrou-utilisateur").value = choisi;
}

function rendre() {
  if (!etat) return;
  $("fermer-session").hidden = !(moi.partage && !moi.verrouille);
  if (moi.verrouille) return afficherVerrou();
  $("page-verrou").hidden = true;
  if (!salle) afficherChoix(); else afficherAppels();
}

async function recharger() {
  accesPromesse = null; // force une nouvelle lecture de /api/moi
  const lu = await chargerAcces();
  if (Object.keys(lu).length) moi = lu; // lecture en échec : on garde l'accès connu, verrou compris
  const rep = await fetch("/api/etat", { cache: "no-store" });
  if (rep.ok) { etat = await rep.json(); decalage = etat.maintenant - Date.now() / 1000; }
  rendre();
}

async function action(url, id, message) {
  try { await envoyerJson(url, { id }); notifier(message); }
  catch (err) { notifier(err.message, true); }
}

$("formulaire").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const bouton = $("bouton-appeler");
  const fmt = format();
  const nominatif = fmt !== "numero";
  bouton.disabled = true;
  try {
    const appel = await envoyerJson("/api/appel", {
      salle, discret: $("discret").checked,
      civilite: fmt === "civilite_nom" ? civilite() : "",
      nom: nominatif ? $("nom").value : "",
      precision: nominatif ? $("precision").value : "",
      numero: nominatif ? "" : $("numero").value,
      prononciation: nominatif && !$("champ-prononciation").hidden ? $("prononciation").value : "",
    });
    notifier(`Appel envoyé : ${appel.identite}`);
    $("formulaire").reset();
    majFormulaire();
    (fmt === "civilite_nom" ? $("civ-mme") : nominatif ? $("nom") : $("numero")).focus();
  } catch (err) {
    notifier(err.message, true);
  } finally {
    bouton.disabled = false;
  }
});
["civilite", "nom", "precision", "numero", "discret"].forEach((id) => $(id).addEventListener("input", majFormulaire));

$("form-verrou").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("verrou-bouton").disabled = true;
  try {
    await envoyerJson("/api/session", { utilisateur: $("verrou-utilisateur").value, code: $("verrou-code").value });
    $("form-verrou").reset();
    await recharger();
  } catch (err) {
    notifier(err.message, true);
    $("verrou-code").select();
  } finally {
    $("verrou-bouton").disabled = false;
  }
});

$("fermer-session").addEventListener("click", async () => {
  try { await envoyerJson("/api/session/fin"); await recharger(); notifier("Session fermée."); }
  catch (err) { notifier(err.message, true); }
});

chargerAcces().then((m) => {
  moi = m;
  ecouterEtat((e) => {
    etat = e;
    decalage = e.maintenant - Date.now() / 1000;
    if (!!e.verrouille !== !!moi.verrouille) return recharger(); // verrouillage ou déverrouillage côté serveur
    rendre();
  }, $("connexion"));
});
// Rafraîchit les « il y a x min » sans attendre le serveur.
setInterval(() => { if (etat && salle && !moi.verrouille) afficherAppels(); }, 30000);
