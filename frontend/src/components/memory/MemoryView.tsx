import React, { useEffect, useState } from 'react';
import { Brain, Plus, Trash2, RefreshCw } from 'lucide-react';
import { createAgentMemory, deleteAgentMemory, fetchAgentMemories, type AgentMemory } from '../../services/api';

export const MemoryView: React.FC = () => {
  const [items, setItems] = useState<AgentMemory[]>([]);
  const [content, setContent] = useState('');
  const [category, setCategory] = useState('preference');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const load = async () => { try { setItems(await fetchAgentMemories()); } catch (e) { setError(String(e)); } };
  useEffect(() => {
    let active = true;
    fetchAgentMemories()
      .then((data) => { if (active) setItems(data); })
      .catch((e) => { if (active) setError(String(e)); });
    return () => { active = false; };
  }, []);
  const add = async (event: React.FormEvent) => {
    event.preventDefault(); if (!content.trim()) return;
    setBusy(true); setError('');
    try { await createAgentMemory(content.trim(), category); setContent(''); await load(); }
    catch (e) { setError(String(e)); } finally { setBusy(false); }
  };
  const remove = async (id: string) => {
    try { await deleteAgentMemory(id); setItems(current => current.filter(item => item.id !== id)); }
    catch (e) { setError(String(e)); }
  };
  return <div className="h-screen overflow-y-auto bg-[#090b10] p-7 text-zinc-100">
    <div className="mx-auto max-w-4xl">
      <div className="mb-7 flex items-center justify-between">
        <div><div className="flex items-center gap-2 text-lg font-semibold"><Brain className="h-5 w-5 text-cyan-300"/> Persistent memory</div>
          <p className="mt-1 text-xs text-zinc-500">Explicit facts you save here are supplied as relevant context in future agent conversations.</p></div>
        <button onClick={() => void load()} className="rounded-lg border border-white/10 p-2 text-zinc-400 hover:text-white"><RefreshCw className="h-4 w-4"/></button>
      </div>
      <form onSubmit={add} className="mb-6 rounded-xl border border-white/10 bg-white/[0.03] p-4">
        <label className="mb-2 block text-xs text-zinc-400">Memory content</label>
        <textarea value={content} onChange={e => setContent(e.target.value)} maxLength={2000} rows={3}
          placeholder="Example: I prefer concise technical explanations with complete implementation steps."
          className="w-full rounded-lg border border-white/10 bg-black/20 p-3 text-sm outline-none focus:border-cyan-400/40"/>
        <div className="mt-3 flex items-center justify-between">
          <select value={category} onChange={e => setCategory(e.target.value)} className="rounded-lg border border-white/10 bg-[#151923] px-3 py-2 text-xs text-zinc-300">
            <option value="preference">Preference</option><option value="project">Project</option><option value="workflow">Workflow</option><option value="general">General</option>
          </select>
          <button disabled={!content.trim() || busy} className="flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-black disabled:opacity-40"><Plus className="h-4 w-4"/> Save memory</button>
        </div>
      </form>
      {error && <p className="mb-4 text-xs text-red-300">{error}</p>}
      <div className="space-y-2">
        {items.map(item => <article key={item.id} className="flex items-start gap-3 rounded-xl border border-white/[0.08] bg-white/[0.025] p-4">
          <div className="min-w-0 flex-1"><div className="mb-1 text-[10px] uppercase tracking-wider text-cyan-300">{item.category}</div><p className="whitespace-pre-wrap text-sm text-zinc-300">{item.content}</p></div>
          <button onClick={() => void remove(item.id)} aria-label="Delete memory" className="rounded-lg p-2 text-zinc-500 hover:bg-red-400/10 hover:text-red-300"><Trash2 className="h-4 w-4"/></button>
        </article>)}
        {!items.length && <div className="rounded-xl border border-dashed border-white/10 p-8 text-center text-xs text-zinc-500">No persistent memories yet. Add explicit context above.</div>}
      </div>
    </div>
  </div>;
};
