import { useQuery } from '@tanstack/react-query'
import axios from 'axios'
import { useAuthStore } from '../../store/authStore'

const EVENT_ICONS = {
    created: '✦',
    approved: '✓',
    rejected: '✗',
    updated: '✏',
    deleted: '🗑',
    vector_indexed: '🧩',
    vector_removed: '🗑',
}

export default function AuditTrailDrawer({ memory, onClose }) {
    const { token } = useAuthStore()

    const { data: events = [], isLoading } = useQuery({
        queryKey: ['audit', memory.id],
        queryFn: () =>
            axios.get(`/api/memories/${memory.id}/audit`, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data),
    })

    return (
        <div
            className="fixed inset-0 z-50"
            onClick={(e) => e.target === e.currentTarget && onClose()}
        >
            <div className="absolute right-0 top-0 h-full w-96 bg-white shadow-2xl border-l border-gray-200 flex flex-col">
                <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
                    <h2 className="font-semibold text-gray-800 text-sm">Audit Trail</h2>
                    <button onClick={onClose} className="text-gray-400 hover:text-gray-700 text-lg">✕</button>
                </div>
                <p className="px-5 py-2 text-xs text-gray-500 border-b border-gray-100 line-clamp-1">{memory.title}</p>

                <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
                    {isLoading && <p className="text-sm text-gray-400">Loading…</p>}
                    {!isLoading && events.length === 0 && <p className="text-sm text-gray-400">No audit events yet.</p>}
                    {events.map((e) => (
                        <div key={e.id} className="flex gap-3 text-xs">
                            <span className="mt-0.5 text-base">{EVENT_ICONS[e.event_type] ?? '•'}</span>
                            <div>
                                <p className="font-medium text-gray-700 capitalize">{e.event_type.replace('_', ' ')}</p>
                                <p className="text-gray-400">by {e.performed_by} · {new Date(e.timestamp).toLocaleString()}</p>
                                {e.metadata_ && Object.keys(e.metadata_).length > 0 && (
                                    <pre className="mt-1 text-[10px] text-gray-400 bg-gray-50 rounded p-1 overflow-auto max-h-20">
                                        {JSON.stringify(e.metadata_, null, 2)}
                                    </pre>
                                )}
                            </div>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    )
}
