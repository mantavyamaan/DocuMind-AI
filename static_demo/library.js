/* ============================================================
   THE LIBRARY IN YOUR BROWSER
   The demo has no language model, but its search is real. It cuts documents into
   passages, looks for the question in two ways, puts the finds in order, and quotes
   the sentences that come closest. The full version does the same with an embedding
   model, a reranker and Qwen2.5.
   ============================================================ */
const COMMON = new Set('a an and are as at be been but by can could did do does for from had has have how i if in into is it its may me my not of on or our shall should so than that the their them then there these they this those to under up us was we were what when where which who whom whose why will with would you your tell about explain give please'.split(' '));
const stem = w => (w.length > 5 ? w.replace(/(ations?|ments?|ings?|edly|ed|es|s|ion)$/, '') : w.length > 3 ? w.replace(/s$/, '') : w);
const terms = text => (text.toLowerCase().match(/[a-z0-9]+/g) || []).filter(w => !COMMON.has(w)).map(stem);

/* passages of up to 800 characters that share about 150 with the one before, cut at a paragraph, a line or a space */
function cut(text, size = 800, overlap = 150) {
  const out = []; let from = 0; text = text.replace(/\r/g, '').replace(/[ \t]+/g, ' ').replace(/\n\s*\n\s*/g, '\n\n').trim();
  while (from < text.length) {
    let to = Math.min(text.length, from + size);
    if (to < text.length) { const part = text.slice(from, to), at = Math.max(part.lastIndexOf('\n\n'), part.lastIndexOf('. ') + 1, part.lastIndexOf('\n')); to = from + (at > size * 0.45 ? at : Math.max(part.lastIndexOf(' '), size * 0.5)); }
    const t = text.slice(from, to).trim(); if (t) out.push(t); if (to >= text.length) break;
    let back = Math.max(from + 1, to - overlap); const space = text.indexOf(' ', back); from = space > 0 && space < to ? space + 1 : to;
  }
  return out;
}
/* groups of four letters: words of one family share many of them, so this finds what the exact words miss */
const grams = text => { const g = new Map(), s = ' ' + terms(text).join(' ') + ' '; for (let i = 0; i + 4 <= s.length; i++) { const k = s.slice(i, i + 4); g.set(k, (g.get(k) || 0) + 1); } return g; };

