(() => {
  if (document.getElementById("nova-concierge")) return;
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
      #nova-chat-book{display:block;text-align:center;padding:10px;background:#173f35;color:white;text-decoration:none}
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
      <a id="nova-chat-book" href="/section/contact-booking">Contact &amp; Booking</a>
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
    rates: "Our published rates are Comfort Room: ₱12,500 per room per night, and Premium Room: ₱15,500 per room per night. Please confirm the final rate and inclusions with NOVA for your dates.",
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
})();