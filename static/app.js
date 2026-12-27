/* ─── SMALL TOOLS FOR THE SCREEN ───────────────────────────── */
const $=(q,el=document)=>el.querySelector(q), all=(q,el=document)=>[...el.querySelectorAll(q)];
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const setMetal=(el,text)=>{ el.textContent=text; el.dataset.t=text; };
const range=el=>el.style.setProperty("--p",(el.value-el.min)/(el.max-el.min));
let toastTimer; function toast(text){ const t=$("#toast"); t.textContent=text; t.classList.add("on"); clearTimeout(toastTimer); toastTimer=setTimeout(()=>t.classList.remove("on"),3200); }
/* light on the glass follows the mouse, and words of metal catch it */
if(!matchMedia("(max-width: 1020px), (hover: none) and (pointer: coarse)").matches){
  addEventListener("pointermove",e=>{ const f=e.target.closest?.(".foil"); if(f){ const b=f.getBoundingClientRect(); f.style.setProperty("--mx",e.clientX-b.left+"px"); f.style.setProperty("--my",e.clientY-b.top+"px"); } const h=$("h1.metal"); if(h){ const b=h.getBoundingClientRect(); h.style.setProperty("--sheen",e.clientX-b.left-130+"px"); } },{passive:true});
}
/* tabs: one row of buttons, one pane for each */
function tabs(row,onShow=()=>{}){
  const list=all("[role=tab]",row), show=(id,focus)=>{ row.style.setProperty("--i",Math.max(0,list.findIndex(b=>b.dataset.tab===id))); list.forEach(b=>{ const on=b.dataset.tab===id; b.setAttribute("aria-selected",on); b.tabIndex=on?0:-1; if(on&&focus) b.focus(); $("#p-"+b.dataset.tab).hidden=!on; }); onShow(id); };
  row.addEventListener("click",e=>{ const b=e.target.closest("[role=tab]"); if(b&&!b.disabled) show(b.dataset.tab); });
  row.addEventListener("keydown",e=>{ const by={ArrowRight:1,ArrowLeft:-1}[e.key]; if(!by) return; const on=list.filter(b=>!b.disabled), i=on.findIndex(b=>b.getAttribute("aria-selected")==="true"); show(on[(i+by+on.length)%on.length].dataset.tab,true); e.preventDefault(); });
  return show;
}
/* numbers under the scene: light sweeps over one that changed, and a share gets a bar */
all(".fact b").forEach(b=>{ let was=b.textContent, at=0; const see=()=>{ const t=b.textContent.trim(), f=b.closest(".fact"), of=/([\d.]+)\s*(?:of|\/)\s*([\d.]+)/.exec(t), share=/([\d.]+)\s*%/.exec(t), now=performance.now(); f.style.setProperty("--w",of&&+of[2]?Math.min(1,of[1]/of[2]):share?Math.min(1,share[1]/100):0); if(t!==was&&now-at>1500){ f.classList.remove("hit"); void f.offsetWidth; f.classList.add("hit"); } if(t!==was) at=now; was=t; }; new MutationObserver(see).observe(b,{childList:true,characterData:true,subtree:true}); });
{ const v=$(".verdict"); let at=0; if(v) new MutationObserver(()=>{ const now=performance.now(); if(now-at<400) return; at=now; v.classList.remove("new"); void v.offsetWidth; v.classList.add("new"); }).observe(v,{childList:true,characterData:true,subtree:true}); }
/* the four drawings get depth: the same lines twice more behind them, and a light that runs along the bright ones */
all(".steps4 article > svg").forEach((svg,n)=>{ const art=document.createElement("div"), deck=document.createElement("div"); art.className="art"; deck.className="deck"; svg.before(art); art.append(deck); for(let i=0;i<2;i++){ const c=svg.cloneNode(true); c.classList.add("under"); deck.prepend(c); } deck.append(svg);
  all(".hard",svg).slice(0,3).forEach((line,i)=>{ const p=line.cloneNode(); p.setAttribute("class","pulse"); p.setAttribute("pathLength","1"); p.style.animationDelay=-(n*0.7+i*0.5)+"s"; line.after(p); });
  const card=svg.closest("article"); card.addEventListener("pointermove",e=>{ if(e.pointerType!=="mouse") return; const b=card.getBoundingClientRect(); card.style.setProperty("--tx",((e.clientX-b.left)/b.width-0.5).toFixed(3)); card.style.setProperty("--ty",((e.clientY-b.top)/b.height-0.5).toFixed(3)); },{passive:true}); card.addEventListener("pointerleave",()=>{ card.style.setProperty("--tx",0); card.style.setProperty("--ty",0); }); });
{ const io=new IntersectionObserver(list=>list.forEach(e=>e.target.classList.toggle("live",e.isIntersecting))); all(".steps4 article").forEach(x=>io.observe(x)); }
/* panels further down swing up as they come into view */
if(!matchMedia("(prefers-reduced-motion: reduce)").matches){ const io=new IntersectionObserver(list=>list.forEach(e=>{ if(e.isIntersecting){ e.target.classList.add("in"); io.unobserve(e.target); } }),{rootMargin:"0px 0px -6% 0px"}); all("#how .foil").forEach((x,i)=>{ x.classList.add("wait"); x.style.setProperty("--d",(x.closest(".steps4")?i%4*70:0)+"ms"); io.observe(x); }); }
const copyText=async(text,said="Copied")=>{ try{ await navigator.clipboard.writeText(text); }catch{ const a=document.createElement("textarea"); a.value=text; a.style.cssText="position:fixed;opacity:0"; document.body.append(a); a.select(); document.execCommand("copy"); a.remove(); } toast(said); };

