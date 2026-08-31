/**
 * Sonde périodiquement le nombre de messages de support non lus et :
 * 1. met à jour le badge de la nav en direct (sans recharger la page)
 * 2. déclenche une notification navigateur (Web Notification API) si le
 *    compte a augmenté depuis le dernier sondage.
 *
 * Notification LOCALE au navigateur (tant que l'onglet est ouvert) — pas un
 * vrai push serveur. Suffisant pour la démonstration.
 */
(function () {
  const INTERVALLE_MS = 15000;
  let dernierCompte = null;

  if ("Notification" in window && Notification.permission === "default") {
    Notification.requestPermission();
  }

  function majBadge(compte) {
    const badge = document.getElementById("badge-support-nav");
    if (!badge) return;
    if (compte > 0) {
      badge.textContent = compte;
      badge.style.display = "inline-block";
    } else {
      badge.style.display = "none";
    }
  }

  async function verifier() {
    try {
      const res = await fetch("/api/notifications/etat");
      if (!res.ok) return;
      const data = await res.json();

      majBadge(data.non_lus);

      if (
        dernierCompte !== null &&
        data.non_lus > dernierCompte &&
        "Notification" in window &&
        Notification.permission === "granted"
      ) {
        new Notification("A Sara Doni Doni", {
          body: "Nouveau message support reçu.",
          icon: "/static/img/produits/refrigerateur.svg",
        });
      }
      dernierCompte = data.non_lus;
    } catch (e) {
      // silencieux — le polling reprendra au prochain intervalle
    }
  }

  verifier();
  setInterval(verifier, INTERVALLE_MS);
})();
