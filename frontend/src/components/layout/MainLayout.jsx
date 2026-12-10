import { NavLink, Outlet } from 'react-router-dom';
import { Activity, History, MessageSquare, TestTube, User } from 'lucide-react';

export default function MainLayout() {
  const navItems = [
    { to: '/', label: 'Training', icon: Activity },
    { to: '/history', label: 'History', icon: History },
    { to: '/coach', label: 'AI Coach', icon: MessageSquare },
    { to: '/labo', label: 'Le Labo', icon: TestTube },
    { to: '/profile', label: 'Profile', icon: User },
  ];

  return (
    <div className="flex h-screen bg-gray-50 dark:bg-gray-900 text-gray-900 dark:text-gray-100">
      {/* Sidebar Navigation */}
      <nav className="w-20 md:w-64 bg-white dark:bg-gray-800 border-r border-gray-200 dark:border-gray-700 flex flex-col justify-between">
        <div>
          <div className="p-4 md:p-6 flex items-center justify-center md:justify-start">
            <span className="font-black text-xl tracking-tighter text-indigo-600 dark:text-indigo-400 hidden md:block">
              TRACKWATCH
            </span>
            <Activity className="w-8 h-8 text-indigo-600 dark:text-indigo-400 md:hidden" />
          </div>
          
          <div className="mt-8 flex flex-col gap-2 px-3">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-3 p-3 rounded-xl transition-all duration-200 ${
                    isActive
                      ? 'bg-indigo-50 dark:bg-indigo-900/20 text-indigo-600 dark:text-indigo-400'
                      : 'text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-700 hover:text-gray-900 dark:hover:text-gray-100'
                  }`
                }
              >
                <item.icon className="w-6 h-6 shrink-0 mx-auto md:mx-0" />
                <span className="font-medium hidden md:block">{item.label}</span>
              </NavLink>
            ))}
          </div>
        </div>
      </nav>

      {/* Main Content Area */}
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  );
}
