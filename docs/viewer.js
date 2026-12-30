// The page: the list of bosses, their looks and moves, and the player.
import { START_VIEW, createCamera } from "./camera.js";
import { loadIndex } from "./data.js";
import { loadAnim, loadSkin } from "./model.js";
import { TICK, createRenderer } from "./renderer.js";

const THUMB = 144; // pixels
const OTHERS = 2; // the group of moves that are named after other monsters, as in tools/build.py
// The kinds of boss are the headings of the wiki's boss list, which files these four under "Raids".
const RAIDS = ["Chambers of Xeric", "Theatre of Blood", "Tombs of Amascut", "The Fractured Archive"];
const $ = id => document.getElementById(id);
const canvas = $("gl"), camera = createCamera(canvas);
let bosses = [], renderer = null; // filled by start()
let current = null, selection = 0, clock = 0, paused = false, spinning = false;

// --- Pictures on the buttons ---

/** Draws a look's first frame on the main canvas and copies it out; the next animation frame repaints the canvas. */
async function drawThumbnail(skin, target) {
  const mesh = await loadSkin(skin, renderer.loadTexture), { frames } = await loadAnim(skin.anims[0], mesh);
  // Some looks start or end out of sight, such as Muspah when it teleports.
  const seen = frames.find(({ alphas }) => !alphas || alphas.some(alpha => alpha < 128)) ?? frames[0];
  const { width, height } = canvas;
  canvas.width = canvas.height = target.width = target.height = THUMB;
  renderer.draw(mesh, seen, { ...START_VIEW, zoom: 1.6 }, 0);
  target.getContext("2d").drawImage(canvas, 0, 0);
  canvas.width = width;
  canvas.height = height;
  if (current) render();
}

const skinOf = new WeakMap(); // canvas on a button -> its look
const inSight = new IntersectionObserver(entries => entries.forEach(({ isIntersecting, target }) => {
  if (!isIntersecting) return;
  inSight.unobserve(target);
  drawThumbnail(skinOf.get(target), target).catch(console.error); // the button still has its name
}));

function button(label, onclick, skin) {
  const b = document.createElement("button");
  b.type = "button";
  b.onclick = onclick;
  if (skin) {
    const picture = document.createElement("canvas");
    picture.setAttribute("aria-hidden", "true");
    skinOf.set(picture, skin);
    b.append(picture);
    inSight.observe(picture);
  }
  b.append(label);
  return b;
}

const press = (box, index) =>
  [...box.querySelectorAll("button")].forEach((b, i) => b.setAttribute("aria-pressed", i === index));

// --- What is on screen ---

/** "Zulrah (Magma), Santa hat" is just "Magma, Santa hat" among the looks of Zulrah. */
const shortName = (boss, { name }) =>
  name.startsWith(`${boss.name} (`) ? name.slice(boss.name.length + 2).replace(/\)(?=,|$)/, "") : name;

function showBoss(index, look = 0, wanted = {}) {
  const boss = bosses[index];
  press($("list"), index);
  camera.reset();
  // One look needs no choice, and its picture is already in the list.
  const looks = boss.skins.map((skin, i) => button(shortName(boss, skin), () => showSkin(boss, i), skin));
  $("skins").replaceChildren(...looks.length > 1 ? looks : []);
  return showSkin(boss, look, wanted);
}

/** Shows a look with the wanted animation, or else the one that is on now, and stops at the wanted frame if given. */
async function showSkin(boss, index, { animName, frame } = {}) {
  const skin = boss.skins[index], mine = ++selection;
  if (current?.boss === boss) animName ??= current.anim.name;
  const anim = skin.anims.find(a => a.name === animName) ?? skin.anims[0];
  const slow = setTimeout(() => { if (mine === selection) $("info").textContent = "Loading…"; }, 200);
  try {
    const mesh = await loadSkin(skin, renderer.loadTexture), motion = await loadAnim(anim, mesh);
    if (mine !== selection) return; // something else was picked while this loaded
    current = { boss, skin, mesh, motion, anim };
  } catch (error) {
    console.error(error);
    if (mine === selection) $("info").textContent = "Could not load this boss";
    return;
  } finally {
    clearTimeout(slow);
  }
  clock = 0;
  $("info").textContent = "";
  $("name").textContent = skin.name;
  $("wiki").href = `https://oldschool.runescape.wiki/w/${encodeURIComponent(skin.page.replaceAll(" ", "_"))}`;
  press($("skins"), index);
  showMoves(boss, index);
  if (frame >= 1 && frame <= current.motion.ticks.length) showFrame(Math.floor(frame) - 1);
  else writeAddress();
}

/** Fills the row with moves. The keyboard focus stays on the move that was picked. */
function showMoves(boss, index) {
  const { skin, anim } = current, box = $("anims"), pick = animName => showSkin(boss, index, { animName });
  const own = skin.anims.filter(a => a.group !== OTHERS), others = skin.anims.filter(a => a.group === OTHERS);
  const hadFocus = box.contains(document.activeElement), { scrollTop } = box;
  const parts = own.map(a => button(a.name, () => pick(a.name)));
  if (others.length) parts.push(movePicker(others, anim, pick));
  box.replaceChildren(...parts);
  box.scrollTop = scrollTop;
  press(box, own.indexOf(anim));
  if (hadFocus) (parts[own.indexOf(anim)] ?? parts.at(-1)).focus({ preventScroll: true });
}

