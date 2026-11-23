import React from 'react';
import { Activity } from 'lucide-react';

export const ActivityView: React.FC = () => {
  return (
    <div className="flex-1 flex flex-col h-screen bg-[#09090b] text-zinc-100 overflow-y-auto">
      <header className="h-14 border-b border-[#27272a] px-8 flex items-center justify-between bg-[#121215]/50 backdrop-blur">
        <div>
          <h1 className="text-sm font-semibold text-white">Agent Activity & Tool Executions</h1>
          <p className="text-[11px] text-zinc-400">Audit trail of all tool invocations, user approvals, durations, and outputs</p>
        </div>
      </header>

      <div className="p-8 max-w-5xl space-y-4">
        <div className="p-8 rounded-xl border border-dashed border-[#27272a] text-center max-w-md mx-auto my-12">
          <Activity className="w-8 h-8 text-zinc-600 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-zinc-300 mb-1">Execution Audit Trail</h3>
          <p className="text-xs text-zinc-500 leading-relaxed">
            In Phase 4, every tool call executed by the Gemini agent across all MCP servers will be logged here with input parameters, approval timestamps, and return values.
          </p>
        </div>
      </div>
    </div>
  );
};
