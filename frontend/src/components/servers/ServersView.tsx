import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, Loader2, Plus, RefreshCw, Server, Trash2, Unplug, X } from 'lucide-react';
import { connectServer, createServer, deleteServer, disconnectServer, fetchServers } from '../../services/api';
import type { MCPServer, MCPTransport } from '../../types';

const statusClasses: Record<string, string> = {
  connected: 'bg-emerald-400/10 text-emerald-300 border-emerald-400/20',
  disconnected: 'bg-zinc-700/40 text-zinc-400 border-zinc-600/40',
  connecting: 'bg-sky-400/10 text-sky-300 border-sky-400/20',
  error: 'bg-rose-400/10 text-rose-300 border-rose-400/20',
};

export const ServersView: React.FC<{ onOpenSettings?: () => void }> = () => {
  const [servers, setServers] = useState<MCPServer[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState('');
  const [transport, setTransport] = useState<MCPTransport>('stdio');
  const [command, setCommand] = useState('');
  const [argsText, setArgsText] = useState('');
  const [url, setUrl] = useState('');
  const [sensitive, setSensitive] = useState(false);
  const [saving, setSaving] = useState(false);

  const loadServers = useCallback(async (quiet = false) => {
    if (quiet) setRefreshing(true); else setLoading(true);
    setError('');
    try {
      setServers(await fetchServers());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load MCP servers');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchServers()
      .then((data) => { if (active) { setError(''); setServers(data); } })
      .catch((err) => { if (active) setError(err instanceof Error ? err.message : 'Unable to load MCP servers'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

 const runServerAction = async (
  server: MCPServer,
  action: 'connect' | 'disconnect' | 'delete'
): Promise<void> => {
  if (action === 'delete') {
    const confirmed = window.confirm(
      `Delete the server configuration "${server.name}"?`
    );

    if (!confirmed) {
      return;
    }
  }

  setBusyId(server.id);
  setError('');
  setNotice('');

  try {
    switch (action) {
      case 'connect': {
        const result = await connectServer(server.id);
        setNotice(
          `${server.name} connected. ${result.tool_count} tool(s) discovered.`
        );
        break;
      }

      case 'disconnect': {
        await disconnectServer(server.id);
        setNotice(`${server.name} disconnected.`);
        break;
      }

      case 'delete': {
        await deleteServer(server.id);
        setNotice(`${server.name} deleted.`);
        break;
      }
    }

    await loadServers(true);
  } catch (err) {
    setError(
      err instanceof Error ? err.message : `Could not ${action} server`
    );
    await loadServers(true);
  } finally {
    setBusyId(null);
  }
};
  const handleCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    setError('');
    setNotice('');
    if (!name.trim()) { setError('Enter a server name.'); return; }
    if (transport === 'stdio' && !command.trim()) { setError('Enter the executable command for this stdio server.'); return; }
    if (transport === 'streamable_http' && !url.trim()) { setError('Enter the MCP server URL.'); return; }

    let args: string[] | undefined;
    if (transport === 'stdio' && argsText.trim()) {
      try {
        const parsed: unknown = JSON.parse(argsText);
        if (!Array.isArray(parsed) || !parsed.every((item) => typeof item === 'string')) throw new Error();
        args = parsed;
      } catch {
        setError('Arguments must be a JSON array of strings, for example: ["-m", "my_server"]');
        return;
      }
    }

    setSaving(true);
    try {
      await createServer({
        name: name.trim(),
        transport_type: transport,
        ...(transport === 'stdio' ? { command: command.trim(), args } : { url: url.trim() }),
        is_sensitive: sensitive,
      });
      setShowForm(false);
      setName(''); setCommand(''); setArgsText(''); setUrl(''); setSensitive(false);
      setNotice('Server configuration added. Connect it when you are ready.');
      await loadServers(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create server');
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="flex-1 min-h-0 overflow-y-auto bg-[#09090b] text-zinc-100">
      <header className="sticky top-0 z-10 flex min-h-16 items-center justify-between gap-4 border-b border-[#27272a] bg-[#121215]/95 px-6 md:px-8">
        <div><h1 className="text-sm font-semibold text-white">MCP Servers</h1><p className="text-[11px] text-zinc-400">Configure connections and inspect live server health</p></div>
        <div className="flex items-center gap-2">
          <button onClick={() => void loadServers(true)} disabled={refreshing} className="rounded-lg border border-zinc-700 p-2 text-zinc-300 hover:bg-zinc-800 disabled:opacity-50" title="Refresh servers"><RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} /></button>
          <button onClick={() => setShowForm(true)} className="flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-xs font-medium text-white hover:bg-blue-500"><Plus className="h-4 w-4"/> Add MCP Server</button>
        </div>
      </header>

      <div className="mx-auto w-full max-w-6xl space-y-5 p-6 md:p-8">
        {error && <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-200"><AlertCircle className="mt-0.5 h-4 w-4 shrink-0"/>{error}</div>}
        {notice && <div className="flex items-start gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/10 p-3 text-sm text-emerald-200"><CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0"/>{notice}</div>}

        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {[['Configured', servers.length], ['Connected', servers.filter(s => s.status === 'connected').length], ['Discovered tools', servers.reduce((sum, s) => sum + (s.tool_count || 0), 0)], ['Needs attention', servers.filter(s => s.status === 'error').length]].map(([label, value]) => (
            <div key={label} className="rounded-xl border border-[#27272a] bg-[#111114] p-4"><div className="text-xs text-zinc-500">{label}</div><div className="mt-1 text-2xl font-semibold text-white">{value}</div></div>
          ))}
        </div>

        {loading ? <div className="flex items-center justify-center gap-2 py-16 text-sm text-zinc-400"><Loader2 className="h-4 w-4 animate-spin"/> Loading server configurations…</div> : servers.length === 0 ? (
          <div className="rounded-xl border border-dashed border-zinc-700 px-6 py-16 text-center"><Server className="mx-auto mb-3 h-8 w-8 text-zinc-600"/><h2 className="text-sm font-semibold text-zinc-200">No MCP servers configured</h2><p className="mx-auto mt-1 max-w-md text-xs text-zinc-500">Add a local stdio server or a remote Streamable HTTP server. Your configurations will be saved by AgentDesk.</p><button onClick={() => setShowForm(true)} className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-xs font-medium text-white hover:bg-blue-500"><Plus className="mr-1 inline h-3.5 w-3.5"/> Add your first server</button></div>
        ) : (
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            {servers.map(server => <article key={server.id} className="rounded-xl border border-[#27272a] bg-[#111114] p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-3"><div className="mt-0.5 rounded-lg bg-blue-500/10 p-2 text-blue-300"><Server className="h-4 w-4"/></div><div className="min-w-0"><h2 className="truncate text-sm font-semibold text-white">{server.name}</h2><p className="mt-1 break-all text-xs text-zinc-500">{server.transport_type === 'stdio' ? `${server.command || 'No command'} ${(server.args || []).join(' ')}` : server.url}</p></div></div>
                <span className={`rounded-full border px-2.5 py-1 text-[10px] capitalize ${statusClasses[server.status] || statusClasses.disconnected}`}>{server.status}</span>
              </div>
              <div className="mt-4 flex flex-wrap items-center gap-2 text-[11px] text-zinc-400"><span className="rounded bg-zinc-800 px-2 py-1">{server.transport_type}</span><span>{server.tool_count} discovered tool(s)</span>{server.is_sensitive && <span className="rounded bg-amber-400/10 px-2 py-1 text-amber-300">Sensitive server</span>}</div>
              {server.error_message && <p className="mt-3 rounded-lg bg-rose-500/10 p-2 text-xs text-rose-200">{server.error_message}</p>}
              <div className="mt-4 flex flex-wrap justify-end gap-2 border-t border-zinc-800 pt-3">
                {server.status === 'connected' ? <button disabled={busyId === server.id} onClick={() => void runServerAction(server, 'disconnect')} className="flex items-center gap-1.5 rounded-lg border border-zinc-700 px-3 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800 disabled:opacity-50"><Unplug className="h-3.5 w-3.5"/> Disconnect</button> : <button disabled={busyId === server.id} onClick={() => void runServerAction(server, 'connect')} className="flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-500 disabled:opacity-50">{busyId === server.id ? <Loader2 className="h-3.5 w-3.5 animate-spin"/> : <CheckCircle2 className="h-3.5 w-3.5"/>} Connect</button>}
                <button disabled={busyId === server.id} onClick={() => void runServerAction(server, 'delete')} className="flex items-center gap-1.5 rounded-lg border border-rose-500/20 px-3 py-1.5 text-xs text-rose-300 hover:bg-rose-500/10 disabled:opacity-50"><Trash2 className="h-3.5 w-3.5"/> Delete</button>
              </div>
            </article>)}
          </div>
        )}
      </div>

      {showForm && <div className="fixed inset-0 z-40 flex items-center justify-center overflow-y-auto bg-black/70 p-4 backdrop-blur-sm">
        <form onSubmit={handleCreate} className="my-auto w-full max-w-xl space-y-4 rounded-2xl border border-zinc-700 bg-[#151518] p-5 shadow-2xl md:p-6">
          <div className="flex items-center justify-between"><div><h2 className="text-base font-semibold text-white">Add MCP server</h2><p className="mt-1 text-xs text-zinc-400">Create a saved connection configuration.</p></div><button type="button" onClick={() => setShowForm(false)} className="rounded-lg p-2 text-zinc-400 hover:bg-zinc-800 hover:text-white"><X className="h-4 w-4"/></button></div>
          <label className="block space-y-1.5"><span className="text-xs text-zinc-300">Server name</span><input value={name} onChange={e => setName(e.target.value)} required placeholder="My MCP server" className="w-full rounded-lg border border-zinc-700 bg-black/30 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"/></label>
          <label className="block space-y-1.5"><span className="text-xs text-zinc-300">Transport</span><select value={transport} onChange={e => setTransport(e.target.value as MCPTransport)} className="w-full rounded-lg border border-zinc-700 bg-[#202024] px-3 py-2 text-sm text-white outline-none focus:border-blue-500"><option value="stdio">Local process (stdio)</option><option value="streamable_http">Remote Streamable HTTP</option></select></label>
          {transport === 'stdio' ? <><label className="block space-y-1.5"><span className="text-xs text-zinc-300">Command / executable</span><input value={command} onChange={e => setCommand(e.target.value)} placeholder="python" className="w-full rounded-lg border border-zinc-700 bg-black/30 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"/><span className="text-[11px] text-zinc-500">On Windows, use the executable available to the backend process.</span></label><label className="block space-y-1.5"><span className="text-xs text-zinc-300">Arguments (JSON array of strings, optional)</span><textarea value={argsText} onChange={e => setArgsText(e.target.value)} rows={3} placeholder={'["-m", "backend.app.mcp.test_server"]'} className="w-full rounded-lg border border-zinc-700 bg-black/30 px-3 py-2 font-mono text-xs text-white outline-none focus:border-blue-500"/></label></> : <label className="block space-y-1.5"><span className="text-xs text-zinc-300">MCP endpoint URL</span><input value={url} onChange={e => setUrl(e.target.value)} placeholder="https://example.com/mcp" className="w-full rounded-lg border border-zinc-700 bg-black/30 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"/></label>}
          <label className="flex items-center gap-2 text-xs text-zinc-300"><input type="checkbox" checked={sensitive} onChange={e => setSensitive(e.target.checked)} className="accent-amber-400"/> Mark this server as sensitive (agent calls require approval)</label>
          <div className="flex justify-end gap-2 border-t border-zinc-800 pt-4"><button type="button" onClick={() => setShowForm(false)} className="rounded-lg border border-zinc-700 px-4 py-2 text-xs text-zinc-300 hover:bg-zinc-800">Cancel</button><button disabled={saving} type="submit" className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50">{saving ? 'Saving…' : 'Save server'}</button></div>
        </form>
      </div>}
    </section>
  );
};
