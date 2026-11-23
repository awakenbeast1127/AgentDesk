import React from 'react';
import { Wrench, Search } from 'lucide-react';

export const ToolsView: React.FC = () => {
  return (
    <div className="flex-1 flex flex-col h-screen bg-[#09090b] text-zinc-100 overflow-y-auto">
      <header className="h-14 border-b border-[#27272a] px-8 flex items-center justify-between bg-[#121215]/50 backdrop-blur">
        <div>
          <h1 className="text-sm font-semibold text-white">Tool Catalog</h1>
          <p className="text-[11px] text-zinc-400">Aggregated tools and input schemas discovered from connected MCP servers</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-zinc-500 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search tools..."
              className="bg-[#18181b] border border-[#27272a] rounded-lg pl-8 pr-3 py-1.5 text-xs text-zinc-200 outline-none w-56 focus:border-blue-500"
            />
          </div>
        </div>
      </header>

      <div className="p-8 max-w-5xl space-y-4">
        <div className="p-8 rounded-xl border border-dashed border-[#27272a] text-center max-w-md mx-auto my-12">
          <Wrench className="w-8 h-8 text-zinc-600 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-zinc-300 mb-1">Dynamic Tool Discovery</h3>
          <p className="text-xs text-zinc-500 leading-relaxed">
            In Phase 2, all discovered tools from connected MCP servers will appear here with interactive schema inspectors and sensitive operation indicators.
          </p>
        </div>
      </div>
    </div>
  );
};
