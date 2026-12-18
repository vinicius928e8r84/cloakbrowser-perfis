const toggle = document.querySelector('[data-nav-toggle]');
const nav = document.querySelector('[data-nav]');
function menu(open) {
  nav.classList.toggle('is-open', open);
  document.body.classList.toggle('nav-open', open);
  toggle.setAttribute('aria-expanded', String(open));
}
document.addEventListener('click', event => {
  const el = event.target;
  if (toggle.contains(el)) menu(!nav.classList.contains('is-open'));
  else if (!nav.contains(el) || el.closest('a')) menu(false);
  const step = el.closest('[data-step]');
  if (step) {
    const input = step.parentNode.querySelector('input');
    if (step.dataset.step === '+') input.stepUp(); else input.stepDown();
    input.dispatchEvent(new Event('change',{bubbles:true}));
  }
  const thumb = el.closest('[data-thumb]');
  if (thumb) {
    const gallery = thumb.closest('.gallery');
    gallery.querySelectorAll('.thumb').forEach(button => button.classList.toggle('is-active',button===thumb));
    const image=gallery.querySelector('.stage img');
    image.removeAttribute('srcset'); image.src=thumb.dataset.thumb; image.alt=thumb.querySelector('img').alt;
    image.parentElement.style.setProperty('--r',thumb.dataset.ratio);
  }
});
document.addEventListener('keydown',event=>{if(event.key==='Escape' && nav.classList.contains('is-open')){menu(false);toggle.focus();}});
matchMedia('(min-width:990px)').addEventListener('change',()=>menu(false));
document.addEventListener('change',event=>{
  const select=event.target;
  if(select.matches('[data-sort]')){
    const url=new URL(location.href);url.searchParams.set('sort_by',select.value);url.searchParams.delete('page');location.assign(url);
  }
  if(select.matches('[data-variant]')){
    const url=new URL(location.href);url.searchParams.set('variant',select.value);location.assign(url);
  }
});
