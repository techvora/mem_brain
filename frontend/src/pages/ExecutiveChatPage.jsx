import { useAgent } from '../hooks/useAgent'
import ChatWindow from '../components/chat/ChatWindow'
import Header from '../components/layout/Header'
import { useMemoryStore } from '../store/memoryStore'
import { useAuthStore } from '../store/authStore'
import axios from 'axios'
import RBACscopeModal from '../components/memory/RBACscopeModal'
import { useState, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import toast from 'react-hot-toast'

export default function ExecutiveChatPage() {
    const { messages, agentSteps, loading, sendMessage, endSession, loadSession, startNewSession } = useAgent('executive')
    const [searchParams] = useSearchParams()
    const sessionId = searchParams.get('session_id')
    const [selectedMemoryClass, setSelectedMemoryClass] = useState('')

    useEffect(() => {
        if (sessionId) loadSession(sessionId)
        else startNewSession()
    }, [sessionId, loadSession, startNewSession])

    const proposals = useMemoryStore((s) => s.proposals)
    const removeProposal = useMemoryStore((s) => s.removeProposal)
    const [scopeTarget, setScopeTarget] = useState(null)
    const { token } = useAuthStore()

    const handleReject = async (id) => {
        try {
            await axios.patch(`/api/memories/${id}/reject`, {}, { headers: { Authorization: `Bearer ${token}` } })
            removeProposal(id)
            toast.success('Memory rejected')
        } catch { toast.error('Failed to reject') }
    }

    return (
        <div className="flex flex-col h-screen">
            <Header />
            <div className="flex-1 relative overflow-hidden">
                {/* Memory proposal toasts */}
                <div className="absolute top-4 right-4 z-40 space-y-2 max-w-sm">
                    {proposals.map((p) => (
                        <div key={p.memory_id} className={`rounded-xl px-4 py-3 shadow-lg text-sm text-white ${p.status === 'auto_saved' ? 'bg-green-700' : 'bg-amber-600'}`}>
                            <div className="flex items-center gap-2 mb-1">
                                <span className="text-xs bg-white/20 px-2 py-0.5 rounded-full capitalize">{p.class}</span>
                                <span>{p.status === 'auto_saved' ? '💾 Saved' : '⏳ Pending'}</span>
                            </div>
                            <p className="font-medium text-xs truncate">{p.title}</p>
                            {p.status !== 'auto_saved' && (
                                <div className="flex gap-2 mt-2">
                                    <button onClick={() => setScopeTarget(p)} className="text-xs bg-white text-amber-700 px-2 py-0.5 rounded-full font-medium">Approve</button>
                                    <button onClick={() => handleReject(p.memory_id)} className="text-xs text-white/70 hover:text-white">Reject</button>
                                </div>
                            )}
                        </div>
                    ))}
                </div>

                <div className="flex items-center gap-3 px-4 py-2 border-b border-gray-200 bg-white relative z-40">
                    <label className="text-xs text-gray-500 font-medium">Memory Context:</label>
                    <select
                        value={selectedMemoryClass}
                        onChange={(e) => setSelectedMemoryClass(e.target.value)}
                        className="text-sm border border-gray-200 rounded-lg px-2 py-1 focus:outline-none focus:ring-2 focus:ring-indigo-400 text-gray-700 bg-white"
                    >
                        <option value="">None (General)</option>
                        <option value="org">Organization</option>
                        <option value="project">Project</option>
                        <option value="task">Task</option>
                        <option value="personal">Personal</option>
                        <option value="external_research">External Research</option>
                    </select>
                </div>
                <ChatWindow
                    messages={messages}
                    agentSteps={agentSteps}
                    loading={loading}
                    onSend={(text) => sendMessage(text, null, selectedMemoryClass || null)}
                    onEndSession={endSession}
                />
            </div>

            {scopeTarget && (
                <RBACscopeModal
                    memory={{ id: scopeTarget.memory_id, title: scopeTarget.title, canonical_summary: scopeTarget.canonical_summary, memory_class: scopeTarget.class }}
                    onClose={() => setScopeTarget(null)}
                    onApproved={(id) => { removeProposal(id); toast.success('Memory approved') }}
                />
            )}
        </div>
    )
}
