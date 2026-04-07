import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import axios from 'axios'
import { useAuthStore } from '../../store/authStore'
import MemoryCard from './MemoryCard'
import RBACscopeModal from './RBACscopeModal'
import AuditTrailDrawer from './AuditTrailDrawer'
import EditMemoryModal from './EditMemoryModal'
import toast from 'react-hot-toast'

const TABS = [
    { key: '', label: 'All' },
    { key: 'pending_approval', label: 'Pending' },
    { key: 'approved', label: 'Approved' },
    { key: 'auto_saved', label: 'Auto-Saved' },
    { key: 'rejected', label: 'Rejected' },
]

export default function MemoryManagerPanel() {
    const [activeTab, setActiveTab] = useState('')
    const [approveTarget, setApproveTarget] = useState(null)
    const [auditTarget, setAuditTarget] = useState(null)
    const [editTarget, setEditTarget] = useState(null)
    const { token, user } = useAuthStore()
    const qc = useQueryClient()

    const fetchUrl = activeTab
        ? `/api/memories?approval_status=${activeTab}`
        : `/api/memories`

    const { data: memories = [], isLoading } = useQuery({
        queryKey: ['memories', activeTab],
        queryFn: () =>
            axios.get(fetchUrl, { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data),
    })

    const refresh = () => qc.invalidateQueries(['memories'])

    const handleReject = async (m) => {
        await axios.patch(`/api/memories/${m.id}/reject`, {}, { headers: { Authorization: `Bearer ${token}` } })
        toast.success('Memory rejected')
        refresh()
    }

    const handleDelete = async (m) => {
        await axios.delete(`/api/memories/${m.id}`, { headers: { Authorization: `Bearer ${token}` } })
        toast.success('Memory deleted')
        refresh()
    }

    return (
        <div className="h-full flex flex-col">
            <div className="flex gap-1 px-6 pt-4 border-b border-gray-200 bg-white">
                {TABS.map((t) => (
                    <button
                        key={t.key}
                        onClick={() => setActiveTab(t.key)}
                        className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${activeTab === t.key
                                ? 'border-indigo-600 text-indigo-700'
                                : 'border-transparent text-gray-500 hover:text-gray-800'
                            }`}
                    >
                        {t.label}
                        {t.key === 'pending_approval' && memories.length > 0 && activeTab !== t.key && (
                            <span className="ml-1 bg-amber-500 text-white text-[10px] px-1.5 py-0.5 rounded-full">
                                {memories.filter((m) => m.approval_status === 'pending_approval').length || ''}
                            </span>
                        )}
                    </button>
                ))}
            </div>

            <div className="flex-1 overflow-y-auto p-6">
                {isLoading && <p className="text-sm text-gray-400">Loading memories…</p>}
                {!isLoading && memories.length === 0 && (
                    <p className="text-sm text-gray-400 text-center py-12">No memories found.</p>
                )}
                <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                    {memories.map((m) => (
                        <MemoryCard
                            key={m.id}
                            memory={m}
                            userRole={user?.role}
                            onApprove={setApproveTarget}
                            onReject={handleReject}
                            onEdit={setEditTarget}
                            onDelete={handleDelete}
                            onViewAudit={setAuditTarget}
                        />
                    ))}
                </div>
            </div>

            {approveTarget && (
                <RBACscopeModal
                    memory={approveTarget}
                    onClose={() => setApproveTarget(null)}
                    onApproved={() => { refresh(); toast.success('Memory approved') }}
                />
            )}
            {auditTarget && <AuditTrailDrawer memory={auditTarget} onClose={() => setAuditTarget(null)} />}
            {editTarget && (
                <EditMemoryModal
                    memory={editTarget}
                    onClose={() => setEditTarget(null)}
                    onSaved={() => { refresh(); toast.success('Memory updated') }}
                />
            )}
        </div>
    )
}
