/* ============================================================
   DOCUMIND'S OWN SERVICE
   Everything the screen asks for goes to the FastAPI service it came from.
   ============================================================ */
const Engine = (() => {
  const post = (path, body) => fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const problem = async r => { const text = await r.text(); try { const d = JSON.parse(text).detail; return typeof d === 'string' ? d : JSON.stringify(d); } catch { return text.slice(0, 200); } };

  /* the answer arrives word by word, as server-sent events */
  async function stream(path, question, onEvent) {
    const r = await post(path, { question });
    if (!r.ok) throw new Error(`The service answered with error ${r.status}: ${await problem(r)}`);
    const reader = r.body.getReader(), decoder = new TextDecoder(); let buffer = '';
    for (;;) {
      const { done, value } = await reader.read(); if (done) return;
      buffer += decoder.decode(value, { stream: true }); const parts = buffer.split('\n\n'); buffer = parts.pop();
      for (const part of parts) if (part.startsWith('data: ')) { let event; try { event = JSON.parse(part.slice(6)); } catch (e) { console.error('An event could not be read:', part, e); continue; } onEvent(event); }
    }
  }
  /* the service sends the four passages as one text */
  const passages = context => (context || '').split(/\n\n(?=(?:Document )?Source: )/).filter(Boolean).map(t => { const m = /^(?:Document )?Source: (.*)\n(?:Content: )?([\s\S]*)$/.exec(t); return m ? { source: m[1], text: m[2] } : { source: '', text: t }; });

  return {
    demo: false, facts: ['Passages kept', 'Sources', 'First word after', 'Answer took'], size: 72, passages,
    async ask(question, { onFound, onWord, onBase, onBaseStart }) {
      const from = performance.now(), out = { answer: '', base: '', sources: [], context: '', first: 0, took: 0, failed: '' };
      await stream('/chat/rag', question, e => {
        if (e.type === 'sources') { out.sources = e.data || []; out.context = e.context || ''; onFound({ kept: passages(out.context), sources: out.sources }); }
        else if (e.type === 'chunk') { out.first ||= performance.now() - from; out.answer += e.data; onWord(out.answer); }
        else if (e.type === 'error') out.failed = e.data || 'The model gave no reason.';
      });
      out.took = performance.now() - from; onBaseStart(out);
      let lost = ''; const wrong = text => { lost = text; onBase(`${out.base ? out.base + '\n\n' : ''}The model stopped with an error: ${text}`); };
      try { await stream('/chat/base', question, e => { if (e.type === 'chunk') { out.base += e.data; onBase(out.base); } else if (e.type === 'error') wrong(e.data); }); } catch (e) { wrong(e.message); }
      /* an answer that failed is not worth keeping */
      out.kept = !out.failed && !lost; if (!out.kept) return out;
      try { await post('/history/save', { question, rag_answer: out.answer, base_answer: out.base, sources: out.sources, context: out.context }); } catch (e) { console.error('The question was not saved:', e); }
      return out;
    },
    async add(file) {
      const form = new FormData(); form.append('file', file); const r = await fetch('/upload', { method: 'POST', body: form });
      if (!r.ok) throw new Error(await problem(r)); const d = await r.json(); return { warn: d.status === 'warning', text: d.message };
    },
    status: async () => { const r = await fetch('/status'); if (!r.ok) throw new Error(r.status); return (await r.json()).mode; },
    async past() { const r = await fetch('/history'); if (!r.ok) throw new Error(r.status); return ((await r.json()).history || []).map(h => ({ ...h, sources: h.sources && h.sources !== 'None' ? h.sources.split(', ') : [] })); }
  };
})();
