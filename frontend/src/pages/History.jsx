import HistoryList from '../components/history/HistoryList';
import FocusDashboard from '../components/history/FocusDashboard';

export default function History() {
  return (
    <div className="p-4 md:p-8 max-w-7xl mx-auto">
      
      <div className="mb-8">
        <h1 className="text-3xl font-black text-gray-900 dark:text-white tracking-tight">Historique & Analyse</h1>
        <p className="text-gray-500 dark:text-gray-400 mt-2 text-lg">
          Explorez vos séances passées. Cliquez sur une série pour activer le <span className="font-semibold text-indigo-500">Focus State</span>.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Liste des séances et séries */}
        <div className="lg:col-span-5 flex flex-col h-[calc(100vh-200px)] overflow-hidden">
          <div className="overflow-y-auto pr-2 pb-8 custom-scrollbar">
            <HistoryList />
          </div>
        </div>

        {/* Panneau d'analyse de la série sélectionnée */}
        <div className="lg:col-span-7 sticky top-8">
          <FocusDashboard />
        </div>
      </div>
    </div>
  );
}
