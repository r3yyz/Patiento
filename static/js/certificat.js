const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const demande = params.get("suite") || "/";
const suite = demande.startsWith("/") && !demande.startsWith("//") ? demande : "/";  // chemin local uniquement
const port = /^\d+$/.test(params.get("port") || "") ? `:${params.get("port")}` : "";
const adresseHttps = `https://${location.hostname}${port}`;
$("continuer-quand-meme").href = $("continuer-quand-meme-2").href = adresseHttps + suite;

function systeme() {
  const ua = navigator.userAgent;
  if (/iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)) return "ios";
  if (/Android/.test(ua)) return "android";
  if (/Firefox\//.test(ua)) return "firefox";
  if (/Windows/.test(ua)) return "windows";
  if (/Macintosh/.test(ua)) return "mac";
  return "autre";
}

// Un échec de chargement en HTTPS signifie, ici, que le certificat n'est pas reconnu.
async function confianceHttps() {
  const arret = new AbortController();
  const minuteur = setTimeout(() => arret.abort(), 5000);
  try {
    await fetch(`${adresseHttps}/static/commun.css?v=${Date.now()}`, { mode: "no-cors", cache: "no-store", signal: arret.signal });
    return true;
  } catch (e) {
    return false;
  } finally {
    clearTimeout(minuteur);
  }
}

// Un bouton par appareil ; celui détecté est présélectionné, un clic affiche une autre procédure.
function afficherGuides() {
  const modeles = [...$("guides").content.querySelectorAll("section")];
  const boutons = modeles.map((m) => {
    const b = elt("button", {}, m.dataset.titre);
    b.type = "button";
    b.className = "bouton secondaire petit";
    b.addEventListener("click", () => choisir(m.dataset.os));
    return b;
  });
  function choisir(os) {
    modeles.forEach((m, i) => boutons[i].setAttribute("aria-pressed", String(m.dataset.os === os)));
    $("etapes").replaceChildren(modeles.find((m) => m.dataset.os === os).cloneNode(true));
  }
  $("appareils").replaceChildren(...boutons);
  choisir(systeme());
}
function elt(tag, attrs, texte) { const e = document.createElement(tag); e.textContent = texte; return e; }

async function verifier() {
  if (location.protocol === "https:") {
    $("verif").hidden = true; $("deja").hidden = false; $("guide").hidden = false;
    $("guide").querySelector("h2").textContent = "Équiper un autre appareil";
    $("reessayer").hidden = $("sans-installer").hidden = true;
    return afficherGuides();
  }
  if (await confianceHttps()) return location.replace(adresseHttps + suite);
  const autoriteLocale = (await fetch("/certificat.crt", { method: "HEAD", cache: "no-store" })).ok;
  $("verif").hidden = true;
  if (!autoriteLocale) { $("sans-autorite").hidden = false; return; }
  afficherGuides();
  $("guide").hidden = false;
}

$("reessayer").addEventListener("click", async () => {
  $("toujours").hidden = true;
  if (await confianceHttps()) return location.replace(adresseHttps + suite);
  $("toujours").hidden = false;
});

verifier();
