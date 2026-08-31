(function () {
  function animerCompteur(el) {
    const cible = parseInt(el.dataset.target, 10) || 0;
    const duree = 1200;
    const debut = performance.now();

    function tick(now) {
      const progression = Math.min(1, (now - debut) / duree);
      const valeur = Math.round(cible * (1 - Math.pow(1 - progression, 3)));
      el.textContent = valeur.toLocaleString('fr-FR');
      if (progression < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  const compteurs = document.querySelectorAll('.count-up');
  if (!compteurs.length) return;

  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        animerCompteur(entry.target);
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.4 });

  compteurs.forEach((el) => observer.observe(el));
})();
