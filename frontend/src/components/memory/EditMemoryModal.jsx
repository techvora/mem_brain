import { useState } from 'react'
import axios from 'axios'
import { useAuthStore } from '../../store/authStore'

export default function EditMemoryModal({ memory, onClose, onSaved }) {
    const [title, setTitle] = useState(memory.title)
    const [summary, setSummary] = useState(memory.canonical_summary)
    const [selected, setSelected] = useState(memory.visibility_scope || [])
    const [loading, setLoading] = useState(false)
    const { token } = useAuthStore()

    const SCOPE_OPTIONS = [
        { value: 'chief_of_staff', label: 'Chief of Staff' },
        { value: 'assistant', label: 'Assistant' },
        { value: 'guest', label: 'Guest' },
    ]

    const toggle = (v) =>
        setSelected((p) => (p.includes(v) ? p.filter((x) => x !== v) : [...p, v]))

    const handleSave = async () => {
        setLoading(true)
        try {
            await axios.patch(`/api/memories/${memory.id}`,
                { title, canonical_summary: summary, visibility_scope: selected },
                { headers: { Authorization: `Bearer ${token}` } }
            )
            onSaved()
            onClose()
        } catch (e) {
            console.error(e)
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-2xl w-full max-w-lg p-6 shadow-2xl">
                <h2 className="text-base font-bold text-gray-900 mb-4">Edit Memory</h2>
                <div className="space-y-4">
                    <div>
                        <label className="block text-xs font-medium text-gray-600 mb-1">Title</label>
                        <input
                            value={title}
                            onChange={(e) => setTitle(e.target.value)}
                            className="w-full text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400"
                        />
                    </div>
                    <div>
                        <label className="block text-xs font-medium text-gray-600 mb-1">Summary</label>
                        <textarea
                            value={summary}
                            onChange={(e) => setSummary(e.target.value)}
                            rows={5}
                            className="w-full text-sm border border-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-400 resize-none"
                        />
                    </div>
                    <div>
                        <label className="block text-xs font-medium text-gray-600 mb-2">Visibility Scope</label>
                        <div className="flex flex-wrap gap-4">
                            {SCOPE_OPTIONS.map((opt) => (
                                <label key={opt.value} className="flex items-center gap-2 cursor-pointer">
                                    <input
                                        type="checkbox"
                                        checked={selected.includes(opt.value)}
                                        onChange={() => toggle(opt.value)}
                                        className="w-4 h-4 text-indigo-600 rounded"
                                    />
                                    <span className="text-xs text-gray-700">{opt.label}</span>
                                </label>
                            ))}
                        </div>
                    </div>
                </div>
                <div className="flex gap-3 mt-5">
                    <button onClick={onClose} className="flex-1 border border-gray-200 text-gray-600 py-2 rounded-xl text-sm hover:bg-gray-50 transition-colors">Cancel</button>
                    <button
                        onClick={handleSave}
                        disabled={loading}
                        className="flex-1 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white py-2 rounded-xl text-sm font-medium transition-colors"
                    >
                        {loading ? 'Saving…' : 'Save Changes'}
                    </button>
                </div>
            </div>
        </div>
    )
}
