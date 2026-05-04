import React, { useState, useEffect } from 'react';
import ChatWindow from './components/ChatWindow';
import TaskSummary from './components/TaskSummary';
import { getTasks, getProfile } from './api';
import { Sparkles } from 'lucide-react';

function App() {
  const [tasks, setTasks] = useState([]);
  const [profile, setProfile] = useState({ completedTasks: 0 });

  const fetchData = async () => {
    try {
      const taskData = await getTasks();
      const profileData = await getProfile();
      setTasks(taskData);
      setProfile(profileData);
    } catch (error) {
      console.error("Error fetching data:", error);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  return (
    <div className="min-h-screen bg-[#f8fafc] p-4 md:p-8 font-sans text-gray-900">
      <header className="max-w-6xl mx-auto mb-10 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="bg-indigo-600 p-2 rounded-xl text-white">
            <Sparkles size={24} />
          </div>
          <h1 className="text-2xl font-black tracking-tight text-gray-800">SMART PRODUCTIVITY COACH</h1>
        </div>
        <div className="hidden md:block text-right">
          <p className="text-sm font-bold text-indigo-600">AI ASSISTANT</p>
          <p className="text-[10px] text-gray-400 uppercase tracking-widest">Version 1.0.0</p>
        </div>
      </header>

      <main className="max-w-6xl mx-auto flex flex-col lg:flex-row gap-8 items-start justify-center">
        <ChatWindow onTaskUpdate={fetchData} />
        <TaskSummary tasks={tasks} profile={profile} onUpdate={fetchData} />
      </main>

      <footer className="max-w-6xl mx-auto mt-20 pt-8 border-t border-gray-200 text-center text-gray-400 text-xs">
        &copy; 2026 Smart Productivity Coach. Built with React, Flask & AI Logic.
      </footer>
    </div>
  );
}

export default App;
