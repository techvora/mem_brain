import { useState } from 'react'

export default function MemoryCitation({ retrieved = [] }) {
    const [expanded, setExpanded] = useState(false)
    if (!retrieved.length) return null

    return (
        <div className="mt-2 space-y-1">
            {retrieved.map((r, i) => {
                const meta = r.metadata ?? {}
                return (
                    <div key={i} className="bg-indigo-50 border border-indigo-100 rounded-lg px-3 py-2 text-xs">
                        <div className="flex items-center gap-2 cursor-pointer" onClick={() => setExpanded((p) => !p)}>
                            <span>📌</span>
                            <span className="font-medium text-indigo-800">
                                {meta.title ?? 'Executive Memory'}
                            </span>
                            <span className="bg-indigo-200 text-indigo-700 px-1.5 py-0.5 rounded-full text-[10px] capitalize">
                                {meta.memory_class ?? '?'}
                            </span>
                            <span className="ml-auto text-indigo-400">{expanded ? '▲' : '▼'}</span>
                        </div>
                        {expanded && (
                            <p className="mt-1 text-gray-600 leading-relaxed">{r.memory ?? ''}</p>
                        )}
                    </div>
                )
            })}
        </div>
    )
}