/* ============================================================
   THE SCREEN
   The same for the live demo and for the app on your computer. Engine is what
   answers: library.js in the demo, api.js next to the real service.
   ============================================================ */
const tags = all('[data-page]'), scene = Scene({ host: $('#scene'), box: $('#box'), words: () => $('#words'), tags }).start(); scene.hold(Engine.size);
const show = tabs($('.bar [role=tablist]')), state = { busy: false, turns: [], added: [] };
const still = matchMedia('(prefers-reduced-motion: reduce)').matches, narrow = () => innerWidth <= 1020;
const facts = all('#facts .fact'), fact = (i, v) => { $('b', facts[i]).innerHTML = v; }; facts.forEach((f, i) => { $('span', f).textContent = Engine.facts[i]; });
const time = ms => (ms < 1000 ? `${Math.max(1, Math.round(ms))} <small>ms</small>` : `${(ms / 1000).toFixed(1)} <small>s</small>`), many = (n, one, more = one + 's') => `${n.toLocaleString('en')} ${n === 1 ? one : more}`;

/* ─── ONE QUESTION ─────────────────────────────────────────── */
/* the words of the question stand out in the passages */
const plainWords = new Set('what which who whom whose where when why how does have with this that from they their there about into your are the and for was were will can could should would'.split(' '));
function marked(text, question) { const w = [...new Set((question.toLowerCase().match(/[a-z0-9]{3,}/g) || []).filter(x => !plainWords.has(x)).map(x => (x.length > 5 ? x.replace(/(ing|ed|es|s)$/, '') : x)))]; return w.length ? esc(text).replace(new RegExp(`(?<![a-z0-9&#])(?:${w.join('|')})[a-z]*`, 'gi'), '<mark>$&</mark>') : esc(text); }
const chips = list => (list.length ? `<div class="chips">${list.map(s => `<span class="chip"><i>Source</i> ${esc(s)}</span>`).join('')}</div>` : '');
function passages(kept, question) {
  $('#found-none').hidden = !!kept.length; if (!kept.length) { $('#passages').innerHTML = ''; return; }
  $('#passages').innerHTML = kept.map((k, i) => `<section class="card foil"><h2>${i + 1}. ${esc(k.source || 'Passage')}</h2><p class="passage">${marked(k.text, question)}</p></section>`).join('');
}
async function ask(question) {
  if (state.busy || !question) { if (!question) { const q = $('#question'); q.classList.add('bad'); q.focus(); toast('Write a question first'); setTimeout(() => q.classList.remove('bad'), 1500); } return; }
  const btn = $('#ask'), label = btn.innerHTML; state.busy = true; btn.disabled = true; btn.innerHTML = '<i class="spin"></i> Searching…'; show('ask'); $('#question').value = '';
  const turn = document.createElement('article'); turn.className = 'turn';
  turn.innerHTML = `<p class="asked"></p><section class="card foil"><h2>With your documents</h2><div class="answer on" data-with></div><div data-sources></div></section><section class="card plain"><h2>${Engine.demo ? 'Without them' : 'The same model without them'}</h2><div class="answer" data-without></div></section>`;
  $('.asked', turn).textContent = question; $('#turns').prepend(turn); const A = $('[data-with]', turn), B = $('[data-without]', turn);
  $('#verdict').textContent = 'Searching your documents by meaning and by words…'; facts.forEach((_, i) => fact(i, '–')); scene.search(); if (Engine.demo) fact(0, Engine.size.toLocaleString('en'));
  if (narrow()) $('#words').scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' });
  let words = 0, kept = [], began = false;
  try {
    const out = await Engine.ask(question, {
      onFound(f) {
        kept = f.kept; tags.forEach((el, i) => { el.innerHTML = kept[i] ? `<b><i>${i + 1}</i> ${esc(kept[i].source || 'Passage')}</b>` : ''; });
        if (kept.length) { scene.found({ meaning: f.meaning ?? 15, words: f.words ?? 15, best: kept.length, ids: f.ids }); $('#verdict').innerHTML = `<b>Found ${many(kept.length, 'passage')} in ${many(f.sources.length, 'document')}.</b> Reading ${kept.length === 1 ? 'it' : 'them'} now…`; } else scene.rest();
        $('[data-sources]', turn).innerHTML = kept.length ? `${chips(f.sources)}<div class="act"><button type="button" class="btn soft" data-see>See the ${kept.length === 1 ? 'passage' : kept.length + ' passages'}</button></div>` : ''; passages(kept, question); turn.kept = kept; turn.q = question;
        if (Engine.demo) { fact(1, kept.length); fact(2, f.sources.length); } else { fact(0, kept.length); fact(1, f.sources.length); } btn.innerHTML = '<i class="spin"></i> Answering…';
      },
      onWord(text) { A.textContent = text; words++; if (kept.length) scene.word(); if (!began) { began = true; $('#verdict').innerHTML = `<b>${kept.length ? 'Answering' : 'Nothing close enough.'}</b> ${kept.length ? `only from ${many(kept.length, 'passage')}.` : 'DocuMind says so instead of guessing.'}`; } },
      onBaseStart(o) {
        if (o.failed) A.textContent = `${o.answer ? o.answer + '\n\n' : ''}The model stopped with an error: ${o.failed}`;
        A.classList.remove('on'); B.classList.add('on'); scene.done(); if (Engine.demo) fact(3, time(o.took)); else { fact(2, o.first ? time(o.first) : '–'); fact(3, time(o.took)); }
        $('#verdict').innerHTML = o.failed ? `<b>The answer stopped halfway.</b> ${esc(o.failed)}` : kept.length ? `<b>Answered from ${esc((o.quoted || o.sources).join(' and '))}.</b> ${Engine.demo ? `It looked through ${many(o.searched, 'passage')} and kept the best ${kept.length}.` : kept.length === 1 ? 'The model was given one passage, and told to use nothing else.' : `The model was given the best ${kept.length} passages, and told to use nothing else.`}` : '<b>The documents don\'t say.</b> DocuMind tells you so instead of guessing.';
      },
      onBase(text) { B.textContent = text; }
    });
    if (out.kept !== false) state.turns.unshift({ question, rag_answer: out.answer, base_answer: out.base, sources: out.sources, context: kept.map(k => k.text).join('\n\n') }); past();
  } catch (e) {
    console.error(e); scene.rest(); A.textContent = 'No answer came.'; $('.plain', turn).hidden = true; $('#verdict').innerHTML = `<b>DocuMind couldn't answer.</b> ${esc(e.message === 'Failed to fetch' ? 'The service isn\'t running. Start it with uvicorn main:app and try again.' : e.message)}`; online();
  } finally { A.classList.remove('on'); B.classList.remove('on'); state.busy = false; btn.disabled = false; btn.innerHTML = label; }
}
$('#form').addEventListener('submit', e => { e.preventDefault(); ask($('#question').value.trim()); });
$('#question').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask($('#question').value.trim()); } });
$('#turns').addEventListener('click', e => { if (!e.target.closest('[data-see]')) return; const t = e.target.closest('.turn'); passages(t.kept, t.q); show('found'); if (narrow()) $('.bar').scrollIntoView({ block: 'start' }); });
all('#tries, #tries2').forEach(el => el.addEventListener('click', async e => {
  const b = e.target.closest('.chip'); if (!b || state.busy) return; const had = Engine.size;
  try { if (b.dataset.doc === 'constitution' && !Engine.docs.some(d => d.name === 'constitution.txt')) { $('#verdict').textContent = 'Opening the Constitution of India…'; b.disabled = true; } await Engine.samples[b.dataset.doc](); } catch (x) { $('#verdict').innerHTML = `<b>${esc(x.message)}</b>`; return; } finally { b.disabled = false; }
  if (Engine.size !== had) { scene.hold(Engine.size, true); shelf(); } ask(b.textContent);
}));

