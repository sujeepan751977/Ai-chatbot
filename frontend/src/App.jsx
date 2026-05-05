import { useState, useEffect } from 'react';
import ChatWindow from './components/ChatWindow';
import TaskSummary from './components/TaskSummary';
import { getTasks, getProfile, getInsights } from './api';
import { Sparkles, ShieldCheck, Zap, Target, TrendingUp } from 'lucide-react';

function App() {
  const [tasks, setTasks] = useState([]);
  const [profile, setProfile] = useState({ completedTasks: 0 });
  const [insights, setInsights] = useState({
    productivityScore: 0,
    dueSoonCount: 0,
    overdueCount: 0,
    streakDays: 0,
  });

  const fetchData = async () => {
    try {
      const [taskData, profileData, insightData] = await Promise.all([
        getTasks(),
        getProfile(),
        getInsights(),
      ]);
      setTasks(taskData);
      setProfile(profileData);
      setInsights(insightData);
    } catch (error) {
      console.error("Error fetching data:", error);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  return (
    <div className="min-h-screen px-4 py-5 md:px-6 lg:px-8 text-slate-900">
      <div className="mx-auto max-w-375 space-y-6">
        <header className="overflow-hidden rounded-4xl border border-white/60 bg-white/75 shadow-[0_20px_80px_rgba(15,23,42,0.08)] backdrop-blur-xl">
          <div className="relative isolate flex flex-col gap-6 px-5 py-6 md:px-8 lg:flex-row lg:items-end lg:justify-between">
            <div className="absolute inset-0 -z-10 bg-[radial-gradient(circle_at_top_left,rgba(99,102,241,0.18),transparent_35%),radial-gradient(circle_at_top_right,rgba(14,165,233,0.16),transparent_30%)]" />
            <div className="max-w-3xl space-y-4">
              <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200/70 bg-indigo-50/80 px-3 py-1 text-[11px] font-bold uppercase tracking-[0.25em] text-indigo-700">
                <ShieldCheck size={14} />
                Smart Productivity Studio
              </div>
              <div className="flex items-start gap-4">
                <div className="float-soft rounded-2xl bg-linear-to-br from-indigo-600 via-sky-600 to-cyan-500 p-3 text-white shadow-lg shadow-indigo-500/25">
                  <Sparkles size={28} />
                </div>
                <div>
                  <h1 className="text-3xl font-black tracking-tight text-slate-900 md:text-5xl">
                    Plan. Focus. Execute.
                  </h1>
                  <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600 md:text-base">
                    A modern AI productivity workspace that turns tasks, deadlines, focus sessions, and quick decisions into one clean dashboard.
                  </p>
                </div>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:min-w-105 lg:grid-cols-2">
              <div className="rounded-2xl border border-white/70 bg-slate-950 px-4 py-4 text-white shadow-xl shadow-slate-900/10">
                <div className="flex items-center justify-between text-xs uppercase tracking-[0.22em] text-slate-400">
                  <span>Productivity score</span>
                  <TrendingUp size={14} />
                </div>
                <p className="mt-2 text-3xl font-black">{insights.productivityScore || 0}%</p>
                <p className="mt-1 text-xs text-slate-400">MongoDB-powered live performance</p>
              </div>
              <div className="rounded-2xl border border-white/80 bg-white px-4 py-4 shadow-xl shadow-slate-900/5">
                <div className="flex items-center justify-between text-xs uppercase tracking-[0.22em] text-slate-400">
                  <span>Focus streak</span>
                  <Zap size={14} className="text-amber-500" />
                </div>
                <p className="mt-2 text-3xl font-black text-slate-900">{insights.streakDays || 0}d</p>
                <p className="mt-1 text-xs text-slate-500">Stay consistent and keep momentum</p>
              </div>
              <div className="rounded-2xl border border-emerald-100 bg-emerald-50 px-4 py-4 shadow-xl shadow-emerald-950/5">
                <div className="flex items-center justify-between text-xs uppercase tracking-[0.22em] text-emerald-700/70">
                  <span>Due soon</span>
                  <Target size={14} />
                </div>
                <p className="mt-2 text-3xl font-black text-emerald-950">{insights.dueSoonCount || 0}</p>
                <p className="mt-1 text-xs text-emerald-800/70">Tasks needing attention in 48h</p>
              </div>
              <div className="rounded-2xl border border-rose-100 bg-rose-50 px-4 py-4 shadow-xl shadow-rose-950/5">
                <div className="flex items-center justify-between text-xs uppercase tracking-[0.22em] text-rose-700/70">
                  <span>Overdue</span>
                  <ShieldCheck size={14} />
                </div>
                <p className="mt-2 text-3xl font-black text-rose-950">{insights.overdueCount || 0}</p>
                <p className="mt-1 text-xs text-rose-800/70">Needs immediate recovery plan</p>
              </div>
            </div>
          </div>
        </header>

        <main className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr] xl:items-start">
          <div className="rounded-4xl border border-white/70 bg-white/80 p-4 shadow-[0_16px_60px_rgba(15,23,42,0.08)] backdrop-blur-xl md:p-5">
            <ChatWindow onTaskUpdate={fetchData} />
          </div>
          <div className="rounded-4xl border border-white/70 bg-white/80 p-4 shadow-[0_16px_60px_rgba(15,23,42,0.08)] backdrop-blur-xl md:p-5 xl:sticky xl:top-6 xl:max-h-[calc(100vh-9rem)] xl:overflow-auto">
            <TaskSummary tasks={tasks} profile={profile} onUpdate={fetchData} insights={insights} />
          </div>
        </main>

        <footer className="pb-4 text-center text-[11px] uppercase tracking-[0.3em] text-slate-400">
          Smart Productivity Coach • React + Flask + MongoDB Atlas
        </footer>
      </div>
    </div>
  );
}

export default App;
