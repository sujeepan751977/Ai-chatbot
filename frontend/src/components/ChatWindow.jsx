import { useState, useEffect, useRef, useCallback } from 'react';
import { Send, User, Bot, Loader2, Sparkles, MessageSquareText, Mic } from 'lucide-react';
import { chatWithBot } from '../api';

const ChatWindow = ({ onTaskUpdate }) => {
    const [messages, setMessages] = useState([
        { id: 1, text: "Hello! I'm your Smart Productivity Coach. How can I help you today?", sender: 'bot' }
    ]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const messagesEndRef = useRef(null);
    const messageIdRef = useRef(2);
    const quickPrompts = [
        'Show my todo list',
        'Daily report',
        'Weekly report',
        'Start focus mode for 25 minutes',
        'I have 30 minutes',
        'Should I study or work on project?',
        'Break down build website'
    ];

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    useEffect(scrollToBottom, [messages]);

    const submitMessage = useCallback(async (messageText) => {
        if (!messageText.trim() || isLoading) return;

        const userMsg = { id: messageIdRef.current++, text: messageText, sender: 'user' };
        setMessages(prev => [...prev, userMsg]);
        setInput('');
        setIsLoading(true);

        try {
            const data = await chatWithBot(messageText);
            const botMsg = { 
                id: messageIdRef.current++, 
                text: data.reply, 
                sender: 'bot',
                intent: data.intent 
            };
            setMessages(prev => [...prev, botMsg]);
            
            // Refresh task summary when task state might have changed.
            if (['add_task', 'view_tasks', 'complete_task', 'delete_task'].includes(data.intent)) {
                onTaskUpdate();
            }
        } catch (error) {
            console.error('Chat error:', error);
            setMessages(prev => [...prev, { 
                id: messageIdRef.current++, 
                text: "Sorry, I'm having trouble connecting to my brain right now.", 
                sender: 'bot' 
            }]);
        } finally {
            setIsLoading(false);
        }
    }, [isLoading, onTaskUpdate]);

    useEffect(() => {
        const handleQuickPrompt = (event) => {
            if (typeof event.detail === 'string') {
                submitMessage(event.detail);
            }
        };

        window.addEventListener('chat-quick-message', handleQuickPrompt);
        return () => window.removeEventListener('chat-quick-message', handleQuickPrompt);
    }, [submitMessage]);

    const handleSend = async (e) => {
        e.preventDefault();
        await submitMessage(input);
    };

    return (
        <div
            className="flex h-[72vh] w-full flex-col overflow-hidden rounded-4xl border border-white/70 bg-white/70 shadow-[0_18px_70px_rgba(15,23,42,0.12)] backdrop-blur-xl"
            style={{ minHeight: '620px' }}
        >
            {/* Header */}
            <div className="flex items-center justify-between border-b border-white/70 bg-slate-950 px-4 py-4 text-white md:px-5">
                <div className="flex items-center gap-3">
                    <div
                        className="rounded-2xl p-2.5 shadow-lg shadow-indigo-500/20"
                        style={{ backgroundImage: 'linear-gradient(135deg, #6366f1 0%, #0ea5e9 55%, #22d3ee 100%)' }}
                    >
                        <Bot size={22} />
                    </div>
                    <div>
                        <div className="flex items-center gap-2">
                            <h2 className="text-base font-black tracking-tight">Productivity Coach</h2>
                            <span className="rounded-full bg-emerald-400/15 px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.25em] text-emerald-300">
                                Live
                            </span>
                        </div>
                        <p className="text-xs text-slate-400">Your personal planning assistant</p>
                    </div>
                </div>
                <div className="hidden items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-slate-300 md:flex">
                    <Sparkles size={14} className="text-cyan-300" />
                    Smart replies enabled
                </div>
            </div>

            {/* Messages */}
            <div
                className="flex-1 overflow-y-auto p-4 md:p-5"
                style={{ backgroundImage: 'radial-gradient(circle_at_top, rgba(255,255,255,0.9), rgba(248,250,252,0.92))' }}
            >
                <div className="mb-4 flex flex-wrap gap-2">
                    {quickPrompts.map((prompt) => (
                        <button
                            key={prompt}
                            type="button"
                            disabled={isLoading}
                            onClick={() => submitMessage(prompt)}
                            className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/90 px-3 py-2 text-xs font-medium text-slate-600 shadow-sm transition-all hover:-translate-y-0.5 hover:border-indigo-300 hover:text-indigo-700 hover:shadow-md disabled:opacity-50"
                        >
                            <MessageSquareText size={12} />
                            {prompt}
                        </button>
                    ))}
                </div>
                {messages.map((msg) => (
                    <div key={msg.id} className={`mb-4 flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
                        <div className={`flex max-w-[86%] gap-3 ${msg.sender === 'user' ? 'flex-row-reverse' : ''}`}>
                            <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl ${msg.sender === 'user' ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-500/20' : 'border border-slate-200 bg-white text-slate-600 shadow-sm'}`}>
                                {msg.sender === 'user' ? <User size={16} /> : <Bot size={16} />}
                            </div>
                            <div
                                className={`relative overflow-hidden rounded-3xl px-4 py-3 text-sm leading-6 shadow-sm ${
                                    msg.sender === 'user' 
                                    ? 'rounded-tr-md text-white'
                                    : 'border border-slate-200 bg-white/95 text-slate-700 rounded-tl-md'
                                }`}
                                style={msg.sender === 'user' ? { backgroundImage: 'linear-gradient(135deg, #4f46e5 0%, #0284c7 100%)' } : undefined}
                            >
                                {msg.text.split('\n').map((line, i) => <p key={i}>{line}</p>)}
                            </div>
                        </div>
                    </div>
                ))}
                {isLoading && (
                    <div className="mb-4 flex justify-start">
                        <div className="flex items-center gap-2 rounded-3xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
                            <Loader2 size={16} className="animate-spin text-indigo-600" />
                            <span className="text-xs font-medium text-slate-500">Thinking...</span>
                        </div>
                    </div>
                )}
                <div ref={messagesEndRef} />
            </div>

            {/* Input */}
            <form onSubmit={handleSend} className="border-t border-white/70 bg-white/90 p-4 backdrop-blur-xl">
                <div className="flex items-end gap-3 rounded-[1.25rem] border border-slate-200 bg-slate-50/90 p-3 shadow-sm">
                    <div className="hidden h-10 w-10 items-center justify-center rounded-2xl bg-white text-slate-500 shadow-sm md:flex">
                        <Mic size={16} />
                    </div>
                    <input
                        type="text"
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        placeholder="Ask me to plan, prioritize, report, or focus..."
                        className="min-h-12 flex-1 bg-transparent text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none"
                    />
                    <button 
                        type="submit" 
                        disabled={isLoading || !input.trim()}
                        className="inline-flex h-12 items-center gap-2 rounded-2xl bg-slate-950 px-4 text-sm font-semibold text-white shadow-lg shadow-slate-950/15 transition-all hover:-translate-y-0.5 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        <Send size={18} />
                        Send
                    </button>
                </div>
            </form>
        </div>
    );
};

export default ChatWindow;
