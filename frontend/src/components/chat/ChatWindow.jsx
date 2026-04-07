import { useState, useRef, useEffect } from 'react'
import MessageBubble from './MessageBubble'
import AgentStepStream from './AgentStepStream'
import { useMemoryStore } from '../../store/memoryStore'

export default function ChatWindow({ messages, agentSteps, loading, onSend, onEndSession, showEndSession = false, projectId = null }) {
    const [input, setInput] = useState('')
    const [collapsed, setCollapsed] = useState(true)
    const proactive = useMemoryStore((s) => s.proactive)
    const clearProactive = useMemoryStore((s) => s.clearProactive)
    const bottomRef = useRef(null)

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages])

    const handleSend = (e) => {
        e.preventDefault()
        if (!input.trim() || loading) return
        onSend(input.trim(), projectId)
        setInput('')
    }

    return (
        <div className="flex flex-col h-full bg-gray-50">
            {proactive && (
                <div className="absolute left-4 top-16 z-50 bg-indigo-700 text-white rounded-xl shadow-xl px-4 py-3 max-w-xs text-sm animate-in slide-in-from-left">
                    <p className="font-semibold mb-1">📌 Relevant Memory</p>
                    <p className="text-indigo-200 text-xs">{proactive.title}</p>
                    <p className="text-white/80 text-xs mt-1 line-clamp-2">{proactive.summary}</p>
                    <button onClick={clearProactive} className="absolute top-2 right-2 text-indigo-300 hover:text-white text-xs">✕</button>
                </div>
            )}

            <div className="flex-1 overflow-y-auto px-6 py-4">
                {messages.length === 0 && (
                    <div className="flex items-center justify-center h-full text-gray-400 text-sm">
                        Start the conversation…
                    </div>
                )}
                {messages.map((m, i) => <MessageBubble key={i} message={m} />)}
                {loading && (
                    <div className="flex justify-start mb-4">
                        <div className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm">
                            <div className="flex gap-1">
                                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:0ms]" />
                                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:150ms]" />
                                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce [animation-delay:300ms]" />
                            </div>
                        </div>
                    </div>
                )}
                <div ref={bottomRef} />
            </div>

            <div className="border-t border-gray-200 px-4 py-3 bg-white space-y-2">
                <AgentStepStream steps={agentSteps} collapsed={collapsed} onToggle={() => setCollapsed((p) => !p)} />
                <form onSubmit={handleSend} className="flex gap-3">
                    <input
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        placeholder="Type a message…"
                        className="flex-1 bg-gray-100 rounded-xl px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
                        disabled={loading}
                    />
                    <button
                        type="submit"
                        disabled={loading || !input.trim()}
                        className="bg-indigo-600 hover:bg-indigo-700 disabled:opacity-40 text-white px-4 py-2 rounded-xl text-sm font-medium transition-colors"
                    >
                        Send
                    </button>
                    {showEndSession && (
                        <button
                            type="button"
                            onClick={onEndSession}
                            className="border border-gray-300 text-gray-600 hover:bg-gray-50 px-3 py-2 rounded-xl text-xs transition-colors"
                        >
                            End Session
                        </button>
                    )}
                </form>
            </div>
        </div>
    )
}
