import { useState } from 'react'
import axios from 'axios'
import { useAuthStore } from '../../store/authStore'

const SCOPE_OPTIONS = [
    { value: 'chief_of_staff', label: 'Chief of Staff' },
    { value: 'assistant', label: 'Assistant' },
    { value: 'guest', label: 'Guest' },
]

const MEMORY_CLASS_OPTIONS = [
    { value: 'org', label: 'Organization' },
    { value: 'project', label: 'Project' },
    { value: 'task', label: 'Task' },
    { value: 'personal', label: 'Personal' },
    { value: 'external_research', label: 'External Research' },
]

export default function RBACscopeModal({ memory, onClose, onApproved }) {
    const [selected, setSelected] = useState(['chief_of_staff', 'assistant'])
    const [selectedClass, setSelectedClass] = useState(memory.memory_class)
    const [loading, setLoading] = useState(false)
    const { token } = useAuthStore()

    const toggle = (v) =>
        setSelected((p) => (p.includes(v) ? p.filter((x) => x !== v) : [...p, v]))

    const handleApprove = async () => {
        setLoading(true)
        try {
            await axios.patch(`/api/memories/${memory.id}/approve`,
                {
                    visibility_scope: selected,
                    memory_class: selectedClass
                },
                { headers: { Authorization: `Bearer ${token}` } }
            )
            onApproved(memory.id)
            onClose()
        } catch (e) {
            console.error(e)
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-2xl w-full max-w-md p-6 shadow-2xl">
                <h2 className="text-base font-bold text-gray-900 mb-1">Who should access this memory?</h2>
                <p className="text-xs text-gray-500 mb-4">Choose who can see this memory across the org.</p>

                <div className="bg-gray-50 rounded-xl p-3 mb-4 space-y-1">
                    <p className="text-xs font-semibold text-gray-700">{memory.title}</p>
                    <p className="text-[11px] text-gray-500 line-clamp-3">{memory.canonical_summary}</p>
                </div>

                <div className="mb-4">
                    <label className="text-xs font-semibold text-gray-700 block mb-1.5">Memory Category</label>
                    <select
                        value={selectedClass}
                        onChange={(e) => setSelectedClass(e.target.value)}
                        className="w-full text-xs border border-gray-200 rounded-lg px-2 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400 text-gray-700 bg-white"
                    >
                        {MEMORY_CLASS_OPTIONS.map(opt => (
                            <option key={opt.value} value={opt.value}>{opt.label}</option>
                        ))}
                    </select>
                </div>

                {selectedClass === 'org' && (
                    <div className="bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 mb-4 text-[10px] text-amber-800 leading-tight">
                        ⚠️ <strong>Org-level memory</strong> — will be visible to the selected roles org-wide.
                    </div>
                )}

                <div className="space-y-2 mb-5">
                    {SCOPE_OPTIONS.map((opt) => (
                        <label key={opt.value} className="flex items-center gap-3 cursor-pointer">
                            <input
                                type="checkbox"
                                checked={selected.includes(opt.value)}
                                onChange={() => toggle(opt.value)}
                                className="w-4 h-4 text-indigo-600 rounded"
                            />
                            <span className="text-sm text-gray-700">{opt.label}</span>
                        </label>
                    ))}
                </div>

                <div className="flex gap-3">
                    <button onClick={onClose} className="flex-1 border border-gray-200 text-gray-600 py-2 rounded-xl text-sm hover:bg-gray-50 transition-colors">Cancel</button>
                    <button
                        onClick={handleApprove}
                        disabled={loading}
                        className="flex-1 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white py-2 rounded-xl text-sm font-medium transition-colors"
                    >
                        {loading ? 'Approving…' : 'Approve & Set Scope'}
                    </button>
                </div>
            </div>
        </div>
    )
}
