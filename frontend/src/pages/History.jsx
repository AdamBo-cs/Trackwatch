import HistoryList from '../components/history/HistoryList';
import FocusDashboard from '../components/history/FocusDashboard';

export default function History() {
  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-6">
        <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#D4AF6A]">
          Journal d'entraînement
        </p>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F1F3F7] mt-1">
          History
        </h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-4 flex flex-col lg:max-h-[calc(100vh-140px)] overflow-hidden">
          <div className="overflow-y-auto pr-1 pb-6">
            <HistoryList />
          </div>
        </div>

        <div className="lg:col-span-8 lg:sticky lg:top-20">
          <FocusDashboard />
        </div>
      </div>
    </div>
  );
}
