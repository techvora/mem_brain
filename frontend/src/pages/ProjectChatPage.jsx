import { useState, useEffect } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import axios from 'axios'
import { useAuthStore } from '../store/authStore'
import { useAgent } from '../hooks/useAgent'
import ChatWindow from '../components/chat/ChatWindow'
import Header from '../components/layout/Header'
import toast from 'react-hot-toast'

export default function ProjectChatPage() {
    const { projectId } = useParams()
    const { token } = useAuthStore()
    const { messages, agentSteps, loading, sendMessage, endSession, loadSession, startNewSession } = useAgent('assistant')
    const [searchParams] = useSearchParams()
    const sessionId = searchParams.get('session_id')

    useEffect(() => {
        if (sessionId) loadSession(sessionId)
        else startNewSession()
    }, [sessionId, loadSession, startNewSession])
    const [selectedProject, setSelectedProject] = useState(projectId ?? '')

    const { data: projects = [] } = useQuery({
        queryKey: ['projects'],
        queryFn: () =>
            axios.get('/api/projects', { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data),
        enabled: !!token,
    })

    const handleEndSession = async () => {
        await endSession()
        toast.success('Session summary sent for Executive approval')
    }

    return (
        <div className="flex flex-col h-screen">
            <Header />
            <div className="flex items-center gap-3 px-4 py-2 border-b border-gray-200 bg-white">
                <label className="text-xs text-gray-500 font-medium">Project context:</label>
                <select
                    value={selectedProject}
                    onChange={(e) => setSelectedProject(e.target.value)}
                    className="text-sm border border-gray-200 rounded-lg px-2 py-1 focus:outline-none focus:ring-2 focus:ring-indigo-400"
                >
                    <option value="">None (General)</option>
                    {projects.map((p) => (
                        <option key={p.id} value={p.id}>{p.name}</option>
                    ))}
                </select>
            </div>
            <div className="flex-1 overflow-hidden">
                <ChatWindow
                    messages={messages}
                    agentSteps={agentSteps}
                    loading={loading}
                    onSend={(text) => sendMessage(text, selectedProject || null)}
                    onEndSession={handleEndSession}
                    showEndSession
                    projectId={selectedProject || null}
                />
            </div>
        </div>
    )
}
