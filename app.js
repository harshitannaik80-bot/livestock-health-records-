// Livestock Health Record Management - small UI helpers
(function () {
  // Mobile menu toggle
  var menuBtn = document.getElementById('menuBtn');
  var nav = document.getElementById('nav');
  if (menuBtn && nav) {
    menuBtn.addEventListener('click', function () {
      var open = nav.classList.toggle('show');
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // Confirm before destructive actions: <form data-confirm="message">
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (!window.confirm(f.getAttribute('data-confirm'))) e.preventDefault();
    });
  });

  // Tabs on the animal page (History / Health / Vaccinations)
  var tabs = document.querySelectorAll('.tab[data-tab]');
  function show(id) {
    var found = false;
    tabs.forEach(function (t) {
      var on = t.getAttribute('data-tab') === id;
      t.classList.toggle('active', on);
      if (on) found = true;
    });
    if (!found) return;
    document.querySelectorAll('.panel').forEach(function (p) {
      p.classList.toggle('active', p.id === id);
    });
  }
  if (tabs.length) {
    tabs.forEach(function (t) {
      t.addEventListener('click', function () {
        var id = t.getAttribute('data-tab');
        show(id);
        history.replaceState(null, '', '#' + id);
      });
    });
    if (location.hash) show(location.hash.slice(1));
  }

  // Vaccination form: next due date must be after the given date
  var given = document.querySelector('input[name="given_date"]');
  var due = document.querySelector('input[name="next_due_date"]');
  if (given && due) {
    var sync = function () { if (given.value) due.min = given.value; };
    given.addEventListener('change', sync); sync();
  }

  // Signup: live password match check
  var pw = document.querySelector('input[name="password"][autocomplete="new-password"]');
  var cf = document.querySelector('input[name="confirm"]');
  if (pw && cf) {
    var check = function () {
      cf.setCustomValidity(cf.value && cf.value !== pw.value ? 'Passwords do not match' : '');
    };
    pw.addEventListener('input', check); cf.addEventListener('input', check);
  }
})();
