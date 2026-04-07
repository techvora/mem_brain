import MemoryCitation from './MemoryCitation'

export default function MessageBubble({ message }) {
    const isUser = message.role === 'user'
    return (
        <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
            <div className={`max-w-[75%] ${isUser ? 'order-2' : 'order-1'}`}>
                <div
                    className={`px-4 py-3 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap ${isUser
                            ? 'bg-indigo-600 text-white rounded-tr-sm'
                            : 'bg-white border border-gray-200 text-gray-800 rounded-tl-sm shadow-sm'
                        }`}
                >
                    {message.content}
                </div>
                {!isUser && <MemoryCitation retrieved={message.retrieved ?? []} />}
            </div>
        </div>
    )
}
