document.addEventListener('DOMContentLoaded',()=>{
 const toggle=document.querySelector('.menu-toggle'),nav=document.querySelector('.main-nav');
 if(toggle&&nav){toggle.addEventListener('click',()=>{const open=nav.classList.toggle('open');toggle.setAttribute('aria-expanded',String(open));toggle.setAttribute('aria-label',open?'Close navigation':'Open navigation');toggle.textContent=open?'×':'☰'});nav.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{nav.classList.remove('open');toggle.setAttribute('aria-expanded','false');toggle.textContent='☰'}))}
 const items=[...document.querySelectorAll('.gallery-item')],box=document.querySelector('.lightbox'),img=box?.querySelector('img'),caption=box?.querySelector('p');let index=0;
 function show(i){if(!items.length||!box||!img||!caption)return;index=(i+items.length)%items.length;const item=items[index];img.src=item.dataset.full;img.alt=item.querySelector('img')?.alt||'';caption.textContent=item.dataset.caption||'';box.classList.add('open');box.setAttribute('aria-hidden','false');document.body.style.overflow='hidden';box.querySelector('.lightbox-close')?.focus()}
 function close(){if(!box)return;box.classList.remove('open');box.setAttribute('aria-hidden','true');document.body.style.overflow=''}
 items.forEach((item,i)=>item.addEventListener('click',()=>show(i)));box?.querySelector('.lightbox-close')?.addEventListener('click',close);box?.querySelector('.lightbox-prev')?.addEventListener('click',()=>show(index-1));box?.querySelector('.lightbox-next')?.addEventListener('click',()=>show(index+1));box?.addEventListener('click',e=>{if(e.target===box)close()});
 document.addEventListener('keydown',e=>{if(!box?.classList.contains('open'))return;if(e.key==='Escape')close();if(e.key==='ArrowLeft')show(index-1);if(e.key==='ArrowRight')show(index+1)});
 const reveal=document.querySelectorAll('.reveal');if('IntersectionObserver'in window){const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{if(entry.isIntersecting){entry.target.classList.add('visible');observer.unobserve(entry.target)}}),{threshold:.12,rootMargin:'0px 0px -35px 0px'});reveal.forEach(el=>observer.observe(el))}else reveal.forEach(el=>el.classList.add('visible'));
 document.querySelectorAll('input[type=date]').forEach(input=>{input.min=new Date().toISOString().slice(0,10)});const ci=document.querySelector('input[name=checkin]'),co=document.querySelector('input[name=checkout]');ci?.addEventListener('change',()=>{if(ci.value){co.min=ci.value;if(co.value&&co.value<=ci.value)co.value=''}});
 const video=document.querySelector('.spa-video'),videoStatus=document.querySelector('.video-status');
 if(video){
  const showVideoError=()=>{if(videoStatus)videoStatus.hidden=false;};
  const clearVideoError=()=>{if(videoStatus)videoStatus.hidden=true;};
  video.addEventListener('error',showVideoError);
  video.addEventListener('playing',clearVideoError);
  video.addEventListener('canplay',clearVideoError);
  video.addEventListener('click',()=>{if(video.error){video.load();video.play().catch(()=>showVideoError());}});
  const startPreview=()=>{if(video.muted){const p=video.play();if(p&&typeof p.catch==='function')p.catch(()=>{});}};
  if(document.visibilityState==='visible')startPreview();
  document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&video.paused&&!video.ended)startPreview();});
 }
 const form=document.querySelector('#book form');form?.addEventListener('submit',e=>{const a=form.querySelector('[name=checkin]'),b=form.querySelector('[name=checkout]');if(a?.value&&b?.value&&b.value<=a.value){e.preventDefault();b.setCustomValidity('Check-out must be after check-in.');b.reportValidity();b.addEventListener('change',()=>b.setCustomValidity(''),{once:true})}});
});