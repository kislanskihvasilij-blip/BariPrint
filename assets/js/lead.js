// BariPrint lead form (<dialog id="lead">): every [data-lead] opens it, data-dir preselects the direction.
// Owner decision: the form sends and stores NOTHING yet; on submit it clears itself and points to phone / MAX.
(() => {
  const box = document.getElementById('lead');
  if (!box || typeof box.showModal !== 'function') return;
  const form = box.querySelector('form[data-form="lead"]');
  const done = box.querySelector('.leadbox__done');
  const msg = box.querySelector('.leadbox__msg');
  const { phone, consent, direction } = form.elements;
  const PHONE_DIGITS = /^\d{10,15}$/;
  const rules = [
    [phone, () => PHONE_DIGITS.test(phone.value.replace(/\D/g, ''))],
    [consent, () => consent.checked],
  ];
  const mark = (el, ok) => {
    el.setAttribute('aria-invalid', String(!ok));
    document.getElementById(el.getAttribute('aria-describedby')).hidden = ok;
  };
  const view = (formOn) => { form.hidden = !formOn; done.hidden = formOn; };
  let from = null;

  form.noValidate = true; // our own messages: native bubbles can't be styled or read consistently
  document.addEventListener('click', (e) => {
    const b = e.target.closest('[data-lead]');
    if (!b) return;
    from = b;
    view(true);
    if (b.dataset.dir) direction.value = b.dataset.dir;
    box.showModal();
  });
  rules.forEach(([el, ok]) => el.addEventListener(el.type === 'checkbox' ? 'change' : 'input', () => {
    if (el.getAttribute('aria-invalid') === 'true') mark(el, ok());
  }));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    let bad = null;
    rules.forEach(([el, ok]) => { const good = ok(); mark(el, good); if (!good && !bad) bad = el; });
    if (bad) { bad.focus(); return; }
    // FORMS: connect endpoint here (send FormData(form) to the owner's handler; until then nothing leaves the page)
    form.reset();
    rules.forEach(([el]) => el.removeAttribute('aria-invalid'));
    view(false);
    msg.focus();
  });
  box.querySelector('[data-lead-close]').addEventListener('click', () => box.close());
  box.addEventListener('click', (e) => { // backdrop only: a click on the dialog's own padding keeps it open
    const r = box.getBoundingClientRect();
    const out = e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    if (e.target === box && out) box.close();
  });
  box.addEventListener('close', () => { if (from && from.isConnected) from.focus(); });
})();