/* a long document has thousands of passages, so this works in small portions: it hands over after every few passages */
function* shelving(passages) {
  const n = passages.length, inWords = new Map(), inGrams = new Map(), lengths = []; let total = 0, i = 0;
  for (const p of passages) { if (!p.count) { p.count = new Map(); const t = terms(p.text); p.size = t.length; for (const w of t) p.count.set(w, (p.count.get(w) || 0) + 1); p.grams = grams(p.text); } total += p.size; for (const w of p.count.keys()) inWords.set(w, (inWords.get(w) || 0) + 1); for (const g of p.grams.keys()) inGrams.set(g, (inGrams.get(g) || 0) + 1); if (++i % 8 === 0) yield; }
  const rare = (map, k) => Math.log(1 + (n - (map.get(k) || 0) + 0.5) / ((map.get(k) || 0) + 0.5)), mean = total / Math.max(1, n);
  for (const p of passages) { let s = 0; for (const [g, c] of p.grams) s += (c * rare(inGrams, g)) ** 2; lengths.push(Math.sqrt(s) || 1); if (++i % 8 === 0) yield; }
  passages.forEach((p, k) => { p.length = lengths[k]; });
  return { n, mean, word: w => rare(inWords, w), gram: g => rare(inGrams, g) };
}
const shelve = passages => { const work = shelving(passages); let step; do step = work.next(); while (!step.done); return step.value; };
/* the same, a few milliseconds at a time, so that the page keeps moving */
async function shelveCalmly(passages) { const work = shelving(passages); let step, from = performance.now(); do { step = work.next(); if (!step.done && performance.now() - from > 6) { await new Promise(done => setTimeout(done)); from = performance.now(); } } while (!step.done); return step.value; }
/* the search: 15 passages by family of words, 15 by exact words, then the best four of both */
function search(passages, index, question) {
  const words = [...new Set(terms(question))], ask = grams(question), all = words.reduce((s, w) => s + index.word(w), 0) || 1;
  const byWords = p => words.reduce((s, w) => { const c = p.count.get(w) || 0; return s + (c ? index.word(w) * c * 2.5 / (c + 1.5 * (0.25 + 0.75 * p.size / index.mean)) : 0); }, 0);
  const byMeaning = p => { let s = 0; for (const [g, c] of ask) if (p.grams.has(g)) s += c * p.grams.get(g) * index.gram(g) ** 2; return s / p.length; };
  const top = score => passages.map((p, i) => [i, score(p)]).filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]).slice(0, 15).map(x => x[0]), meaning = top(byMeaning), exact = top(byWords);
  const weight = text => { const t = new Set(terms(text)); return words.reduce((s, w) => s + (t.has(w) ? index.word(w) : 0), 0) / all; };
  /* the second look: how much of the question one passage covers, and how much of it stands in one sentence */
  const order = [...new Set([...meaning, ...exact])].map(i => { const lines = sentences(passages[i].text).map(t => ({ t, w: weight(t) })).sort((a, b) => b.w - a.w || a.t.length - b.t.length), place = list => (list.includes(i) ? 1 / (60 + list.indexOf(i)) : 0); return { i, line: lines[0], score: weight(passages[i].text) + 1.1 * (lines[0]?.w || 0) + 6 * (0.6 * place(meaning) + 0.4 * place(exact)) }; }).sort((a, b) => b.score - a.score);
  return { meaning, words: exact, best: order.slice(0, 4) };
}
const sentences = text => text.replace(/\s+/g, ' ').split(/(?<=[.;?!])\s+(?=["“(\[A-Z0-9•])/).map(s => s.trim()).filter(s => s.length > 24);

const OVERVIEW = "Project Overview: HR Policy Assistant (RAG POC)\n1. What is it?\nThis project is a Proof of Concept (POC) for an Enterprise HR Policy Assistant. It demonstrates how to take a general-purpose, open-source Large Language Model (LLM) and specialize it for internal company use without the need for expensive and complex fine-tuning.\nIt achieves this using a technique called Retrieval-Augmented Generation (RAG), which allows the AI to search through your internal, private documents and use them to formulate its answers, while running entirely locally to guarantee data privacy.\n2. What does it do?\nFrom a user's perspective, it provides a chat-like web interface where employees can ask questions about company HR policies (e.g., \"How many casual leaves are allowed per year?\").\nKey Capabilities:\n•\tSide-by-Side Comparison: The interface visually compares how a \"Base AI\" (with no internal knowledge) answers a question versus how the \"RAG-Optimized AI\" (grounded in your documents) answers it.\n•\tSource Citations: When the optimized AI provides an answer, it explicitly lists the internal files (e.g., leave_policy.txt) it used to get that information.\n•\tPrevents Hallucinations: The AI is strictly instructed to say \"I could not find this information in the provided documents\" if the answer isn't in your HR policies. It will not guess or make things up.\n•\t100% Private: Because it uses local open-source models via Ollama, no sensitive company data is ever sent to external servers like OpenAI or Google.\n3. How does it work? (The Architecture)\nThe project is built using Python and relies on a few key technologies:\n•\tLLM Engine: Ollama running the qwen2.5:7b model locally.\n•\tOrchestration: LangChain (to connect the different pieces together).\n•\tDatabase: ChromaDB (a specialized database for AI called a vector database).\n•\tFrontend: Streamlit (for the user interface).\nThe Workflow is divided into two main phases:\nPhase A: Document Ingestion (The Setup - ingest.py)\nBefore the AI can answer questions, it needs to \"read\" the policies.\n1.\tLoading: The script reads raw text files from the data/ folder (e.g., leave_policy.txt).\n2.\tChunking: It breaks these large documents down into smaller, manageable paragraphs or \"chunks\" (700 characters each).\n3.\tEmbedding: It uses a secondary AI model (nomic-embed-text) to convert the text of these chunks into mathematical vectors (embeddings) that represent the meaning of the text.\n4.\tStorage: It saves these vectors into a local database (ChromaDB) in the vector_db/ folder so they can be quickly searched later.\nPhase B: Question Answering (The Application - rag.py & app.py)\nWhen a user asks a question in the Streamlit web interface (app.py):\n1.\tRetrieval: The system takes the user's question, converts it into a vector, and searches the ChromaDB database for the top 4 most relevant document chunks that match the meaning of the question.\n2.\tPrompt Construction: The system creates a strict \"prompt\" for the LLM. It essentially says: \"You are an HR assistant. Here are 4 paragraphs from our policy handbook. Answer the user's question using ONLY these paragraphs. Do not guess.\"\n3.\tGeneration: The qwen2.5:7b LLM reads the retrieved paragraphs and generates a concise, accurate answer based purely on that provided context.\n4.\tDisplay: The web interface displays the answer along with the names of the source files.\n4. Evaluation and Metrics (evaluvate.py)\nTo prove that this RAG approach actually works better than just using a standard AI, the project includes an automated testing script.\n•\tIt takes a list of predefined test questions and expected keywords from eval/questions.json.\n•\tIt asks both the Base Model and the RAG Model the same questions.\n•\tIt automatically grades them based on whether they produced the correct factual keywords, generating a summary report (Accuracy %) to quantify the improvement RAG brings.\nSummary:\nIt is a secure, private AI assistant that acts as an expert on our internal HR policies. Instead of retraining a massive AI model—which is expensive and slow—we used a 'RAG' architecture. This means the AI searches our actual policy documents in real-time and uses them to answer employee questions, providing exact source citations and completely eliminating the risk of the AI making things up. Everything runs locally, ensuring our internal data never leaves the building.";

const Engine = (() => {
  const docs = [], pause = ms => new Promise(done => setTimeout(done, ms)), code = 'https://cdnjs.cloudflare.com/ajax/libs/'; let passages = [], index = shelve([]), edition = 0;
  const book = (name, text) => ({ name, parts: cut(text).map(t => ({ source: name, text: t })) });
  function order(list, made) { docs.splice(0, docs.length, ...list); passages = docs.flatMap(d => d.parts); index = made || shelve(passages); edition++; }
  /* the new library takes the place of the old one in one step, once it is ready. If the shelf changed meanwhile, it is put in order again */
  async function put(name, text) { const doc = book(name, text); if (!doc.parts.length) { if (docs.some(d => d.name === name)) order(docs.filter(d => d.name !== name)); return 0; } for (;;) { const was = edition, list = [...docs.filter(d => d.name !== name), doc], made = await shelveCalmly(list.flatMap(d => d.parts)); if (was === edition) { order(list, made); return doc.parts.length; } } }
  order([book('project_overview.txt', OVERVIEW)]);

  /* the Constitution of India comes with the project, and loads with the first question about it */
  const samples = { overview: async () => { if (!docs.some(d => d.name === 'project_overview.txt')) await put('project_overview.txt', OVERVIEW); }, constitution: async () => { if (docs.some(d => d.name === 'constitution.txt')) return; const r = await fetch('../data/constitution.txt').catch(() => null); if (!r?.ok) throw new Error('The Constitution of India could not be loaded here.'); await put('constitution.txt', await r.text()); } };

  /* readers for PDF, Word and PowerPoint files load when they are needed */
  const load = src => new Promise((done, fail) => { const s = document.createElement('script'); s.src = code + src; s.onload = done; s.onerror = () => fail(new Error('The reader for this kind of file could not be loaded.')); document.head.append(s); });
  const plain = xml => xml.replace(/<\/(?:w|a):p>/g, '\n\n').replace(/<(?:w:tab|w:br|a:br)[^>]*>/g, ' ').replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
  async function read(file) {
    const kind = file.name.toLowerCase().split('.').pop();
    if (kind === 'txt') return file.text();
    if (kind === 'pdf') {
      if (typeof pdfjsLib === 'undefined') { await load('pdf.js/2.16.105/pdf.min.js'); pdfjsLib.GlobalWorkerOptions.workerSrc = code + 'pdf.js/2.16.105/pdf.worker.min.js'; }
      const pdf = await pdfjsLib.getDocument({ data: await file.arrayBuffer() }).promise, out = []; for (let i = 1; i <= pdf.numPages; i++) { const t = await (await pdf.getPage(i)).getTextContent(); out.push(t.items.map(x => x.str + (x.hasEOL ? '\n' : '')).join(' ')); } return out.join('\n\n');
    }
    if (kind === 'docx' || kind === 'pptx') {
      if (typeof JSZip === 'undefined') await load('jszip/3.10.1/jszip.min.js');
      const zip = await JSZip.loadAsync(await file.arrayBuffer()), want = kind === 'docx' ? /^word\/document\.xml$/ : /^ppt\/slides\/slide\d+\.xml$/, names = Object.keys(zip.files).filter(n => want.test(n)).sort((a, b) => (a.match(/\d+/) || 0) - (b.match(/\d+/) || 0));
      return (await Promise.all(names.map(async n => plain(await zip.file(n).async('string'))))).join('\n\n');
    }
    throw new Error('Choose a .txt, .pdf, .docx or .pptx file.');
  }

  return {
    demo: true, facts: ['Passages searched', 'Kept', 'Sources', 'Search took'], get size() { return passages.length; }, docs, samples,
    async ask(question, { onFound, onWord, onBase, onBaseStart }) {
      const from = performance.now(), hit = search(passages, index, question), took = performance.now() - from, enough = hit.best[0] && hit.best[0].line?.w > 0.3, kept = enough ? hit.best : [];
      const out = { answer: '', base: '', sources: [...new Set(kept.map(k => passages[k.i].source))], searched: passages.length, took };
      await pause(1100); onFound({ kept: kept.map(k => passages[k.i]), sources: out.sources, ids: { meaning: hit.meaning, words: hit.words, best: kept.map(k => k.i) }, meaning: hit.meaning.length, words: hit.words.length });
      await pause(kept.length ? 1500 : 500);
      const lines = []; for (const k of kept) { const t = k.line?.t; if (t && k.line.w > hit.best[0].line.w * 0.75 && !lines.some(l => l.t.includes(t.slice(0, 40)) || t.includes(l.t.slice(0, 40)))) lines.push({ t, s: passages[k.i].source }); if (lines.length === 2) break; }
      const short = t => (t.length > 420 ? t.slice(0, 400).replace(/\s\S*$/, '') + '…' : t), text = lines.length ? lines.map(l => `“${short(l.t)}”\n${l.s}`).join('\n\n') : 'I could not find this information in the provided documents.';
      for (const word of text.split(/(?<=\s)/)) { out.answer += word; onWord(out.answer); await pause(32); }
      out.quoted = [...new Set(lines.map(l => l.s))]; onBaseStart(out); const base = 'The base model runs only on your computer, so this demo can\'t show its answer. It would answer the same question from memory, without your documents and without sources.';
      for (const word of base.split(/(?<=\s)/)) { out.base += word; onBase(out.base); await pause(18); }
      return out;
    },
    async add(file) { const text = await read(file), n = text.trim() ? await put(file.name, text) : 0; return n ? { text: `${file.name} is in the library now, cut into ${n} ${n === 1 ? 'passage' : 'passages'}.` } : { warn: true, text: `${file.name} is a scanned image. No text extracted.` }; },
    remove(name) { const i = docs.findIndex(d => d.name === name); if (i >= 0) order(docs.filter((d, k) => k !== i)); }
  };
})();
