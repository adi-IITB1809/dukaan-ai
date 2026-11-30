// DukaanAI front end: speak -> /api/parse -> confirm -> /api/confirm -> refresh.
const $ = (selector) => document.querySelector(selector);
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const KIND_LABELS = {
  credit: "उधार",
  payment: "जमा",
  credit_sale: "उधार बिक्री",
  cash_sale: "नकद बिक्री",
  add_stock: "स्टॉक आया",
  opening: "शुरुआती बाकी",
};

let pending = null; // the entry waiting for the shopkeeper's yes or no

async function api(url, body) {
  const options = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : undefined;
  const response = await fetch(url, options);
  return response.json();
}

// Speak a reply aloud. The timeout stops the app waiting if no Hindi voice exists.
function say(text) {
  return new Promise((resolve) => {
    speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "hi-IN";
    utterance.onend = resolve;
    speechSynthesis.speak(utterance);
    setTimeout(resolve, 9000);
  });
}

// Listen once and return the transcript.
function listen() {
  return new Promise((resolve, reject) => {
    if (!Recognition) {
      return reject(new Error("no speech recognition"));
    }
    const recognition = new Recognition();
    recognition.lang = "hi-IN";
    recognition.onresult = (event) => resolve(event.results[0][0].transcript);
    recognition.onerror = reject;
    recognition.onend = () => resolve("");
    recognition.start();
  });
}

function row(left, right, rightClass = "") {
  return `<div class="row"><span>${left}</span><span class="${rightClass}">${right}</span></div>`;
}

async function refresh() {
  const data = await api("/api/state");
  $("#customers").innerHTML = data.customers
    .map((c) => row(`${c.hi} <small>${c.name}</small>`, `₹${c.balance}`, c.balance > 0 ? "debt" : ""))
    .join("");
  $("#items").innerHTML = data.items
    .map((i) => row(`${i.hi} <small>${i.name}</small>`, `${i.qty} ${i.unit}`, i.qty < i.minimum ? "low" : ""))
    .join("");
  $("#restock").innerHTML = data.restock.length
    ? data.restock.map((i) => row(i.hi, `${i.qty} ${i.unit} (कम से कम ${i.minimum})`, "low")).join("")
    : row("अभी कुछ कम नहीं है", "");
  $("#history").innerHTML = data.history
    .map((h) => {
      const what = `${h.customer || h.item || ""} · ${KIND_LABELS[h.kind] || h.kind}`;
      const amount = h.amount ? ` ₹${h.amount}` : "";
      const time = new Date(h.ts * 1000).toLocaleTimeString();
      return row(what + amount, `<small>${h.speaker} · ${time}</small>`);
    })
    .join("");
}

function showCard(text) {
  $("#cardtext").textContent = text;
  $("#card").style.display = "block";
}

function hideCard() {
  $("#card").style.display = "none";
}

// Send what was heard to the server, read the proposed entry aloud, then wait for yes or no.
async function submit(text) {
  $("#heard").textContent = "सुना: " + text;
  const result = await api("/api/parse", { text });
  $("#say").textContent = result.say;
  pending = result.pending || null;
  pending ? showCard(result.say) : hideCard();
  await say(result.say);
  if (pending) {
    await waitForAnswer();
  }
}

async function waitForAnswer() {
  try {
    const answer = await listen();
    if (/हाँ|हां|haan|ठीक|सही|yes/i.test(answer)) {
      decide(true);
    } else if (/नहीं|nahi|गलत/i.test(answer)) {
      decide(false);
    }
  } catch (error) {
    // No microphone: the shopkeeper can use the buttons instead.
  }
}

async function decide(accepted) {
  if (!pending) {
    return;
  }
  const entry = pending;
  pending = null;
  hideCard();
  if (!accepted) {
    $("#say").textContent = "रद्द किया";
    return say("रद्द किया");
  }
  const result = await api("/api/confirm", { pending: entry, speaker: $("#who").value });
  $("#say").textContent = result.say;
  refresh();
  say(result.say);
}

$("#mic").onclick = async () => {
  $("#mic").classList.add("on");
  try {
    submit(await listen());
  } catch (error) {
    $("#say").textContent = "माइक उपलब्ध नहीं, नीचे टाइप करें";
  }
  $("#mic").classList.remove("on");
};
$("#yes").onclick = () => decide(true);
$("#no").onclick = () => decide(false);
$("#typed").onsubmit = (event) => {
  event.preventDefault();
  if ($("#text").value) {
    submit($("#text").value);
  }
  $("#text").value = "";
};

refresh();
