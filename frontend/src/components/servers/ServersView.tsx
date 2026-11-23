import React from 'react';
import { Server, Plus } from 'lucide-react';

interface ServersViewProps {
  onOpenSettings?: () => void;
}

export const ServersView: React.FC<ServersViewProps> = () => {
  return (
    <div className="flex-1 flex flex-col h-screen bg-[#09090b] text-zinc-100 overflow-y-auto">
      {/* Header */}
      <header className="h-14 border-b border-[#27272a] px-8 flex items-center justify-between bg-[#121215]/50 backdrop-blur">
        <div>
          <h1 className="text-sm font-semibold text-white">MCP Servers</h1>
          <p className="text-[11px] text-zinc-400">Manage local subprocess (stdio) and remote Streamable HTTP connections</p>
        </div>
        <button
          onClick={() => alert("Server configuration modal will activate in Phase 2.")}
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium shadow-md shadow-blue-600/20 transition-all cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" />
          Add MCP Server
        </button>
      </header>

      {/* Content */}
      <div className="p-8 max-w-5xl space-y-6">
        <div className="p-4 rounded-xl bg-blue-500/10 border border-blue-500/20 text-xs text-blue-300 flex items-start gap-3">
          <Server className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold block mb-0.5">Phase 2 MCP Client Manager Preview</span>
            In Phase 2, this dashboard will connect to active MCP servers, query tools dynamically, and monitor connection health over both stdio and Streamable HTTP.
          </div>
        </div>

        {/* Server Cards Preview */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-5 rounded-xl bg-[#121215] border border-[#27272a] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-zinc-600" />
                <span className="font-semibold text-sm text-white">Local Test Server</span>
              </div>
              <span className="text-[10px] font-mono bg-zinc-800 text-zinc-400 px-2 py-0.5 rounded border border-zinc-700">
                stdio
              </span>
            </div>
            <p className="text-xs text-zinc-400">
              Built-in test MCP server providing calculator, system time, and echo tools.
            </p>
            <div className="pt-2 border-t border-[#27272a] flex items-center justify-between text-xs text-zinc-500">
              <span>Status: Ready to connect in Phase 2</span>
            </div>
          </div>

          <div className="p-5 rounded-xl bg-[#121215] border border-[#27272a] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-zinc-600" />
                <span className="font-semibold text-sm text-white">Pipedream Connect</span>
              </div>
              <span className="text-[10px] font-mono bg-purple-500/10 text-purple-400 px-2 py-0.5 rounded border border-purple-500/30">
                remote
              </span>
            </div>
            <p className="text-xs text-zinc-400">
              Connect 3,000+ cloud integrations including Gmail, GitHub, Notion, and Slack.
            </p>
            <div className="pt-2 border-t border-[#27272a] flex items-center justify-between text-xs text-zinc-500">
              <span>Status: Configurable in Settings (Phase 3)</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
