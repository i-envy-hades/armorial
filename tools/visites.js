/* L'ARMORIAL — outil du curateur (tools/visites.html) : les visites comptées par jour (assets/chrome.js, compteVisite).
   Un document par jour, des champs p_<page> (pages vues) et fin_<jeu> (parties finies) ; on en fait deux tableaux, jour par jour. */
(async () => {
  "use strict";
  const $ = s => document.querySelector(s);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  await Compte.pret;
  function tableau(jours, prefixe, titre) {
    const cles = [...new Set(jours.flatMap(j => Object.keys(j).filter(k => k.startsWith(prefixe))))];
    const total = k => jours.reduce((s, j) => s + (+j[k] || 0), 0);
    cles.sort((a, b) => total(b) - total(a));
    if (!cles.length) return `<h2>${titre}</h2><p class="doux">Rien pour l'instant.</p>`;
    const max = Math.max(1, ...jours.map(j => cles.reduce((s, k) => s + (+j[k] || 0), 0)));
    return `<h2>${titre}</h2><div class="defile"><table><thead><tr><th>Jour</th><th>Total</th>${cles.map(k => `<th>${esc(k.slice(prefixe.length))}</th>`).join("")}</tr></thead><tbody>
      ${jours.map(j => { const t = cles.reduce((s, k) => s + (+j[k] || 0), 0); return `<tr><td>${esc(j.id)}</td><td>${t}<span class="barre" style="width:${(60 * t / max).toFixed(1)}px"></span></td>${cles.map(k => `<td>${+j[k] || ""}</td>`).join("")}</tr>`; }).join("")}
      <tr><th>Total</th><th>${cles.reduce((s, k) => s + total(k), 0)}</th>${cles.map(k => `<th>${total(k)}</th>`).join("")}</tr></tbody></table></div>`;
  }
  async function dessine() {
    const qui = $("#qui"), sortie = $("#sortie");
    if (!Compte.enLigne) { qui.innerHTML = `<span class="err">Pas de base en ligne configurée (data/compte.json).</span>`; return; }
    const connecte = !!Compte.uid();
    $("#b-compte").hidden = connecte; $("#b-relire").hidden = !connecte;
    if (!connecte) { qui.textContent = "Connectez-vous avec le compte du curateur."; sortie.innerHTML = ""; return; }
    let jours;
    try { jours = await Compte.visites.liste(); }
    catch (e) { qui.innerHTML = `<span class="err">Lecture refusée : ce compte n'est pas celui du curateur, ou les règles ne sont pas publiées (${esc(e.message)}).</span>`; sortie.innerHTML = ""; return; }
    qui.textContent = jours.length ? `${jours.length} jour${jours.length > 1 ? "s" : ""} comptés, du plus récent au plus ancien.` : "Aucune visite comptée pour l'instant.";
    sortie.innerHTML = tableau(jours, "p_", "Pages vues") + tableau(jours, "fin_", "Parties finies");
  }
  $("#b-compte").addEventListener("click", () => Compte.ouvre());
  $("#b-relire").addEventListener("click", dessine);
  if (Compte.surSynchro) Compte.surSynchro(dessine);
  dessine();
})();
