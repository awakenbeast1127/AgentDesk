import React, { useEffect, useState } from 'react';
import { AlertCircle, Braces, RefreshCw, Search, ShieldAlert, Wrench } from 'lucide-react';
import { fetchTools } from '../../services/api';
import type { ToolInfo } from '../../types';

export const ToolsView: React.FC = () => {
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);

  const loadTools = async (search = query) => {
    setLoading(true);
    setError('');
    try { setTools(await fetchTools(search)); }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not load discovered tools'); }
    finally { setLoading(false); }
  };

  useEffect(() => {
    let active = true;
    fetchTools('')
      .then((data) => { if (active) setTools(data); })
      .catch((err) => { if (active) setError(err instanceof Error ? err.message : 'Could not load discovered tools'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  const filtered = tools;

  return (
    <section className="flex-1 min-h-0 overflow-y-auto bg-[#09090b] text-zinc-100">
      <header className="sticky top-0 z-10 flex min-h-16 flex-wrap items-center justify-between gap-3 border-b border-[#27272a] bg-[#121215]/95 px-6 md:px-8">
        <div><h1 className="text-sm font-semibold text-white">Tool Catalog</h1><p className="text-[11px] text-zinc-400">Live tools discovered from connected MCP servers</p></div>
        <div className="flex items-center gap-2"><div className="relative"><Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-500"/><input value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') void loadTools(query); }} placeholder="Search tools…" className="w-48 rounded-lg border border-zinc-700 bg-[#18181b] py-2 pl-8 pr-3 text-xs text-zinc-200 outline-none focus:border-blue-500 md:w-64"/></div><button onClick={() => void loadTools(query)} disabled={loading} className="rounded-lg border border-zinc-700 p-2 text-zinc-300 hover:bg-zinc-800 disabled:opacity-50" title="Refresh tools"><RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`}/></button></div>
      </header>
      <div className="mx-auto w-full max-w-6xl space-y-5 p-6 md:p-8">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3"><div className="rounded-xl border border-[#27272a] bg-[#111114] p-4"><div className="text-xs text-zinc-500">Available tools</div><div className="mt-1 text-2xl font-semibold text-white">{tools.length}</div></div><div className="rounded-xl border border-[#27272a] bg-[#111114] p-4"><div className="text-xs text-zinc-500">Connected servers</div><div className="mt-1 text-2xl font-semibold text-white">{new Set(tools.map(t => t.server_id)).size}</div></div><div className="col-span-2 rounded-xl border border-[#27272a] bg-[#111114] p-4 md:col-span-1"><div className="text-xs text-zinc-500">Sensitive tools</div><div className="mt-1 text-2xl font-semibold text-amber-300">{tools.filter(t => t.is_sensitive).length}</div></div></div>
        {error && <div role="alert" className="flex items-center gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-200"><AlertCircle className="h-4 w-4"/>{error}</div>}
        {loading ? <div className="py-16 text-center text-sm text-zinc-400">Loading discovered tools…</div> : filtered.length === 0 ? (
          <div className="rounded-xl border border-dashed border-zinc-700 px-6 py-16 text-center"><Wrench className="mx-auto mb-3 h-8 w-8 text-zinc-600"/><h2 className="text-sm font-semibold text-zinc-200">{query.trim() ? 'No matching tools' : 'No tools discovered yet'}</h2><p className="mx-auto mt-1 max-w-md text-xs text-zinc-500">{query.trim() ? 'Try a different search term.' : 'Connect an MCP server to discover its tools. Once connected, its tools and input schemas will appear here.'}</p></div>
        ) : <div className="space-y-3">{filtered.map(tool => {
          const key = `${tool.server_id}:${tool.name}`;
          const isOpen = expanded === key;
          return <article key={key} className="rounded-xl border border-[#27272a] bg-[#111114] p-4 md:p-5">
            <div className="flex flex-wrap items-start justify-between gap-3"><div className="flex min-w-0 items-start gap-3"><div className="mt-0.5 rounded-lg bg-amber-400/10 p-2 text-amber-300"><Wrench className="h-4 w-4"/></div><div className="min-w-0"><h2 className="break-all text-sm font-semibold text-white">{tool.name}</h2><p className="mt-1 text-xs text-zinc-400">{tool.description || 'No description provided by this MCP server.'}</p><div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-zinc-500"><span className="rounded bg-zinc-800 px-2 py-1">{tool.server_name}</span><span className="font-mono">{tool.server_id}</span></div></div></div><div className="flex items-center gap-2">{tool.is_sensitive && <span className="flex items-center gap-1 rounded-full bg-amber-400/10 px-2.5 py-1 text-[10px] text-amber-300"><ShieldAlert className="h-3 w-3"/> Sensitive</span>}<button onClick={() => setExpanded(isOpen ? null : key)} className="flex items-center gap-1.5 rounded-lg border border-zinc-700 px-3 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800"><Braces className="h-3.5 w-3.5"/>{isOpen ? 'Hide schema' : 'Inspect schema'}</button></div></div>
            {isOpen && <div className="mt-4 border-t border-zinc-800 pt-4"><div className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-zinc-500">Input schema</div><pre className="max-h-96 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-black/40 p-3 text-xs leading-relaxed text-emerald-200">{JSON.stringify(tool.input_schema || {}, null, 2)}</pre></div>}
          </article>;
        })}</div>}
      </div>
    </section>
  );
};
