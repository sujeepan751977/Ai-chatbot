import { Circle, Trash2, Trophy, Clock, AlertTriangle } from 'lucide-react';
import { completeTask, deleteTask } from '../api';

const TaskSummary = ({ tasks, profile, onUpdate, insights = {} }) => {
    const pendingTasks = tasks.filter(t => t.status === 'pending');
    const completedTasks = tasks.filter(t => t.status === 'completed');
    const sortedPendingTasks = [...pendingTasks].sort((a, b) => {
        const priorityRank = { high: 0, medium: 1, low: 2 };
        const aPriority = priorityRank[(a.priority || 'medium').toLowerCase()] ?? 1;
        const bPriority = priorityRank[(b.priority || 'medium').toLowerCase()] ?? 1;
        if (aPriority !== bPriority) return aPriority - bPriority;
        return (a.createdAt || '').localeCompare(b.createdAt || '');
    });

    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const dueSoonTasks = [...pendingTasks]
        .filter((task) => {
            if (!task.dueDate) return false;
            const dueDate = new Date(task.dueDate);
            return dueDate >= today && dueDate <= new Date(today.getTime() + 2 * 24 * 60 * 60 * 1000);
        })
        .sort((a, b) => (a.dueAt || a.dueDate || '').localeCompare(b.dueAt || b.dueDate || ''));

    const overdueCount = pendingTasks.filter((task) => {
        if (!task.dueDate) return false;
        return new Date(task.dueDate) < new Date(new Date().toDateString());
    }).length;
    const completedTasksCount = profile.completedTasks || completedTasks.length;
    const totalTrackedTasks = completedTasksCount + pendingTasks.length;
    const progressPercentage = totalTrackedTasks > 0 ? Math.round((completedTasksCount / totalTrackedTasks) * 100) : 0;

    const dispatchPrompt = (prompt) => {
        window.dispatchEvent(new CustomEvent('chat-quick-message', { detail: prompt }));
    };

    const formatDueAt = (task) => {
        if (task.dueAt) {
            const parsed = new Date(task.dueAt);
            if (!Number.isNaN(parsed.getTime())) {
                return parsed.toLocaleString([], {
                    weekday: 'short',
                    month: 'short',
                    day: 'numeric',
                    hour: 'numeric',
                    minute: '2-digit',
                });
            }
            return task.dueAt;
        }
        if (task.deadline) return task.deadline;
        if (task.dueDate) return task.dueDate;
        return 'No due time';
    };

    const handleComplete = async (id) => {
        await completeTask(id);
        onUpdate();
    };

    const handleDelete = async (id) => {
        await deleteTask(id);
        onUpdate();
    };

    const productivityScore = insights.productivityScore ?? 0;
    const streakDays = insights.streakDays ?? 0;

    return (
        <div className="w-full space-y-6">
            <div className="space-y-4 rounded-[1.75rem] border border-slate-200/70 bg-slate-950 p-5 text-white shadow-[0_18px_60px_rgba(15,23,42,0.18)]">
                <div className="flex items-center justify-between">
                    <div>
                        <p className="text-[11px] uppercase tracking-[0.35em] text-slate-400">Productivity overview</p>
                        <h3 className="mt-1 text-2xl font-black text-white">{progressPercentage}% on track</h3>
                    </div>
                    <div className="text-right">
                        <p className="text-[11px] uppercase tracking-[0.3em] text-slate-400">Tasks</p>
                        <p className="text-xl font-black text-white">{completedTasksCount}/{totalTrackedTasks || 1}</p>
                    </div>
                </div>
                <div className="h-3 overflow-hidden rounded-full bg-white/10">
                    <div
                        className="h-full rounded-full bg-linear-to-r from-indigo-500 via-sky-500 to-emerald-500 transition-all"
                        style={{ width: `${progressPercentage}%` }}
                    />
                </div>
                <div className="grid grid-cols-3 gap-3 text-center">
                    <div className="rounded-2xl bg-white/8 p-3 ring-1 ring-white/10">
                        <p className="text-2xl font-black text-white">{productivityScore}%</p>
                        <p className="text-[10px] font-bold uppercase tracking-[0.25em] text-indigo-200">Score</p>
                    </div>
                    <div className="rounded-2xl bg-white/8 p-3 ring-1 ring-white/10">
                        <p className="text-2xl font-black text-white">{streakDays}d</p>
                        <p className="text-[10px] font-bold uppercase tracking-[0.25em] text-cyan-200">Streak</p>
                    </div>
                    <div className="rounded-2xl bg-white/8 p-3 ring-1 ring-white/10">
                        <p className="text-2xl font-black text-white">{dueSoonTasks.length}</p>
                        <p className="text-[10px] font-bold uppercase tracking-[0.25em] text-emerald-200">Due Soon</p>
                    </div>
                </div>
                <div>
                    <div className="mb-2 flex items-center justify-between">
                        <h4 className="text-sm font-bold text-white">Upcoming deadlines</h4>
                        <span className="text-[10px] uppercase tracking-[0.3em] text-slate-400">Next 48h</span>
                    </div>
                    {dueSoonTasks.length === 0 ? (
                        <p className="text-sm italic text-slate-400">No immediate deadlines. Use the time for deep work.</p>
                    ) : (
                        <div className="space-y-2">
                            {dueSoonTasks.slice(0, 3).map((task) => (
                                <div key={task.id} className="flex items-center justify-between rounded-2xl bg-white/8 px-3 py-2.5 ring-1 ring-white/10">
                                    <div>
                                        <p className="text-sm font-medium text-white">{task.title}</p>
                                        <p className="text-[10px] font-bold uppercase tracking-[0.25em] text-amber-200">due {formatDueAt(task)}</p>
                                    </div>
                                    <span className={`text-[10px] px-2 py-0.5 rounded-full uppercase font-bold ${
                                        (task.priority || 'medium') === 'high'
                                            ? 'bg-rose-500/20 text-rose-100'
                                            : (task.priority || 'medium') === 'low'
                                                ? 'bg-emerald-500/20 text-emerald-100'
                                                : 'bg-amber-500/20 text-amber-100'
                                    }`}>
                                        {(task.priority || 'medium')}
                                    </span>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
                <div className="flex flex-wrap gap-2">
                    <button onClick={() => dispatchPrompt('Add todo: Plan next sprint demo tomorrow high priority')} className="rounded-2xl bg-white px-3 py-2 text-sm font-semibold text-slate-900 transition-all hover:-translate-y-0.5 hover:bg-slate-100">
                        Add Task
                    </button>
                    <button onClick={() => dispatchPrompt('Start focus mode for 25 minutes')} className="rounded-2xl bg-indigo-500 px-3 py-2 text-sm font-semibold text-white transition-all hover:-translate-y-0.5 hover:bg-indigo-600">
                        Focus Mode
                    </button>
                    <button onClick={() => dispatchPrompt('Daily report')} className="rounded-2xl border border-white/10 bg-white/5 px-3 py-2 text-sm font-semibold text-white transition-all hover:-translate-y-0.5 hover:bg-white/10">
                        Daily Report
                    </button>
                    <button onClick={() => dispatchPrompt('Deadline risk')} className="rounded-2xl border border-rose-400/20 bg-rose-500/10 px-3 py-2 text-sm font-semibold text-rose-100 transition-all hover:-translate-y-0.5 hover:bg-rose-500/20">
                        Deadline Risk
                    </button>
                </div>
            </div>

            {/* Stats Card */}
            <div className="grid grid-cols-3 gap-4 rounded-[1.75rem] border border-slate-200/70 bg-white/85 p-5 shadow-[0_16px_60px_rgba(15,23,42,0.08)] backdrop-blur-xl">
                <div className="flex flex-col items-center rounded-2xl bg-linear-to-br from-indigo-50 to-indigo-100 p-4">
                    <Trophy className="mb-1 text-indigo-600" size={24} />
                    <span className="text-2xl font-black text-slate-900">{completedTasksCount}</span>
                    <span className="text-[11px] font-bold uppercase tracking-[0.25em] text-indigo-600">Completed</span>
                </div>
                <div className="flex flex-col items-center rounded-2xl bg-linear-to-br from-amber-50 to-amber-100 p-4">
                    <Clock className="mb-1 text-amber-600" size={24} />
                    <span className="text-2xl font-black text-slate-900">{pendingTasks.length}</span>
                    <span className="text-[11px] font-bold uppercase tracking-[0.25em] text-amber-700">Pending</span>
                </div>
                <div className="flex flex-col items-center rounded-2xl bg-linear-to-br from-rose-50 to-rose-100 p-4">
                    <AlertTriangle className="mb-1 text-rose-600" size={24} />
                    <span className="text-2xl font-black text-slate-900">{overdueCount}</span>
                    <span className="text-[11px] font-bold uppercase tracking-[0.25em] text-rose-700">Overdue</span>
                </div>
            </div>

            {/* Task List */}
            <div className="overflow-hidden rounded-[1.75rem] border border-slate-200/70 bg-white/85 shadow-[0_16px_60px_rgba(15,23,42,0.08)] backdrop-blur-xl">
                <div className="flex items-center justify-between border-b border-slate-200/70 bg-slate-50/80 p-4">
                    <h3 className="font-black tracking-tight text-slate-900">Your To-Do List</h3>
                    <span className="rounded-full bg-slate-900 px-2.5 py-1 text-[11px] font-bold uppercase tracking-[0.2em] text-white">{pendingTasks.length} left</span>
                </div>
                <div className="max-h-100 overflow-y-auto p-2">
                    {pendingTasks.length === 0 ? (
                        <div className="p-8 text-center text-sm italic text-slate-400">
                            No pending tasks. Add one in the chat!
                        </div>
                    ) : (
                        sortedPendingTasks.map(task => (
                            <div key={task.id} className="group flex items-center justify-between rounded-2xl p-3 transition-all hover:bg-slate-50">
                                <div className="flex items-center gap-3">
                                    <button 
                                        onClick={() => handleComplete(task.id)}
                                        className="text-slate-300 transition-colors hover:text-indigo-600"
                                    >
                                        <Circle size={20} />
                                    </button>
                                    <div>
                                        <p className="text-sm font-semibold text-slate-800">{task.title}</p>
                                        <div className="flex items-center gap-2 mt-1">
                                            <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.25em] ${
                                                (task.priority || 'medium') === 'high'
                                                    ? 'bg-rose-100 text-rose-700'
                                                    : (task.priority || 'medium') === 'low'
                                                        ? 'bg-emerald-100 text-emerald-700'
                                                        : 'bg-amber-100 text-amber-700'
                                            }`}>
                                                {(task.priority || 'medium')}
                                            </span>
                                            {(task.dueAt || task.deadline || task.dueDate) && <p className="text-[10px] font-bold uppercase tracking-[0.25em] text-amber-600">due {formatDueAt(task)}</p>}
                                        </div>
                                    </div>
                                </div>
                                <button 
                                    onClick={() => handleDelete(task.id)}
                                    className="text-slate-300 opacity-0 transition-all group-hover:opacity-100 hover:text-red-500"
                                >
                                    <Trash2 size={16} />
                                </button>
                            </div>
                        ))
                    )}
                </div>
            </div>
        </div>
    );
};

export default TaskSummary;
