import { NavLink, Outlet } from 'react-router-dom';

const NAV_ITEMS = [
  { to: '/', label: 'Training', end: true },
  { to: '/history', label: 'History', end: false },
  { to: '/coach', label: 'AI Coach', end: false },
  { to: '/labo', label: 'Le Labo', end: false },
  { to: '/profile', label: 'Profile', end: false },
];

export default function MainLayout() {
  return (
    <div className="min-h-screen flex flex-col bg-[#0B111E] text-[#F1F3F7]">
      <header className="sticky top-0 z-30 bg-[#0B111E]/95 backdrop-blur border-b border-[#1E2A42]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 shrink-0">
            <img
              src="/logo.png"
              alt="TrackWatch"
              className="h-7 w-7 object-cover rounded border border-[#D4AF6A]/40"
            />
            <span className="text-sm font-semibold tracking-[0.18em] uppercase text-[#E4C584]">
              TrackWatch
            </span>
          </div>

          <nav className="flex items-center gap-1 sm:gap-7 overflow-x-auto">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `relative py-4 px-2 sm:px-0 text-xs sm:text-[13px] font-medium whitespace-nowrap transition-colors ${
                    isActive
                      ? 'text-[#E4C584]'
                      : 'text-[#8B97AD] hover:text-[#F1F3F7]'
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    {item.label}
                    {isActive && (
                      <span className="absolute bottom-0 left-0 right-0 h-[2px] bg-[#D4AF6A]" />
                    )}
                  </>
                )}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>
    </div>
  );
}
