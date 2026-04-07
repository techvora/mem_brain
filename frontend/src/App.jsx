import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'react-hot-toast'
import { useAuthStore } from './store/authStore'
import Sidebar from './components/layout/Sidebar'
import LoginPage from './pages/LoginPage'
import ExecutiveChatPage from './pages/ExecutiveChatPage'
import AssistantChatPage from './pages/AssistantChatPage'
import ProjectChatPage from './pages/ProjectChatPage'
import MemoryManagerPage from './pages/MemoryManagerPage'
import ProjectsPage from './pages/ProjectsPage'

const qc = new QueryClient()

function ProtectedLayout({ children }) {
    const { token } = useAuthStore()
    if (!token) return <Navigate to="/login" replace />
    return (
        <div className="flex h-screen overflow-hidden">
            <Sidebar />
            <main className="flex-1 overflow-auto">{children}</main>
        </div>
    )
}

export default function App() {
    return (
        <QueryClientProvider client={qc}>
            <BrowserRouter>
                <Toaster position="bottom-right" />
                <Routes>
                    <Route path="/login" element={<LoginPage />} />
                    <Route path="/executive/chat" element={<ProtectedLayout><ExecutiveChatPage /></ProtectedLayout>} />
                    <Route path="/executive/memories" element={<ProtectedLayout><MemoryManagerPage /></ProtectedLayout>} />
                    <Route path="/executive/projects" element={<ProtectedLayout><ProjectsPage /></ProtectedLayout>} />
                    <Route path="/chat" element={<ProtectedLayout><AssistantChatPage /></ProtectedLayout>} />
                    <Route path="/chat/project/:projectId" element={<ProtectedLayout><ProjectChatPage /></ProtectedLayout>} />
                    <Route path="/" element={<Navigate to="/chat" replace />} />
                </Routes>
            </BrowserRouter>
        </QueryClientProvider>
    )
}
