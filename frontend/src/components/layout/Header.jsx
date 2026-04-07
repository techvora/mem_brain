import { useQuery } from '@tanstack/react-query'
import axios from 'axios'
import { Link } from 'react-router-dom'
import { useAuthStore } from '../../store/authStore'

export default function Header() {
    const { user, token } = useAuthStore()
    const isExecutive = user?.role === 'executive'

    const { data: pending = [] } = useQuery({
        queryKey: ['memories-pending'],
        queryFn: () =>
            axios.get('/api/memories/pending', { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data),
        enabled: !!token && isExecutive,
        refetchInterval: 30000,
    })

    const ROLE_BADGE = {
        executive: 'bg-indigo-600',
        chief_of_staff: 'bg-blue-600',
        assistant: 'bg-cyan-600',
        guest: 'bg-gray-500',
    }

    return (
        <header className="h-12 border-b border-gray-200 flex items-center justify-end px-6 gap-4 bg-white">
            {isExecutive && pending.length > 0 && (
                <Link to="/executive/memories" className="relative">
                    <span className="text-lg">🔔</span>
                    <span className="absolute -top-1 -right-1 bg-amber-500 text-white text-[10px] font-bold w-4 h-4 flex items-center justify-center rounded-full">
                        {pending.length}
                    </span>
                </Link>
            )}
            <div className="flex items-center gap-2">
                <span className={`text-xs text-white px-2 py-0.5 rounded-full ${ROLE_BADGE[user?.role] ?? 'bg-gray-500'}`}>
                    {user?.role?.replace('_', ' ')}
                </span>
                <span className="text-sm text-gray-700 font-medium">{user?.name}</span>
            </div>
        </header>
    )
}
