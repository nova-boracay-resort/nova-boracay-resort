(() => {
  if (document.getElementById("nova-concierge")) return;
  const csrfToken = document.currentScript?.dataset.csrf || "";
  const root = document.createElement("div");
  root.id = "nova-concierge";
  root.innerHTML = `
    <style>
      #nova-concierge{position:fixed;right:18px;bottom:18px;z-index:9999;font:14px/1.45 system-ui,sans-serif;color:#18231f}
      #nova-chat-toggle{border:0;border-radius:28px;padding:13px 18px;background:#173f35;color:white;box-shadow:0 5px 22px #0003;cursor:pointer}
      #nova-chat-panel{display:none;width:min(340px,calc(100vw - 36px));height:430px;margin-bottom:10px;background:#fff;border:1px solid #d9e3dd;border-radius:16px;box-shadow:0 8px 30px #0003;overflow:hidden}
      #nova-chat-head{background:#173f35;color:#fff;padding:14px 16px;font-weight:700}
      #nova-chat-log{height:300px;overflow:auto;padding:12px;background:#f7faf8}
      .nova-msg{padding:9px 11px;border-radius:12px;margin:7px 0;max-width:90%;white-space:pre-wrap}
      .nova-bot{background:#e7f0eb;margin-right:auto}.nova-user{background:#dce9ff;margin-left:auto}
      #nova-chat-actions{display:flex;flex-wrap:wrap;gap:6px;padding:8px}
      #nova-chat-actions button{border:1px solid #b8cbc0;background:#fff;border-radius:18px;padding:6px 9px;cursor:pointer}
      #nova-chat-compose{display:flex;gap:6px;padding:8px}#nova-chat-message{min-width:0;flex:1;border:1px solid #b8cbc0;border-radius:18px;padding:9px;font:inherit}#nova-chat-compose button,#nova-chat-send-inquiry{border:0;border-radius:18px;padding:8px 12px;background:#173f35;color:white;cursor:pointer}#nova-chat-contact{display:none;padding:10px;border-top:1px solid #d9e3dd;max-height:45%;overflow:auto}#nova-chat-contact label{display:block;font-size:12px;margin:6px 0}#nova-chat-contact input,#nova-chat-contact select{box-sizing:border-box;width:100%;padding:8px;border:1px solid #cbd8d0;border-radius:8px}#nova-chat-status{font-size:12px;color:#53645a}#nova-chat-book{display:block;text-align:center;padding:10px;background:#173f35;color:white;text-decoration:none}
    </style>
    <section id="nova-chat-panel" aria-label="NOVA guest concierge">
      <div id="nova-chat-head">NOVA Guest Concierge</div>
      <div id="nova-chat-log" aria-live="polite"><div class="nova-msg nova-bot">Hello! Welcome to NOVA Boracay Resort. I can help with room rates, booking steps, location, and guest inquiries.</div></div>
      <div id="nova-chat-actions">
        <button type="button" data-q="rates">Room rates</button>
        <button type="button" data-q="booking">How to book</button>
        <button type="button" data-q="availability">Availability</button>
        <button type="button" data-q="location">Location</button>
        <button type="button" data-q="payment">Payment</button>
      </div>
      <form id="nova-chat-compose"><input id="nova-chat-message" maxlength="500" placeholder="Type your question…" required><button type="submit">Send</button></form><button id="nova-chat-send-inquiry" type="button">Send an inquiry to NOVA</button><form id="nova-chat-contact"><strong>Send your inquiry</strong><label>Your name<input name="guest_name" maxlength="100" required></label><label>Mobile number<input name="phone" maxlength="25" placeholder="+63 9XX XXX XXXX" required></label><label>Email (optional)<input name="email" type="email" maxlength="254"></label><label>Inquiry type<select name="category"><option>Other</option><option>Reservation</option><option>Room availability</option><option>Cancellation / refund</option><option>Date change</option><option>Spa / massage</option></select></label><label>Check-in (optional)<input name="checkin" type="date"></label><label>Check-out (optional)<input name="checkout" type="date"></label><label>Guests<select name="guest_count"><option>1</option><option selected>2</option><option>3</option><option>4</option><option>5</option><option>6</option><option>7</option><option>8</option><option>9</option><option>10</option><option>11</option><option>12</option></select></label><label>Room preference<select name="room_preference"><option>Any suitable room</option><option>Couple room</option><option>Family room</option><option>Suite</option><option>Multiple rooms</option></select></label><input type="hidden" name="message" id="nova-chat-hidden-message"><button type="submit">Submit inquiry securely</button><p id="nova-chat-status" role="status">Inquiry only—not a confirmed booking.</p></form><a id="nova-chat-book" href="/section/contact-booking">Contact &amp; Booking</a>
    </section>
    <button id="nova-chat-toggle" type="button" aria-expanded="false">Chat with NOVA</button>`;
  document.body.appendChild(root);
  const panel = root.querySelector("#nova-chat-panel");
  const toggle = root.querySelector("#nova-chat-toggle");
  const log = root.querySelector("#nova-chat-log");
  toggle.addEventListener("click", () => {
    const open = panel.style.display !== "block";
    panel.style.display = open ? "block" : "none";
    toggle.setAttribute("aria-expanded", String(open));
  });
  const answers = {
    rates: "NOVA offers 10 Family Rooms for up to 12 guests per room and 6 Couple Rooms for up to 2 guests per room. Please contact NOVA for the current rate, exact room details and availability for your dates.",
    booking: "To request a booking, open Contact & Booking, provide your preferred dates and contact details, and submit your inquiry. The NOVA team must confirm your reservation.",
    availability: "Availability is not confirmed live in this chat. Please send your preferred check-in and check-out dates through Contact & Booking so the team can verify inventory.",
    location: "NOVA Boracay Resort is listed in Katipunan, Buruanga, Aklan, Philippines. Please contact the team for directions and travel arrangements.",
    payment: "For your security, do not share passwords, wallet PINs, or OTPs in chat. Wait for official payment instructions from NOVA and verify them directly with the resort."
  };
  function reply(key) {
    const msg = document.createElement("div");
    msg.className = "nova-msg nova-bot";
    msg.textContent = answers[key] || "I can help with room rates, booking steps, availability inquiries, location, and payment safety. For a personal inquiry, use Contact & Booking.";
    log.appendChild(msg);
    log.scrollTop = log.scrollHeight;
  }
  root.querySelectorAll("[data-q]").forEach(button => button.addEventListener("click", () => reply(button.dataset.q)));
  const transcript = [];
  const compose = root.querySelector("#nova-chat-compose");
  const chatInput = root.querySelector("#nova-chat-message");
  const contactForm = root.querySelector("#nova-chat-contact");
  const inquiryStatus = root.querySelector("#nova-chat-status");
  const hiddenMessage = root.querySelector("#nova-chat-hidden-message");
  function answerTyped(text) {
    const q = text.toLowerCase();
    if (/price|rate|cost|how much|presyo/.test(q)) return answers.rates;
    if (/book|reserve|reservation|booking/.test(q)) return answers.booking;
    if (/available|availability|vacant|date|check.?in|check.?out/.test(q)) return answers.availability;
    if (/where|location|address|directions|saan/.test(q)) return answers.location;
    if (/pay|payment|gcash|maya|deposit|refund/.test(q)) return answers.payment;
    if (/spa|massage/.test(q)) return "Please send your preferred date and number of guests. NOVA must confirm the service schedule and current rates.";
    return "I may not know that answer yet. Send your question to NOVA using the inquiry form. I cannot confirm room availability or payments.";
  }
  compose.addEventListener("submit", event => { event.preventDefault(); const question=chatInput.value.trim(); if(!question)return; const user=document.createElement("div"); user.className="nova-msg nova-user"; user.textContent=question; log.appendChild(user); const bot=document.createElement("div"); bot.className="nova-msg nova-bot"; bot.textContent=answerTyped(question); log.appendChild(bot); transcript.push("Guest: "+question); chatInput.value=""; log.scrollTop=log.scrollHeight; });
  root.querySelector("#nova-chat-send-inquiry").addEventListener("click", () => { contactForm.style.display=contactForm.style.display==="block"?"none":"block"; hiddenMessage.value=transcript.join("\n").slice(-1800)||"Guest sent an inquiry through the NOVA website chatbot."; });
  contactForm.addEventListener("submit", async event => { event.preventDefault(); hiddenMessage.value=transcript.join("\n").slice(-1800)||"Guest sent an inquiry through the NOVA website chatbot."; inquiryStatus.textContent="Sending inquiry…"; const data=new FormData(contactForm); data.append("_csrf_token",csrfToken); try { const response=await fetch("/request",{method:"POST",body:new URLSearchParams(data),credentials:"same-origin"}); const html=await response.text(); if(!response.ok||!html.includes("NVR-"))throw new Error("Submission failed"); const ref=html.match(/NVR-[A-F0-9]{8}/); contactForm.reset(); contactForm.style.display="none"; const done=document.createElement("div"); done.className="nova-msg nova-bot"; done.textContent="Thank you! NOVA received your inquiry. Reference: "+(ref?ref[0]:"submitted")+". This is not a confirmed reservation."; log.appendChild(done); inquiryStatus.textContent="Inquiry submitted."; log.scrollTop=log.scrollHeight; } catch(error) { inquiryStatus.textContent="Could not submit. Please use the full Contact & Booking form."; } });
})();