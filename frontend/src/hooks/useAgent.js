import { useState, useCallback } from 'react'
import axios from 'axios'
import { useAuthStore } from '../store/authStore'

export function useAgent(mode = 'assistant') {
    const [messages, setMessages] = useState([])
    const [agentSteps, setAgentSteps] = useState([])
    const [loading, setLoading] = useState(false)
    const { token } = useAuthStore()
    const [conversationId, setConversationId] = useState(() => `conv-${Date.now()}`)

    const loadSession = useCallback(async (id) => {
        if (!id) return;
        setConversationId(id)
        setAgentSteps([])
        try {
            const res = await axios.get(`/api/chat/sessions/${id}`, { headers: { Authorization: `Bearer ${token}` } })
            setMessages(res.data.messages || [])
        } catch {
            setMessages([])
        }
    }, [token])

    const startNewSession = useCallback(() => {
        const id = `conv-${Date.now()}`
        setConversationId(id)
        setMessages([])
        setAgentSteps([])
    }, [])

    const sendMessage = useCallback(async (text, projectId = null, memoryClass = null) => {
        setLoading(true)
        setAgentSteps([])
        setMessages((prev) => [...prev, { role: 'user', content: text }])

        try {
            const endpoint = mode === 'executive' ? '/api/chat/executive' : '/api/chat/assistant'
            const response = await fetch(endpoint, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify({
                    message: text,
                    conversation_id: conversationId,
                    project_id: projectId,
                    memory_class: memoryClass
                })
            })

            if (!response.ok) throw new Error('Network response was not ok')

            const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
            let buffer = ''

            while (true) {
                const { value, done } = await reader.read()
                if (done) break
                buffer += value

                const lines = buffer.split('\n')
                buffer = lines.pop() // keep incomplete last line

                let currentEvent = ''
                for (const line of lines) {
                    const trimmedLine = line.trim()
                    if (!trimmedLine) continue

                    if (trimmedLine.startsWith('event: ')) {
                        currentEvent = trimmedLine.replace('event: ', '').trim()
                    } else if (trimmedLine.startsWith('data: ')) {
                        const dataStr = trimmedLine.replace('data: ', '').trim()
                        try {
                            const data = JSON.parse(dataStr)

                            if (currentEvent === 'agent_step') {
                                setAgentSteps((prev) => [...prev, data])
                            } else if (currentEvent === 'agent_stream') {
                                setMessages((prev) => {
                                    const newMessages = [...prev]
                                    const last = newMessages[newMessages.length - 1]
                                    if (last && last.role === 'assistant' && last.isStreaming) {
                                        newMessages[newMessages.length - 1] = { ...last, content: last.content + data.token }
                                    } else {
                                        newMessages.push({ role: 'assistant', content: data.token, isStreaming: true })
                                    }
                                    return newMessages
                                })
                            } else if (currentEvent === 'agent_complete') {
                                setMessages((prev) => {
                                    const newMessages = [...prev]
                                    const last = newMessages[newMessages.length - 1]
                                    if (last && last.role === 'assistant' && last.isStreaming) {
                                        newMessages[newMessages.length - 1] = { ...last, isStreaming: false, content: data.response }
                                    } else {
                                        newMessages.push({ role: 'assistant', content: data.response, retrieved: [] })
                                    }
                                    return newMessages
                                })
                            } else if (currentEvent === 'memory_proposal') {
                                const addProposal = (await import('../store/memoryStore')).useMemoryStore.getState().addProposal
                                addProposal(data)
                            } else if (currentEvent === 'record_saved') {
                                const addProposal = (await import('../store/memoryStore')).useMemoryStore.getState().addProposal
                                addProposal({ ...data, status: 'auto_saved' })
                            } else if (currentEvent === 'proactive_memory') {
                                const addProposal = (await import('../store/memoryStore')).useMemoryStore.getState().addProposal
                                addProposal({ ...data, status: 'proactive', memory_id: `pro-${Date.now()}` })
                            }
                        } catch (e) {
                            console.error('Failed to parse SSE data:', dataStr, e)
                        }
                    }
                }
            }
        } catch (err) {
            console.error('SSE Error:', err)
            setMessages((prev) => [
                ...prev,
                { role: 'assistant', content: 'Error: could not reach the agent.' },
            ])
        } finally {
            setLoading(false)
        }
    }, [mode, token, conversationId])

    const endSession = useCallback(async () => {
        await axios.post(
            '/api/chat/session/end',
            { conversation_id: conversationId, messages: messages.map((m) => ({ role: m.role, content: m.content })) },
            { headers: { Authorization: `Bearer ${token}` } }
        )
    }, [messages, conversationId, token])

    return { messages, agentSteps, loading, sendMessage, endSession, conversationId, loadSession, startNewSession }
}
