document.addEventListener('DOMContentLoaded',()=>{
 const toggle=document.querySelector('.menu-toggle'),nav=document.querySelector('.main-nav');
 if(toggle&&nav){toggle.addEventListener('click',()=>{const open=nav.classList.toggle('open');toggle.setAttribute('aria-expanded',String(open));toggle.setAttribute('aria-label',open?'Close navigation':'Open navigation');toggle.textContent=open?'×':'☰'});nav.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{nav.classList.remove('open');toggle.setAttribute('aria-expanded','false');toggle.textContent='☰'}))}
 const track=document.querySelector('.gallery-track'),items=[...document.querySelectorAll('.gallery-item')],box=document.querySelector('.lightbox'),img=box?.querySelector('img'),caption=box?.querySelector('p');let index=0,autoGallery=null;
 const galleryStep=()=>{if(!track||!items.length)return;const card=items[0],gap=parseFloat(getComputedStyle(track).columnGap||getComputedStyle(track).gap)||16;return card.getBoundingClientRect().width+gap;};
 const moveGallery=dir=>{if(!track||!items.length)return;const step=galleryStep()||300;const max=track.scrollWidth-track.clientWidth;if(dir>0&&track.scrollLeft>=max-8)track.scrollTo({left:0,behavior:'smooth'});else if(dir<0&&track.scrollLeft<=8)track.scrollTo({left:max,behavior:'smooth'});else track.scrollBy({left:dir*step,behavior:'smooth'});};
 const stopAuto=()=>{if(autoGallery){clearInterval(autoGallery);autoGallery=null;}};
 const startAuto=()=>{stopAuto();if(!track||matchMedia('(prefers-reduced-motion: reduce)').matches)return;autoGallery=setInterval(()=>moveGallery(1),3800);};
 document.querySelector('[data-gallery-prev]')?.addEventListener('click',()=>{moveGallery(-1);startAuto();});document.querySelector('[data-gallery-next]')?.addEventListener('click',()=>{moveGallery(1);startAuto();});
 const shell=document.querySelector('.gallery-shell');shell?.addEventListener('mouseenter',stopAuto);shell?.addEventListener('mouseleave',startAuto);shell?.addEventListener('focusin',stopAuto);shell?.addEventListener('focusout',startAuto);shell?.addEventListener('touchstart',stopAuto,{passive:true});shell?.addEventListener('touchend',()=>setTimeout(startAuto,2500),{passive:true});startAuto();
 function show(i){if(!items.length||!box||!img||!caption)return;index=(i+items.length)%items.length;const item=items[index];img.src=item.dataset.full;img.alt=item.querySelector('img')?.alt||'';caption.textContent=item.dataset.caption||'';box.classList.add('open');box.setAttribute('aria-hidden','false');document.body.style.overflow='hidden';box.querySelector('.lightbox-close')?.focus()}
 function close(){if(!box)return;box.classList.remove('open');box.setAttribute('aria-hidden','true');document.body.style.overflow=''}
 items.forEach((item,i)=>item.addEventListener('click',()=>show(i)));box?.querySelector('.lightbox-close')?.addEventListener('click',close);box?.querySelector('.lightbox-prev')?.addEventListener('click',()=>show(index-1));box?.querySelector('.lightbox-next')?.addEventListener('click',()=>show(index+1));box?.addEventListener('click',e=>{if(e.target===box)close()});
 document.addEventListener('keydown',e=>{if(!box?.classList.contains('open'))return;if(e.key==='Escape')close();if(e.key==='ArrowLeft')show(index-1);if(e.key==='ArrowRight')show(index+1)});
 const reveal=document.querySelectorAll('.reveal');if('IntersectionObserver'in window){const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{if(entry.isIntersecting){entry.target.classList.add('visible');observer.unobserve(entry.target)}}),{threshold:.12,rootMargin:'0px 0px -35px 0px'});reveal.forEach(el=>observer.observe(el))}else reveal.forEach(el=>el.classList.add('visible'));
 const today=(()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;})();
 const nextDay=value=>{if(!value)return today;const d=new Date(value+'T00:00:00');d.setDate(d.getDate()+1);return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;};
 document.querySelectorAll('form[action="/book"]').forEach(form=>{
  const ci=form.querySelector('input[name=checkin]'),co=form.querySelector('input[name=checkout]');
  if(ci)ci.min=today;
  if(co)co.min=nextDay(ci?.value);
  ci?.addEventListener('change',()=>{if(!ci.value)return;co.min=nextDay(ci.value);if(co.value&&co.value<=ci.value)co.value='';});
  form.addEventListener('submit',()=>{const button=form.querySelector('button[type=submit]');if(button&&!form.dataset.submitting){form.dataset.submitting='true';button.disabled=true;button.setAttribute('aria-busy','true');button.textContent='Sending request…';}});
 });
 document.querySelectorAll('.main-nav a').forEach(link=>{const target=new URL(link.href,location.origin);if(target.pathname===location.pathname&&target.pathname!=='/')link.setAttribute('aria-current','page');});
 document.querySelectorAll('img').forEach(image=>image.addEventListener('error',()=>{image.classList.add('image-unavailable');image.alt=image.alt+' (image unavailable)';},{once:true}));
 const video=document.querySelector('.spa-video'),videoStatus=document.querySelector('.video-status');
 if(video){
  video.muted=true;video.defaultMuted=true;video.autoplay=true;video.loop=true;video.playsInline=true;
  const showVideoError=()=>{if(videoStatus){videoStatus.textContent='Hindi ma-load ang video. Tingnan ang internet connection at subukang i-play muli.';videoStatus.hidden=false;}};
  const showTapHint=()=>{if(videoStatus){videoStatus.textContent='Naka-ready ang spa video. Kung hindi ito kusang nag-play, pindutin ang play dahil maaaring naka-block ang autoplay ng browser.';videoStatus.hidden=false;}};
  const clearVideoMessage=()=>{if(videoStatus)videoStatus.hidden=true;};
  video.addEventListener('error',showVideoError);
  video.addEventListener('playing',clearVideoMessage);
  video.addEventListener('canplay',clearVideoMessage);
  const startPreview=()=>{if(document.visibilityState!=='visible'||!video.paused||video.error)return;video.muted=true;const attempt=video.play();if(attempt&&typeof attempt.then==='function')attempt.then(clearVideoMessage).catch(showTapHint);};
  video.addEventListener('loadedmetadata',startPreview,{once:true});
  video.addEventListener('canplay',startPreview);
  if(document.visibilityState==='visible')startPreview();
  if('IntersectionObserver'in window){const videoObserver=new IntersectionObserver(entries=>{if(entries.some(entry=>entry.isIntersecting)){startPreview();videoObserver.disconnect();}},{threshold:.15});videoObserver.observe(video);}
  document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&video.paused&&!video.ended)startPreview();});
  video.addEventListener('click',()=>{if(video.paused&&!video.error){video.muted=true;video.play().then(clearVideoMessage).catch(showTapHint);}});
 }
 const shareButton=document.querySelector('.share-site'),shareFeedback=document.querySelector('.share-feedback');
 if(shareButton){shareButton.addEventListener('click',async()=>{const url=window.location.origin+window.location.pathname;try{if(navigator.share){await navigator.share({title:'NOVA Boracay Resort',text:'Discover NOVA Boracay Resort and upcoming Christmas campaign updates.',url});if(shareFeedback)shareFeedback.textContent='Thanks for sharing the NOVA Christmas spirit! 🎄🎁';}else if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(url);if(shareFeedback)shareFeedback.textContent='Christmas joy link copied! Share it with friends and family. 🎄';}else{if(shareFeedback)shareFeedback.textContent='Share the NOVA website with friends and family this Christmas. 🎄';}}catch(err){if(err?.name!=='AbortError'&&shareFeedback)shareFeedback.textContent='You can copy the NOVA website address and share the Christmas joy. 🎁';}});}
 const form=document.querySelector('#book form');form?.addEventListener('submit',e=>{const a=form.querySelector('[name=checkin]'),b=form.querySelector('[name=checkout]');if(a?.value&&b?.value&&b.value<=a.value){e.preventDefault();b.setCustomValidity('Check-out must be after check-in.');b.reportValidity();b.addEventListener('change',()=>b.setCustomValidity(''),{once:true})}});

 // Reservation inquiry: collect dates and send a clearly labelled inquiry to NOVA via WhatsApp.
 document.querySelectorAll('[data-whatsapp-inquiry]').forEach(form=>{
  const arrival=form.querySelector('[name=arrival]'),departure=form.querySelector('[name=departure]');
  const today=new Date();today.setHours(0,0,0,0);
  const iso=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
  const tomorrow=new Date(today);tomorrow.setDate(tomorrow.getDate()+1);
  if(arrival)arrival.min=iso(today);
  if(departure)departure.min=iso(tomorrow);
  arrival?.addEventListener('change',()=>{
   if(!arrival.value)return;
   const d=new Date(arrival.value+'T00:00:00');d.setDate(d.getDate()+1);
   departure.min=iso(d);
   if(departure.value&&departure.value<=arrival.value)departure.value='';
  });
  form.addEventListener('submit',event=>{
   event.preventDefault();
   if(!arrival?.value||!departure?.value||departure.value<=arrival.value){
    departure?.setCustomValidity('Departure date must be after arrival date.');
    departure?.reportValidity();return;
   }
   departure.setCustomValidity('');
   const data=new FormData(form);
   const message=[
    'Hello NOVA Boracay Resort, I would like to inquire about a stay.',
    'Name: '+data.get('guest_name'),
    'Arrival: '+data.get('arrival'),
    'Departure: '+data.get('departure'),
    'Guests: '+data.get('guests'),
    'Preferred room: '+data.get('room'),
    'Please confirm any complimentary inclusions, if available for my dates.',
    'Please send the confirmed total, reservation amount and payment schedule, official payment instructions, check-in/check-out details, and written cancellation/refund terms before I make any payment. Thank you.'
   ].join(String.fromCharCode(10));
   window.open('https://wa.me/639512707913?text='+encodeURIComponent(message),'_blank','noopener,noreferrer');
  });
 });

  // NOVA promo reels: muted autoplay only while a clip is visible; one clip at a time.
  const promoVideos=[...document.querySelectorAll('.nova-reels video')];
  const reducedMotion=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const stopOtherVideos=current=>promoVideos.forEach(other=>{if(other!==current){other.pause();}});
  promoVideos.forEach(video=>{
    video.muted=true;
    video.playsInline=true;
    video.addEventListener('play',()=>{stopOtherVideos(video);video.closest('.reel-video-wrap')?.classList.add('is-playing');});
    video.addEventListener('pause',()=>video.closest('.reel-video-wrap')?.classList.remove('is-playing'));
    video.addEventListener('timeupdate',()=>{
      if(video.currentTime>=15){
        video.currentTime=0;
        if(!video.paused)video.play().catch(()=>{});
      }
    });
    video.addEventListener('error',()=>{
      const card=video.closest('.reel-card');
      if(card){const note=card.querySelector('.reel-info p');if(note)note.textContent='Hindi ma-load ang video ngayon. Pindutin ang video source link para makita ang clip.';}
    });
  });
  if('IntersectionObserver'in window&&!reducedMotion){
    const reelObserver=new IntersectionObserver(entries=>{
      entries.forEach(entry=>{
        const video=entry.target;
        if(entry.isIntersecting&&entry.intersectionRatio>=.55){
          stopOtherVideos(video);
          video.muted=true;
          video.play().catch(()=>{});
        }else video.pause();
      });
    },{threshold:[0,.55,.8]});
    promoVideos.forEach(video=>reelObserver.observe(video));
  }

  // NOVA cinematic motion: reveal cards gently and show reel playback progress.
  const motionTargets=[...document.querySelectorAll('.section-heading,.intro-copy,.room-card,.gallery-item,.feature-row,.promo-card,.guide-card,.faq-list details,.reel-card,.booking-panel')];
  if('IntersectionObserver' in window && !reducedMotion){
    const motionObserver=new IntersectionObserver(entries=>entries.forEach(entry=>{
      if(entry.isIntersecting){entry.target.classList.add('nova-in-view');motionObserver.unobserve(entry.target);}
    }),{threshold:.12,rootMargin:'0px 0px -28px 0px'});
    motionTargets.forEach((element,index)=>{
      element.classList.add('nova-motion-item');
      element.style.transitionDelay=(Math.min(index%5,4)*65)+'ms';
      motionObserver.observe(element);
    });
  }else motionTargets.forEach(element=>element.classList.add('nova-in-view'));
  promoVideos.forEach(video=>{
    const wrap=video.closest('.reel-video-wrap');
    if(!wrap)return;
    const progress=document.createElement('div');
    progress.className='reel-progress';progress.setAttribute('aria-hidden','true');
    const fill=document.createElement('span');progress.appendChild(fill);wrap.appendChild(progress);
    video.addEventListener('timeupdate',()=>{
      const duration=Math.min(video.duration||15,15);
      fill.style.transform='scaleX('+Math.max(0,Math.min(1,video.currentTime/duration))+')';
    });
    video.addEventListener('ended',()=>{fill.style.transform='scaleX(0)';});
    video.addEventListener('play',()=>video.closest('.reel-card')?.classList.add('is-playing'));
    video.addEventListener('pause',()=>video.closest('.reel-card')?.classList.remove('is-playing'));
  });

 const roomModal=document.querySelector('#nova-room-modal');
 const roomDetails={comfort:{kicker:'ESSENTIAL STAY',title:'Comfort Room',price:'₱12,500 / room · night',description:'An inviting stay for guests who value comfort, simplicity and a relaxing island break.',image:'https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1600&q=85',alt:'Illustrative comfort room interior'},premium:{kicker:'PREMIUM COLLECTION',title:'Premium Room',price:'₱15,500 / room · night',description:'An elevated room experience with a refined atmosphere and thoughtful comfort details.',image:'https://images.unsplash.com/photo-1582719508461-905c673771fd?auto=format&fit=crop&w=1600&q=85',alt:'Illustrative premium suite interior'}};
 let roomModalOpener=null;
 const closeRoomModal=()=>{if(!roomModal)return;roomModal.classList.remove('is-open');roomModal.setAttribute('aria-hidden','true');document.body.style.overflow='';roomModalOpener?.focus();};
 document.querySelectorAll('[data-room-open]').forEach(button=>button.addEventListener('click',()=>{const d=roomDetails[button.dataset.roomOpen];if(!d||!roomModal)return;roomModalOpener=button;document.querySelector('#nova-room-modal-kicker').textContent=d.kicker;document.querySelector('#nova-room-modal-title').textContent=d.title;document.querySelector('#nova-room-modal-price').textContent=d.price;document.querySelector('#nova-room-modal-description').textContent=d.description;const photo=document.querySelector('#nova-room-modal-image');photo.src=d.image;photo.alt=d.alt;document.querySelector('#nova-room-modal-request').href='/section/contact-booking?room='+encodeURIComponent(d.title);roomModal.classList.add('is-open');roomModal.setAttribute('aria-hidden','false');document.body.style.overflow='hidden';roomModal.querySelector('.nova-room-modal-close')?.focus();}));
 roomModal?.querySelectorAll('[data-room-close]').forEach(button=>button.addEventListener('click',closeRoomModal));
 document.addEventListener('keydown',event=>{if(roomModal?.classList.contains('is-open')&&event.key==='Escape')closeRoomModal();});

});