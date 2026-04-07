import { useQuery } from '@tanstack/react-query'
import MemoryManagerPanel from '../components/memory/MemoryManagerPanel'
import Header from '../components/layout/Header'
import axios from 'axios'
import { useAuthStore } from '../store/authStore'

export default function MemoryManagerPage() {
    const { token } = useAuthStore()
    const { data: pending = [] } = useQuery({
        queryKey: ['memories', 'pending_approval'],
        queryFn: () =>
            axios.get('/api/memories?approval_status=pending_approval', { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data),
        enabled: !!token,
    })

    return (
        <div className="flex flex-col h-screen">
            <Header />
            <div className="px-6 py-3 bg-white border-b border-gray-200">
                <h1 className="text-base font-bold text-gray-900">
                    Memory Manager
                    {pending.length > 0 && (
                        <span className="ml-2 bg-amber-500 text-white text-xs font-medium px-2 py-0.5 rounded-full">
                            {pending.length} pending
                        </span>
                    )}
                </h1>
            </div>
            <div className="flex-1 overflow-hidden">
                <MemoryManagerPanel />
            </div>
        </div>
    )
}
