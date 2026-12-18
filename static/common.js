const EMOJI = {
  "fresh grass":"🌿","flowers":"🌸","dried flowers":"💐","green apple":"🍏","rosemary":"🌿","thyme":"🌱",
  "herbs":"🌿","peat smoke":"🔥","smoke":"💨","dark chocolate":"🍫","coffee":"☕","sherry":"🍷",
  "liquorice":"🖤","coconut":"🥥","tobacco":"🚬","lemon":"🍋","pear":"🍐","vanilla":"🍦","orange":"🍊",
  "plum":"🟣","sea salt":"🧂","banana":"🍌","leather":"👞","mint":"🌱","honey":"🍯","caramel":"🍮",
  "tropical fruit":"🍍","candle wax":"🕯️","brown sugar":"🟤","creamy":"🥛","bitter":"😖",
  "strawberry":"🍓","almonds":"🌰","toasted cereal":"🥣","gentle spice":"✨","toffee":"🍬",
  "mixed spice":"🌶️","red wine":"🍷","oak":"🪵","dried fruit":"🍇","toasted corn":"🌽","cinnamon":"🍂",
  "cardamom":"🫛","raisins":"🍇","oysters":"🦪","sweet citrus":"🍊","black pepper":"🌶️","malt":"🌾"
};
const emo = f => EMOJI[f.toLowerCase()] || "🥃";

const QUIPS = {
  perfect:[
    "Flawless. Pedro is considering adopting you.",
    "Perfect score. Somebody check this person's passport, they might be Scottish.",
    "Human Reuters confirms: this palate is not fake news."
  ],
  great:[
    "Excellent nose. Upgraded to business class.",
    "Strong showing. Pedro would retweet this.",
    "Very good. More accurate than most opinion polls."
  ],
  ok:[
    "Not bad. Like a coalition government: some good parts, a lot of confusion.",
    "Respectable. Economy plus.",
    "Half right, half creative writing."
  ],
  low:[
    "Hmm. Your palate needs a visa.",
    "Bold choices. Wrong, but bold.",
    "That was less accurate than a Peruvian election forecast."
  ],
  zero:[
    "Zero points. Have you considered gin?",
    "Zero. Even the exit polls did better.",
    "Passport revoked. Please report to the bar for re-education."
  ]
};
function quip(points, max, bad){
  const r = max ? points / max : 0;
  const t = (points === max && bad === 0) ? "perfect" : r >= .7 ? "great" : r >= .4 ? "ok" : points > 0 ? "low" : "zero";
  const l = QUIPS[t];
  return l[(points * 7 + max * 3 + bad) % l.length];
}

const $ = (s, el=document) => el.querySelector(s);
function h(tag, attrs={}, ...kids){
  const e = document.createElement(tag);
  for (const [k,v] of Object.entries(attrs)){
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v);
  }
  for (const k of kids.flat()){
    if (k === null || k === undefined || k === false) continue;
    e.append(k.nodeType ? k : document.createTextNode(String(k)));
  }
  return e;
}
async function api(path, body){
  const r = await fetch(path, body === undefined ? {cache:"no-store"} :
    {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || ("Error " + r.status));
  return j;
}
function toast(msg){
  let t = $(".toast"); if (!t){ t = h("div",{class:"toast"}); document.body.append(t); }
  t.textContent = msg; t.style.display = "block";
  clearTimeout(t._h); t._h = setTimeout(() => t.style.display = "none", 3000);
}
function board(rows, myName, limit){
  const b = h("div",{class:"board"}, h("div",{class:"r hd"}, h("span",{},"POS"), h("span",{},"PASSENGER"), h("span",{class:"pt"},"PTS")));
  for (const r of rows.slice(0, limit || rows.length)){
    b.append(h("div",{class:"r" + (r.name === myName ? " me" : "")},
      h("span",{class:"pos"}, String(r.rank).padStart(2,"0")),
      h("span",{class:"nm"}, r.name),
      h("span",{class:"pt"}, r.total)));
  }
  return b;
}
const BRAND = () => h("div",{class:"brand"}, h("span",{class:"plane"},"✈️"), h("span",{class:"bt"},"Pedro Airlines · PM-008"),
  h("span",{class:"flags"},"🇨🇿🇵🇪🇪🇸"));

// Photos are optional (they are not in the public repo): hide any that fail to load.
document.addEventListener("error", e => {
  const t = e.target;
  if (t && t.tagName === "IMG" && t.src.includes("/photos/")) t.style.display = "none";
}, true);