/* ─── DOCUMENTS ────────────────────────────────────────────── */
function shelf() {
  const list = Engine.demo ? Engine.docs.map(d => [d.name, many(d.parts.length, 'passage'), true]) : state.added;
  $('#shelf').innerHTML = list.map(([name, text, drop]) => `<div><div><b>${esc(name)}</b><br><span>${esc(text)}</span></div>${drop ? `<button type="button" data-drop="${esc(name)}">Remove</button>` : ''}</div>`).join('') || '<p class="hint">Nothing yet. Files that you added before are still in the library.</p>';
}
async function add(file) {
  if (!file) return; const say = $('#added'); show('docs'); say.hidden = false; say.className = 'note'; say.innerHTML = `<i class="spin" style="display:inline-block;vertical-align:-4px;margin-right:9px"></i> Reading ${esc(file.name)}…`;
  try { const had = Engine.size, r = await Engine.add(file); say.className = r.warn ? 'note warn' : 'note loud'; say.textContent = r.text; if (!r.warn) { state.added.unshift([file.name, 'Ready for questions', false]); scene.hold(Engine.demo ? Engine.size : Math.min(150, had + Math.max(4, Math.min(30, Math.round(file.size / 4000)))), true); if (!Engine.demo) Engine.size = Math.min(150, had + 8); } }
  catch (e) { say.className = 'note warn'; say.textContent = e.message === 'Failed to fetch' ? 'Network error during upload.' : e.message || 'Upload failed.'; }
  shelf();
}
[$('#attach'), $('#choose')].forEach(b => b.addEventListener('click', () => $('#files').click()));
$('#files').addEventListener('change', e => { const f = e.target.files[0]; e.target.value = ''; add(f); });
const drop = $('#drop'); drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); }); drop.addEventListener('dragleave', () => drop.classList.remove('over')); drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); add(e.dataTransfer.files[0]); });
$('#shelf').addEventListener('click', e => { const b = e.target.closest('[data-drop]'); if (b) { Engine.remove(b.dataset.drop); scene.hold(Math.max(8, Engine.size)); shelf(); } });
shelf();

