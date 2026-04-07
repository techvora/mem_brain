const STEP_ICONS = {
    loading: '⏳',
    planning: '🤔',
    recall: '🔍',
    tool_call: '🔧',
    scoring: '⭐',
    persisting: '💾',
    complete: '✅',
    error: '❌',
    error_node: '❌',
}

export default function AgentStepStream({ steps, collapsed, onToggle }) {
    if (!steps.length) return null

    return (
        <div className="border border-gray-200 rounded-lg overflow-hidden text-xs">
            <button
                onClick={onToggle}
                className="w-full flex items-center justify-between px-3 py-2 bg-gray-50 text-gray-600 hover:bg-gray-100 transition-colors"
            >
                <span className="font-medium">Agent Steps ({steps.length})</span>
                <span>{collapsed ? '▼' : '▲'}</span>
            </button>
            {!collapsed && (
                <div className="divide-y divide-gray-100 max-h-48 overflow-y-auto">
                    {steps.map((s, i) => (
                        <div key={i} className="flex items-start gap-2 px-3 py-2 animate-in fade-in">
                            <span>{STEP_ICONS[s.step] ?? '•'}</span>
                            <div>
                                <span className="font-medium text-gray-700 capitalize">{s.step}</span>
                                {s.message && <p className="text-gray-500 mt-0.5">{s.message}</p>}
                                {s.scratchpad && <p className="text-gray-500 mt-1 whitespace-pre-wrap text-[11px] leading-relaxed break-words bg-white/50 p-2 rounded border border-gray-100">{s.scratchpad}</p>}
                                {s.tool_name && <p className="text-indigo-600 mt-0.5">Tool: {s.tool_name}</p>}
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    )
}
