import React from 'react';
import { CheckCircle2, Circle, Trash2, Trophy, Clock } from 'lucide-react';
import { completeTask, deleteTask } from '../api';

const TaskSummary = ({ tasks, profile, onUpdate }) => {
    const pendingTasks = tasks.filter(t => t.status === 'pending');
    const completedTasksCount = profile.completedTasks || 0;

    const handleComplete = async (id) => {
        await completeTask(id);
        onUpdate();
    };

    const handleDelete = async (id) => {
        await deleteTask(id);
        onUpdate();
    };

    return (
        <div className="w-full max-w-md space-y-6">
            {/* Stats Card */}
            <div className="bg-white p-6 rounded-2xl shadow-xl border border-gray-100 grid grid-cols-2 gap-4">
                <div className="flex flex-col items-center p-3 bg-indigo-50 rounded-xl">
                    <Trophy className="text-indigo-600 mb-1" size={24} />
                    <span className="text-2xl font-bold text-gray-800">{completedTasksCount}</span>
                    <span className="text-xs text-indigo-600 font-medium">Completed</span>
                </div>
                <div className="flex flex-col items-center p-3 bg-amber-50 rounded-xl">
                    <Clock className="text-amber-600 mb-1" size={24} />
                    <span className="text-2xl font-bold text-gray-800">{pendingTasks.length}</span>
                    <span className="text-xs text-amber-600 font-medium">Pending</span>
                </div>
            </div>

            {/* Task List */}
            <div className="bg-white rounded-2xl shadow-xl border border-gray-100 overflow-hidden">
                <div className="p-4 border-b bg-gray-50 flex justify-between items-center">
                    <h3 className="font-bold text-gray-800">Your Tasks</h3>
                    <span className="text-xs bg-gray-200 px-2 py-1 rounded-full text-gray-600">{pendingTasks.length} left</span>
                </div>
                <div className="max-h-[400px] overflow-y-auto p-2">
                    {pendingTasks.length === 0 ? (
                        <div className="p-8 text-center text-gray-400 text-sm italic">
                            No pending tasks. Add one in the chat!
                        </div>
                    ) : (
                        pendingTasks.map(task => (
                            <div key={task.id} className="flex items-center justify-between p-3 hover:bg-gray-50 rounded-xl transition-colors group">
                                <div className="flex items-center gap-3">
                                    <button 
                                        onClick={() => handleComplete(task.id)}
                                        className="text-gray-300 hover:text-indigo-600 transition-colors"
                                    >
                                        <Circle size={20} />
                                    </button>
                                    <div>
                                        <p className="text-sm font-medium text-gray-700">{task.title}</p>
                                        {task.deadline && <p className="text-[10px] text-amber-600 uppercase font-bold">{task.deadline}</p>}
                                    </div>
                                </div>
                                <button 
                                    onClick={() => handleDelete(task.id)}
                                    className="text-gray-300 hover:text-red-500 opacity-0 group-hover:opacity-100 transition-all"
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