/** Moves on the same skeleton that are named after other monsters. */
function movePicker(moves, anim, onpick) {
  const select = document.createElement("select"), seconds = a => a.t.reduce((x, y) => x + y, 0) * TICK / 1000;
  select.setAttribute("aria-label", "Moves of other monsters with this skeleton");
  select.append(new Option("Moves of similar monsters", ""),
    ...moves.map(a => new Option(`${a.name}, ${seconds(a).toFixed(1)} s`, a.name)));
  select.options[0].disabled = true;
  select.value = anim.group === OTHERS ? anim.name : "";
  select.className = anim.group === OTHERS ? "on" : "";
  select.onchange = () => onpick(select.value);
  return select;
}

// --- The address keeps what is on screen, so a reload or a copied link brings it back ---

function writeAddress() {
  const { boss, skin, anim } = current;
  const fields = { boss: boss.name, look: skin.name, anim: anim.id ?? "", ...paused && { frame: frameNow() + 1 } };
  history.replaceState(null, "", "#" + new URLSearchParams(fields));
}

/** Shows what the address asks for, or the first boss, look or animation for what it does not know. */
function openAddress() {
  const fields = new URLSearchParams(location.hash.slice(1));
  const index = Math.max(0, bosses.findIndex(({ name }) => name === fields.get("boss"))), { skins } = bosses[index];
  const look = Math.max(0, skins.findIndex(({ name }) => name === fields.get("look"))), { anims } = skins[look];
  const anim = anims.find(({ id }) => String(id) === fields.get("anim")) ?? anims[0];
  setPaused(false);
  showBoss(index, look, { animName: anim.name, frame: Number(fields.get("frame")) });
  $("list").children[index].scrollIntoView({ block: "nearest" });
}

// --- Player ---

/** Index of the frame that shows now. */
function frameNow() {
  const { ticks, total } = current.motion;
  let tick = clock / TICK % total, i = 0;
  while (tick >= ticks[i] && i < ticks.length - 1) tick -= ticks[i++];
  return i;
}

function setPaused(value) {
  paused = value;
  $("pause").textContent = paused ? "Play" : "Pause";
  if (current) writeAddress();
}

function showFrame(index) {
  const { ticks } = current.motion, to = (index + ticks.length) % ticks.length;
  clock = (ticks.slice(0, to).reduce((a, b) => a + b, 0) + 0.5) * TICK; // half a tick in, clear of rounding
  setPaused(true);
}

function render() {
  const { mesh, motion } = current, i = frameNow(), text = `Frame ${i + 1} of ${motion.ticks.length}`;
  if ($("frame").textContent !== text) $("frame").textContent = text;
  renderer.draw(mesh, motion.frames[i], camera.view, clock);
}

let last = 0;
function loop(now) {
  if (!paused) clock += now - last;
  if (spinning && !camera.isHeld()) camera.view.yaw += (now - last) * 0.0008;
  last = now;
  const [w, h] = [canvas.clientWidth, canvas.clientHeight].map(v => Math.max(1, Math.round(v * devicePixelRatio)));
  if (canvas.width !== w || canvas.height !== h) [canvas.width, canvas.height] = [w, h];
  if (current) render();
  requestAnimationFrame(loop);
}

// --- The list and its filter ---

function listEntry(boss, index) {
  const label = document.createElement("span"), kind = document.createElement("small");
  kind.textContent = boss.section;
  label.append(boss.name, document.createElement("br"), kind);
  const b = button(label, () => showBoss(index), boss.skins[0]);
  if (boss.skins.length > 1) {
    const count = document.createElement("small");
    count.textContent = boss.skins.length;
    count.title = `${boss.skins.length} looks`;
    b.append(count);
  }
  return b;
}

function kindOptions() {
  const kinds = [...new Set(bosses.map(({ section }) => section))].filter(kind => !RAIDS.includes(kind)).sort();
  const raids = document.createElement("optgroup");
  raids.label = "Raids";
  raids.append(new Option("All raids", "Raids"), ...RAIDS.map(raid => new Option(raid)));
  return [new Option("All bosses", ""), ...kinds.map(kind => new Option(kind)), raids];
}

function isListed({ name, section, skins }, kind, query) {
  const kinds = ["", section, ...RAIDS.includes(section) ? ["Raids"] : []];
  const texts = [...kinds, name, ...skins.flatMap(skin => [skin.name, skin.page])];
  return kinds.includes(kind) && texts.some(text => text.toLowerCase().includes(query));
}

function filterList() {
  const query = $("search").value.trim().toLowerCase(), kind = $("kind").value, entries = [...$("list").children];
  $("kind").classList.toggle("on", kind !== "");
  entries.forEach((b, i) => b.hidden = !isListed(bosses[i], kind, query));
  $("none").textContent = entries.every(b => b.hidden) ? "No bosses found." : "";
}

// --- Start ---

function connectButtons() {
  $("in").onclick = () => camera.zoom(1.25);
  $("out").onclick = () => camera.zoom(1 / 1.25);
  $("reset").onclick = camera.reset;
  $("spin").onclick = () => $("spin").setAttribute("aria-pressed", spinning = !spinning);
  $("pause").onclick = () => setPaused(!paused);
  $("back").onclick = () => current && showFrame(frameNow() - 1);
  $("next").onclick = () => current && showFrame(frameNow() + 1);
  $("search").oninput = $("kind").onchange = filterList;
}

async function start() {
  const index = await loadIndex();
  bosses = index.bosses;
  renderer = createRenderer(canvas, index.textures);
  $("list").append(...bosses.map(listEntry));
  $("kind").append(...kindOptions());
  connectButtons();
  onhashchange = openAddress;
  openAddress();
  requestAnimationFrame(loop);
}

start().catch(error => {
  console.error(error);
  $("name").textContent = error.message === "no WebGL" ? "This browser has no WebGL" : "Could not load the bosses";
});
