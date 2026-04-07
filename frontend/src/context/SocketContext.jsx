import { createContext, useContext, useEffect, useRef } from 'react'
import { io } from 'socket.io-client'
import { useMemoryStore } from '../store/memoryStore'

const SocketContext = createContext(null)

export function SocketProvider({ children }) {
    const socketRef = useRef(null)
    const { addProposal, setProactive } = useMemoryStore()

    useEffect(() => {
        socketRef.current = io('http://localhost:8000', { transports: ['websocket'] })
        const s = socketRef.current
        s.on('memory_proposal', (data) => addProposal(data))
        s.on('proactive_memory', (data) => setProactive(data))
        return () => s.disconnect()
    }, [])  // eslint-disable-line

    const joinConversation = (conversationId) => {
        socketRef.current?.emit('join_conversation', { conversation_id: conversationId })
    }

    return (
        <SocketContext.Provider value={{ socket: socketRef.current, joinConversation }}>
            {children}
        </SocketContext.Provider>
    )
}

export const useSocket = () => useContext(SocketContext)
