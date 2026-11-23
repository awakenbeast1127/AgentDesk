import React, { useState } from 'react';
import { X, Key, ShieldCheck, Check } from 'lucide-react';
import type { SettingsData } from '../../types';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  settings: SettingsData;
  onSave: (data: Partial<SettingsData & { gemini_api_key?: string; pipedream_client_secret?: string; pipedream_client_id?: string }>) => Promise<void>;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  isOpen,
  onClose,
  settings,
  onSave,
}) => {
  const [geminiKey, setGeminiKey] = useState('');
  const [model, setModel] = useState(settings.gemini_model || 'gemini-3.8-flash');
  const [pipedreamId, setPipedreamId] = useState('');
  const [pipedreamSecret, setPipedreamSecret] = useState('');
  const [pipedreamProject, setPipedreamProject] = useState(settings.pipedream_project_id || '');
  const [isSaving, setIsSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  if (!isOpen) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setSaveSuccess(false);
    try {
      const payload: any = {
        gemini_model: model,
        pipedream_project_id: pipedreamProject,
      };
      if (geminiKey.trim()) payload.gemini_api_key = geminiKey.trim();
      if (pipedreamId.trim()) payload.pipedream_client_id = pipedreamId.trim();
      if (pipedreamSecret.trim()) payload.pipedream_client_secret = pipedreamSecret.trim();

      await onSave(payload);
      setSaveSuccess(true);
      setGeminiKey('');
      setPipedreamSecret('');
      setTimeout(() => setSaveSuccess(false), 2500);
    } catch (err) {
      console.error('Failed to save settings:', err);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-[#121215] border border-[#27272a] rounded-xl w-full max-w-lg shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="p-4 border-b border-[#27272a] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Key className="w-4 h-4 text-blue-400" />
            <h3 className="text-sm font-semibold text-white">AgentDesk Settings</h3>
          </div>
          <button
            onClick={onClose}
            className="text-zinc-400 hover:text-white p-1 rounded transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSave} className="p-6 space-y-5 text-xs">
          {/* Gemini API Key */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="font-medium text-zinc-300">Google Gemini API Key</label>
              <span className="text-[10px] text-zinc-500">
                {settings.has_gemini_key ? (
                  <span className="text-emerald-400 flex items-center gap-1">
                    <ShieldCheck className="w-3 h-3" /> Configured in backend
                  </span>
                ) : (
                  'Not configured'
                )}
              </span>
            </div>
            <input
              type="password"
              placeholder={settings.has_gemini_key ? '••••••••••••••••••••••••' : 'AIzaSy...'}
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
              className="w-full bg-[#18181b] border border-[#27272a] rounded-lg px-3 py-2 text-zinc-200 placeholder-zinc-600 focus:border-blue-500 outline-none font-mono"
            />
            <p className="text-[11px] text-zinc-500">
              Credentials are kept server-side and never exposed to the frontend.
            </p>
          </div>

          {/* Model Selection */}
          <div className="space-y-1.5">
            <label className="font-medium text-zinc-300">Gemini Model</label>
            <select
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="w-full bg-[#18181b] border border-[#27272a] rounded-lg px-3 py-2 text-zinc-200 focus:border-blue-500 outline-none font-mono"
            >
              <option value="gemini-3.8-flash">gemini-3.8-flash (Recommended)</option>
              <option value="gemini-3.5-flash-lite">gemini-3.5-flash-lite (Fastest / Lightweight)</option>
              <option value="gemini-3.1-pro-preview">gemini-3.1-pro-preview (Complex Reasoning)</option>
            </select>
          </div>

          {/* Pipedream Configuration */}
          <div className="pt-2 border-t border-[#27272a] space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-zinc-200">Pipedream Connect (Phase 3)</span>
              <span className="text-[10px] text-zinc-500 font-mono">REMOTE MCP</span>
            </div>

            <div className="space-y-1.5">
              <label className="font-medium text-zinc-400">OAuth Client ID</label>
              <input
                type="text"
                placeholder={settings.has_pipedream_id ? 'Configured' : 'Client ID from Pipedream settings'}
                value={pipedreamId}
                onChange={(e) => setPipedreamId(e.target.value)}
                className="w-full bg-[#18181b] border border-[#27272a] rounded-lg px-3 py-2 text-zinc-200 placeholder-zinc-600 focus:border-blue-500 outline-none font-mono text-[11px]"
              />
            </div>

            <div className="space-y-1.5">
              <label className="font-medium text-zinc-400">OAuth Client Secret</label>
              <input
                type="password"
                placeholder={settings.has_pipedream_secret ? '••••••••••••••••' : 'Client Secret'}
                value={pipedreamSecret}
                onChange={(e) => setPipedreamSecret(e.target.value)}
                className="w-full bg-[#18181b] border border-[#27272a] rounded-lg px-3 py-2 text-zinc-200 placeholder-zinc-600 focus:border-blue-500 outline-none font-mono text-[11px]"
              />
            </div>

            <div className="space-y-1.5">
              <label className="font-medium text-zinc-400">Project ID (Optional)</label>
              <input
                type="text"
                placeholder="proj_xxxxxxx"
                value={pipedreamProject}
                onChange={(e) => setPipedreamProject(e.target.value)}
                className="w-full bg-[#18181b] border border-[#27272a] rounded-lg px-3 py-2 text-zinc-200 placeholder-zinc-600 focus:border-blue-500 outline-none font-mono text-[11px]"
              />
            </div>
          </div>

          {/* Footer Save Button */}
          <div className="pt-3 border-t border-[#27272a] flex items-center justify-between">
            {saveSuccess ? (
              <span className="text-emerald-400 text-xs flex items-center gap-1.5">
                <Check className="w-3.5 h-3.5" /> Settings saved successfully
              </span>
            ) : (
              <span />
            )}
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="px-3 py-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-[#18181b] transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSaving}
                className="px-4 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-medium transition-colors cursor-pointer shadow-lg shadow-blue-600/20"
              >
                {isSaving ? 'Saving...' : 'Save Settings'}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
};
