(function () {
  const screen = document.getElementById('ussd-screen');
  const input = document.getElementById('ussd-input');
  const btnEnvoyer = document.getElementById('ussd-envoyer');
  const btnComposer = document.getElementById('ussd-composer');

  let etat = 'init';
  let contexte = {};

  const MENU_PRINCIPAL =
    "A SARA DONI DONI\n" +
    "*144#\n" +
    "1. Inscription\n" +
    "2. Consulter mon solde\n" +
    "3. Créer un objectif\n" +
    "4. Simuler un paiement\n" +
    "0. Quitter";

  function afficher(texte) {
    screen.textContent = texte;
  }

  function reinitialiser() {
    etat = 'init';
    contexte = {};
    afficher('Composez *144# et validez pour commencer.');
  }

  async function recupererSolde() {
    try {
      const res = await fetch('/mock/solde?telephone=demo');
      const data = await res.json();
      return data.solde;
    } catch (e) {
      return 50000;
    }
  }

  async function traiter(saisie) {
    saisie = (saisie || '').trim();

    if (etat === 'init') {
      if (saisie === '*144#') {
        etat = 'menu';
        afficher(MENU_PRINCIPAL);
      } else {
        afficher('Composez *144# puis validez.');
      }
      return;
    }

    if (etat === 'menu') {
      if (saisie === '1') {
        etat = 'inscription_nom';
        afficher('INSCRIPTION\nEntrez votre nom complet :');
      } else if (saisie === '2') {
        const solde = await recupererSolde();
        etat = 'fin';
        afficher('SOLDE MOBILE MONEY\nVotre solde disponible : ' + solde + ' FCFA\n\n0. Retour au menu');
      } else if (saisie === '3') {
        etat = 'objectif_montant';
        afficher('CRÉER UN OBJECTIF\nEntrez le montant cible (FCFA) :');
      } else if (saisie === '4') {
        etat = 'paiement_montant';
        afficher('SIMULER UN PAIEMENT\nEntrez le montant à prélever (FCFA) :');
      } else if (saisie === '0') {
        reinitialiser();
      } else {
        afficher('Option invalide.\n\n' + MENU_PRINCIPAL);
      }
      return;
    }

    if (etat === 'inscription_nom') {
      contexte.nom = saisie;
      etat = 'inscription_tel';
      afficher('Entrez votre numéro de téléphone :');
      return;
    }

    if (etat === 'inscription_tel') {
      contexte.telephone = saisie;
      etat = 'fin';
      afficher('Inscription réussie pour ' + contexte.nom + ' (' + contexte.telephone + ').\n' +
        'Connectez-vous sur l\'application web pour créer votre premier objectif.\n\n0. Retour au menu');
      return;
    }

    if (etat === 'objectif_montant') {
      const montant = parseInt(saisie, 10);
      if (isNaN(montant) || montant <= 0) {
        afficher('Montant invalide. Entrez un montant cible (FCFA) :');
        return;
      }
      contexte.montant = montant;
      etat = 'fin';
      afficher('Objectif de ' + montant + ' FCFA créé (simulation).\n' +
        'Un prélèvement quotidien sera calculé automatiquement.\n\n0. Retour au menu');
      return;
    }

    if (etat === 'paiement_montant') {
      const montant = parseInt(saisie, 10);
      if (isNaN(montant) || montant <= 0) {
        afficher('Montant invalide. Entrez un montant (FCFA) :');
        return;
      }
      try {
        const res = await fetch('/mock/debit', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ telephone: 'demo', montant: montant }),
        });
        const data = await res.json();
        etat = 'fin';
        afficher((data.succes ? 'PAIEMENT ACCEPTÉ\n' : 'PAIEMENT REFUSÉ\n') +
          data.message + '\nMontant : ' + montant + ' FCFA\n\n0. Retour au menu');
      } catch (e) {
        etat = 'fin';
        afficher('Erreur de connexion au service mock.\n\n0. Retour au menu');
      }
      return;
    }

    if (etat === 'fin') {
      if (saisie === '0') {
        etat = 'menu';
        afficher(MENU_PRINCIPAL);
      } else {
        afficher('Tapez 0 pour revenir au menu.');
      }
      return;
    }
  }

  btnComposer.addEventListener('click', function () {
    reinitialiser();
    traiter('*144#');
  });

  btnEnvoyer.addEventListener('click', function () {
    traiter(input.value);
    input.value = '';
  });

  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') {
      traiter(input.value);
      input.value = '';
    }
  });

  reinitialiser();
})();
