import React from 'react';
import { NavLink } from 'react-router-dom';
import { LayoutDashboard, BookOpen, Link2, Settings, ShieldCheck, Sparkles } from 'lucide-react';

export const Sidebar: React.FC = () => {
  const navItems = [
    { name: 'Dashboard', path: '/', icon: LayoutDashboard },
    { name: 'Assignments', path: '/assignments', icon: BookOpen },
    { name: 'Moodle LMS', path: '/lms-connections', icon: Link2 },
    { name: 'AI Models & Settings', path: '/settings', icon: Settings },
  ];

  return (
    <aside className="w-64 bg-white border-r border-slate-200 hidden md:flex md:flex-col justify-between py-6 px-4 shrink-0 min-h-[calc(100vh-4rem)]">
      <div className="space-y-6">
        <div>
          <p className="px-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Navigation</p>
          <nav className="mt-2 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  end={item.path === '/'}
                  className={({ isActive }) =>
                    `flex items-center px-3 py-2.5 text-sm font-medium rounded-xl transition-all duration-150 ${
                      isActive
                        ? 'bg-brand-50 text-brand-700 font-semibold shadow-sm'
                        : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                    }`
                  }
                >
                  <Icon className="w-5 h-5 mr-3 shrink-0" />
                  {item.name}
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="pt-4 border-t border-slate-200">
          <div className="bg-gradient-to-br from-indigo-50 to-brand-50 rounded-2xl p-4 border border-indigo-100">
            <div className="flex items-center space-x-2 text-indigo-700 mb-2">
              <Sparkles className="w-4 h-4" />
              <span className="text-xs font-bold uppercase tracking-wider">Independent QA</span>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed mb-3">
              Dual-agent verification is enabled. Code is evaluated in isolated sandboxes before student review.
            </p>
            <div className="flex items-center text-[11px] font-semibold text-emerald-700 bg-emerald-100/70 px-2 py-1 rounded-lg">
              <ShieldCheck className="w-3.5 h-3.5 mr-1" />
              No blind submissions
            </div>
          </div>
        </div>
      </div>

      <div className="pt-4 border-t border-slate-200">
        <div className="text-[11px] text-slate-400 text-center">
          UniMate AI Platform v1.0.0
          <br />
          Enterprise Student Edition
        </div>
      </div>
    </aside>
  );
};
