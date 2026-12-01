import React, { useEffect, useState } from 'react';
import { Activity, RefreshCw } from 'lucide-react';

interface Execution {
  id: string;
  conversation_id?: string;
  server_id?: string;
  server_name: string;
  tool_name: string;
  arguments_json?: string;
  result_json?: string;
  status: string;
  approval_decision?: string;
  error_message?: string;
  duration_ms?: number;
  created_at: string;
  completed_at?: string;
}

const prettyJson = (value?: string) => { if (!value) return '—'; try { return JSON.stringify(JSON.parse(value), null, 2); } catch { return value; } };

const statusStyle: Record<string, string> = {
  pending_approval: 'text-amber-300 bg-amber-400/10', approved: 'text-sky-300 bg-sky-400/10',
  running: 'text-sky-300 bg-sky-400/10', success: 'text-emerald-300 bg-emerald-400/10',
  rejected: 'text-rose-300 bg-rose-400/10', error: 'text-rose-300 bg-rose-400/10', timed_out: 'text-rose-300 bg-rose-400/10',
};

export const ActivityView: React.FC = () => {
  const [items, setItems] = useState<Execution[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    try {
      setError('');
      const response = await fetch('/api/activity?limit=200');
      if (!response.ok) throw new Error('Could not load execution history');
      const data = await response.json();
      setItems(data.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load activity');
    } finally { setLoading(false); }
  };

  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const response = await fetch('/api/activity?limit=200');
        if (!response.ok) throw new Error('Could not load execution history');
        const data = await response.json();
        if (active) { setError(''); setItems(data.items || []); }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Could not load activity');
      } finally { if (active) setLoading(false); }
    };
    void poll();
    const timer = window.setInterval(() => { void poll(); }, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  return (
    <div className="flex-1 flex flex-col h-screen bg-[#09090b] text-zinc-100 overflow-y-auto">
      <header className="h-14 shrink-0 border-b border-[#27272a] px-8 flex items-center justify-between bg-[#121215]/50">
        <div><h1 className="text-sm font-semibold text-white">Agent Activity & Tool Executions</h1><p className="text-[11px] text-zinc-400">Approval decisions, execution status, duration and audit records</p></div>
        <button onClick={load} className="flex items-center gap-2 text-xs text-zinc-300 hover:text-white"><RefreshCw className="w-3.5 h-3.5"/> Refresh</button>
      </header>
      <div className="p-6 md:p-8 max-w-6xl w-full mx-auto space-y-4">
        {error && <p className="text-sm text-rose-300">{error}</p>}
        {loading ? <p className="text-sm text-zinc-500">Loading execution history…</p> : items.length === 0 ? (
          <div className="p-12 rounded-xl border border-dashed border-[#27272a] text-center"><Activity className="w-8 h-8 text-zinc-600 mx-auto mb-3"/><h3 className="text-sm font-semibold text-zinc-300">No tool executions yet</h3><p className="text-xs text-zinc-500 mt-1">Agent-initiated MCP calls will appear here with their approval and execution history.</p></div>
        ) : items.map((item) => (
          <article key={item.id} className="rounded-xl border border-[#27272a] bg-[#111114] p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0"><div className="text-sm font-semibold text-white">{item.tool_name}</div><div className="text-xs text-zinc-500">{item.server_name} · {new Date(item.created_at + (item.created_at.endsWith('Z') ? '' : 'Z')).toLocaleString()}</div></div>
              <span className={`text-[10px] uppercase tracking-wide rounded-full px-2.5 py-1 ${statusStyle[item.status] || 'text-zinc-300 bg-zinc-700/30'}`}>{item.status.replaceAll('_', ' ')}</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
              <div><div className="text-zinc-500 mb-1">Approval</div><div className="text-zinc-300">{item.approval_decision || '—'}</div></div>
              <div><div className="text-zinc-500 mb-1">Duration</div><div className="text-zinc-300">{item.duration_ms != null ? `${item.duration_ms} ms` : '—'}</div></div>
              <div><div className="text-zinc-500 mb-1">Execution ID</div><div className="text-zinc-500 font-mono truncate">{item.id}</div></div>
            </div>
            <details className="text-xs"><summary className="cursor-pointer text-zinc-400 hover:text-zinc-200">Inspect arguments and result</summary><div className="grid md:grid-cols-2 gap-3 mt-3"><div><div className="text-zinc-500 mb-1">Arguments</div><pre className="whitespace-pre-wrap break-all rounded-lg bg-black/30 p-3 text-zinc-300">{prettyJson(item.arguments_json)}</pre></div><div><div className="text-zinc-500 mb-1">Result / error</div><pre className="whitespace-pre-wrap break-all rounded-lg bg-black/30 p-3 text-zinc-300">{item.error_message || prettyJson(item.result_json)}</pre></div></div></details>
          </article>
        ))}
      </div>
    </div>
  );
};
