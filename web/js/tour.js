/* A small judge's guide: a checklist of the four things to try, and a four-step
   "what just happened" strip that plays after each one. No data, no dependencies. */

const TASKS = [
  ["close", "Close the road on Panoramic Hill"],
  ["fix", "Press Fix it: find a new road that helps"],
  ["fire", "Drop a fire on the map"],
  ["road", "Click any road"],
  ["ask", "Ask the graph a question"],
];

const css = `
#tour{position:fixed;right:18px;bottom:84px;z-index:30;width:318px;background:#fff;color:#161616;border:2px solid #161616;box-shadow:6px 6px 0 rgba(0,0,0,.25);font:600 15px/1.3 "Sofia Sans Semi Condensed",sans-serif}
#tour header{display:flex;justify-content:space-between;align-items:center;background:#161616;color:#fff;padding:7px 12px;font:800 15px "Sofia Sans Condensed",sans-serif;letter-spacing:.08em;text-transform:uppercase}
#tour header button{all:unset;cursor:pointer;font-size:18px;line-height:1;padding:0 4px}
#tour ul{list-style:none;margin:0;padding:8px 12px 4px}
#tour li{display:flex;gap:9px;align-items:center;padding:3px 0}
#tour li i{width:15px;height:15px;border:2px solid #161616;display:inline-block;flex:none;text-align:center;font:900 12px/11px sans-serif}
#tour li.done i{background:#d91e2e;border-color:#d91e2e;color:#fff}
#tour li.done i::after{content:"\\2713"}
#tour ol{list-style:none;margin:0;padding:6px 12px 10px;border-top:1px solid #ddd}
#tour ol li{opacity:.28;transition:opacity .35s;align-items:flex-start;font-weight:500}
#tour ol li b{flex:none;width:20px;height:20px;border-radius:10px;background:#161616;color:#fff;text-align:center;font:800 13px/20px sans-serif}
#tour ol li.on{opacity:1}
#tour ol li.on b{background:#d91e2e}
#tour .why{padding:0 12px 8px;font-weight:500;color:#555;font-size:14px}
#tour.min ul,#tour.min ol,#tour.min .why{display:none}
@media (max-width:760px){#tour{display:none}}
@media (prefers-reduced-motion:reduce){#tour ol li{transition:none}}
`;

const STEPS = {
  close: (d) => [
    "You pressed Close this road.",
    "Relate deleted that road and searched for a route from every junction to safety (a Cypher query).",
    `${d.homes ?? "Some"} homes can no longer get out. Answered in ${d.ms ?? "a few"} ms, in this tab.`,
    "The stored graph is never edited: the closure runs inside the query and is put back.",
  ],
  fix: (d) => [
    "You asked where a new road would help.",
    "Relate looked for the nearest junction outside the cut-off pocket.",
    "It added that link as a road, closed the chokepoint again, and counted who can get out.",
    `A ${d.metres} m link frees ${d.homes} homes. ${d.ms} ms. The link was taken back.`,
  ],
  fire: (d) => [
    "You dropped a fire.",
    "Relate's point index found every junction inside the circle.",
    "It closed all of their roads at once and asked again who can still get out.",
    `${d.homes ?? "Some"} homes outside the fire lose every road. ${d.ms ?? "A few"} ms. Rolled back.`,
  ],
  road: () => [
    "You clicked a road.",
    "Relate found the two junctions it joins.",
    "It walked the shortest route from there to a main road.",
    "Either a way out, or a single road that everything behind it depends on.",
  ],
  ask: () => [
    "You asked in plain English.",
    "An AI model chose which Relate tools to call.",
    "Each tool ran a query on the graph in this tab.",
    "The answer quotes only numbers those queries returned.",
  ],
};

let root, tasks, steps, timers = [];

function build() {
  const st = document.createElement("style");
  st.textContent = css;
  document.head.append(st);
  root = document.createElement("aside");
  root.id = "tour";
  root.setAttribute("aria-label", "Guided tour");
  root.innerHTML = `<header><span>Try it: 5 things</span><button type="button" aria-label="Minimise the guide">&minus;</button></header>
<ul>${TASKS.map(([k, t]) => `<li data-k="${k}"><i></i>${t}</li>`).join("")}</ul>
<ol aria-live="polite"><li><b>1</b><span></span></li><li><b>2</b><span></span></li><li><b>3</b><span></span></li><li><b>4</b><span></span></li></ol>
<div class="why">What just happened, step by step.</div>`;
  document.body.append(root);
  tasks = root.querySelectorAll("ul li");
  steps = root.querySelectorAll("ol li");
  root.querySelector("button").addEventListener("click", () => root.classList.toggle("min"));
}

export const tour = {
  done(key, data = {}) {
    if (!root) build();
    root.querySelector(`ul li[data-k="${key}"]`)?.classList.add("done");
    const text = STEPS[key](data);
    timers.forEach(clearTimeout);
    steps.forEach((li, i) => {
      li.classList.remove("on");
      li.querySelector("span").textContent = text[i];
      timers.push(setTimeout(() => li.classList.add("on"), 350 + i * 650));
    });
  },
};