/* ─── HISTORY ──────────────────────────────────────────────── */
async function past() {
  let list = state.turns; if (!Engine.demo) try { list = await Engine.past(); online(true); } catch { online(false); }
  $('#past').innerHTML = list.map(h => `<details class="more foil old"><summary><span>${esc(h.question)}</span></summary><div>${h.timestamp ? `<p class="hint">${esc(h.timestamp)}</p>` : ''}<h3>With your documents</h3><div class="answer">${esc(h.rag_answer)}</div>${chips(h.sources)}${h.context ? `<h3>Passages it read</h3><p class="passage">${esc(h.context)}</p>` : ''}<h3>Without them</h3><div class="answer">${esc(h.base_answer)}</div></div></details>`).join('') || '<p class="note">No questions yet.</p>';
}
/* the badge says which way the service runs: all on this computer, or with files and passages in the cloud */
async function online(up) {
  const el = $('#state'); if (!el) return; let mode = ''; if (up !== false) mode = await Engine.status().catch(() => '');
  el.textContent = !mode ? 'Service offline' : mode === 'cloud' ? 'Cloud mode' : 'Local mode'; el.classList.toggle('off', !mode); if (mode) { $('#in-local').hidden = mode === 'cloud'; $('#in-cloud').hidden = mode !== 'cloud'; }
}
$('#t-past').addEventListener('click', past); past();
