import { useAgent } from '../hooks/useAgent'
import ChatWindow from '../components/chat/ChatWindow'
import Header from '../components/layout/Header'
import toast from 'react-hot-toast'
import { useState, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'

export default function AssistantChatPage() {
    const { messages, agentSteps, loading, sendMessage, endSession, loadSession, startNewSession } = useAgent('assistant')
    const [searchParams] = useSearchParams()
    const sessionId = searchParams.get('session_id')
    const [selectedMemoryClass, setSelectedMemoryClass] = useState('')

    useEffect(() => {
        if (sessionId) loadSession(sessionId)
        else startNewSession()
    }, [sessionId, loadSession, startNewSession])

    const handleEndSession = async () => {
        await endSession()
        toast.success('Session summary sent for Executive approval')
    }

    return (
        <div className="flex flex-col h-screen">
            <Header />
            <div className="flex items-center gap-3 px-4 py-2 border-b border-gray-200 bg-white">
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
            <div className="flex-1 overflow-hidden">
                <ChatWindow
                    messages={messages}
                    agentSteps={agentSteps}
                    loading={loading}
                    onSend={(text) => sendMessage(text, null, selectedMemoryClass || null)}
                    onEndSession={handleEndSession}
                    showEndSession
                />
            </div>
        </div>
    )
}
