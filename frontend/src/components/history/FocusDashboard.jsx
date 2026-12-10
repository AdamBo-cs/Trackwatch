import { useState, useEffect } from 'react';
import { useWorkout } from '../../context/WorkoutContext';
import VelocityChart from '../charts/VelocityChart';
import { Activity, Target, Clock, Zap } from 'lucide-react';

export default function FocusDashboard() {
  const { selectedSet } = useWorkout();
  const [chartData, setChartData] = useState([]);
  const [loadingChart, setLoadingChart] = useState(false);

  useEffect(() => {
    if (selectedSet && selectedSet.jsonDataPath) {
      setLoadingChart(true);
      fetch(`http://localhost:8000/api/workouts/chart/${selectedSet.jsonDataPath}`)
        .then(res => res.json())
        .then(data => {
          setChartData(data);
          setLoadingChart(false);
        })
        .catch(err => {
          console.error("Erreur lors de la récupération des données graphiques", err);
          setLoadingChart(false);
        });
    } else {
      setChartData([]);
    }
  }, [selectedSet]);

  if (!selectedSet) {
    return (
      <div className="flex flex-col items-center justify-center h-full bg-white dark:bg-gray-800 rounded-2xl border border-dashed border-gray-300 dark:border-gray-700 p-8 text-center min-h-[400px]">
        <Activity className="w-16 h-16 text-gray-300 dark:text-gray-600 mb-4" />
        <h3 className="text-xl font-medium text-gray-900 dark:text-gray-100 mb-2">Aucune série sélectionnée</h3>
        <p className="text-gray-500 dark:text-gray-400">
          Cliquez sur une série dans l'historique pour analyser sa cinématique (Focus State).
        </p>
      </div>
    );
  }

  const KPI = ({ title, value, icon: Icon, colorClass }) => (
    <div className="bg-gray-50 dark:bg-gray-700/50 p-4 rounded-xl border border-gray-100 dark:border-gray-700">
      <div className="flex items-center gap-2 mb-2">
        <Icon className={`w-4 h-4 ${colorClass}`} />
        <span className="text-sm text-gray-500 dark:text-gray-400 font-medium">{title}</span>
      </div>
      <div className="text-2xl font-black text-gray-900 dark:text-white">{value}</div>
    </div>
  );

  return (
    <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-sm border border-gray-100 dark:border-gray-700 flex flex-col gap-6">
      <div className="flex items-center justify-between border-b border-gray-100 dark:border-gray-700 pb-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Analyse de la Série {selectedSet.setNumber}</h2>
          <p className="text-indigo-500 font-medium">{selectedSet.weight} kg × {selectedSet.reps} reps</p>
        </div>
        <div className="bg-indigo-50 dark:bg-indigo-900/30 text-indigo-600 dark:text-indigo-400 px-3 py-1 rounded-full text-sm font-semibold">
          Focus State Actif
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <KPI title="Vitesse Moy." value={`${selectedSet.avgVelocityConcentric} m/s`} icon={Activity} colorClass="text-green-500" />
        <KPI title="Vitesse Max." value={`${selectedSet.peakVelocity} m/s`} icon={Zap} colorClass="text-yellow-500" />
        <KPI title="Amplitude" value={`${selectedSet.avgAmplitude} cm`} icon={Target} colorClass="text-blue-500" />
        <KPI title="Instabilité PC3" value={selectedSet.stabilityVariancePc3} icon={Activity} colorClass="text-red-500" />
      </div>

      <div className="mt-4">
        <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-1">Cinématique Concentrique</h3>
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-4">Profil de vitesse issu de l'algorithme ZPUT (50Hz)</p>
        {loadingChart ? (
          <div className="h-64 flex items-center justify-center text-gray-500">Chargement de la courbe...</div>
        ) : (
          <VelocityChart data={chartData} />
        )}
      </div>

    </div>
  );
}
