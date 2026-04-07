import { NavLink, useNavigate } from 'react-router-dom'
import { useAuthStore } from '../../store/authStore'
import { useQuery } from '@tanstack/react-query'
import axios from 'axios'

const CLASS_PALETTE = {
    executive: 'bg-indigo-600',
    chief_of_staff: 'bg-blue-600',
    assistant: 'bg-cyan-600',
    guest: 'bg-gray-500',
}

function NavItem({ to, children }) {
    return (
        <NavLink
            to={to}
            className={({ isActive }) =>
                `flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${isActive ? 'bg-white/10 text-white' : 'text-gray-400 hover:text-white hover:bg-white/5'
                }`
            }
        >
            {children}
        </NavLink>
    )
}

export default function Sidebar() {
    const { user, token, logout } = useAuthStore()
    const navigate = useNavigate()
    const isExecutive = user?.role === 'executive'

    const { data: projects = [] } = useQuery({
        queryKey: ['projects'],
        queryFn: () =>
            axios.get('/api/projects', { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data),
        enabled: !!token,
    })

    const { data: sessions = [] } = useQuery({
        queryKey: ['sessions'],
        queryFn: () =>
            axios.get('/api/chat/sessions', { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data),
        enabled: !!token,
        refetchInterval: 5000,
    })

    const handleLogout = () => {
        logout()
        navigate('/login')
    }

    return (
        <aside className="w-56 min-h-screen bg-gray-900 border-r border-gray-700 flex flex-col">
            <div className="px-4 py-4 border-b border-gray-700">
                <h1 className="text-white font-bold text-sm tracking-wide">🧠 MemBrain</h1>
            </div>

            <nav className="flex-1 px-2 py-4 space-y-1 overflow-y-auto">
                {isExecutive ? (
                    <div>
                        <p className="px-3 py-1 text-xs font-semibold text-gray-500 uppercase tracking-wider">Executive</p>
                        <NavItem to="/executive/chat">💬 New Chat</NavItem>
                        <NavItem to="/executive/memories">🗃 Memory Manager</NavItem>
                        <NavItem to="/executive/projects">📁 Projects</NavItem>
                    </div>
                ) : (
                    <div>
                        <p className="px-3 py-1 text-xs font-semibold text-gray-500 uppercase tracking-wider">My Workspace</p>
                        <NavItem to="/chat">💬 New Chat</NavItem>
                        <p className="px-3 py-2 text-xs font-semibold text-gray-500 uppercase tracking-wider mt-2">Projects</p>
                        {projects.map((p) => (
                            <NavItem key={p.id} to={`/chat/project/${p.id}`}>
                                📂 {p.name}
                            </NavItem>
                        ))}
                    </div>
                )}

                <div className="mt-8">
                    <p className="px-3 py-1 text-xs font-semibold text-gray-500 uppercase tracking-wider">Recent Sessions</p>
                    {sessions.map((s) => (
                        <NavLink
                            key={s.id}
                            to={isExecutive ? `/executive/chat?session_id=${s.id}` : `/chat?session_id=${s.id}`}
                            className={({ isActive }) =>
                                `block px-3 py-2 mt-1 rounded-lg text-xs truncate transition-colors ${isActive ? 'bg-white/10 text-white' : 'text-gray-400 hover:text-white hover:bg-white/5'}`
                            }
                            title={s.title}
                        >
                            <span className="text-gray-500 mr-2">🕒</span>
                            {s.title}
                        </NavLink>
                    ))}
                    {sessions.length === 0 && <p className="px-3 py-2 text-xs text-gray-600">No past sessions</p>}
                </div>
            </nav>

            <div className="px-3 py-4 border-t border-gray-700">
                <div className="flex items-center gap-2 mb-3">
                    <div className={`w-8 h-8 rounded-full flex items-center justify-center text-white text-xs font-bold ${CLASS_PALETTE[user?.role] ?? 'bg-gray-600'}`}>
                        {user?.name?.[0]?.toUpperCase() ?? '?'}
                    </div>
                    <div className="overflow-hidden">
                        <p className="text-white text-xs font-medium truncate">{user?.name ?? 'Unknown'}</p>
                        <p className="text-gray-400 text-xs truncate capitalize">{user?.role?.replace('_', ' ')}</p>
                    </div>
                </div>
                <button
                    onClick={handleLogout}
                    className="w-full text-left text-xs text-gray-400 hover:text-red-400 transition-colors"
                >
                    Sign out →
                </button>
            </div>
        </aside>
    )
}
