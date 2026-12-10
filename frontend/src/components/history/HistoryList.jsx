import { useState, useEffect } from 'react';
import { useWorkout } from '../../context/WorkoutContext';
import { Dumbbell, Activity, Calendar } from 'lucide-react';

export default function HistoryList() {
  const { selectedSet, setSelectedSet } = useWorkout();
  const [workouts, setWorkouts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch('http://localhost:8000/api/workouts')
      .then(res => res.json())
      .then(data => {
        setWorkouts(data);
        setLoading(false);
      })
      .catch(err => {
        console.error("Erreur lors de la récupération des séances", err);
        setLoading(false);
      });
  }, []);

  if (loading) {
    return <div className="text-center p-8 text-gray-500">Chargement des séances...</div>;
  }

  if (workouts.length === 0) {
    return (
      <div className="text-center p-8 text-gray-500">
        Aucune séance trouvée. Synchronisez votre montre !
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      {workouts.map((workout) => (
        <div key={workout.id} className="bg-white dark:bg-gray-800 rounded-2xl p-5 shadow-sm border border-gray-100 dark:border-gray-700">
          <div className="flex items-center justify-between mb-4 pb-4 border-b border-gray-100 dark:border-gray-700">
            <div>
              <h3 className="text-lg font-bold text-gray-900 dark:text-white flex items-center gap-2">
                <Dumbbell className="w-5 h-5 text-indigo-500" />
                {workout.exercise}
              </h3>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                {workout.workoutName} - {workout.muscleGroup}
              </p>
            </div>
            <div className="text-right">
              <span className="text-xs font-medium bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300 px-2 py-1 rounded-md flex items-center gap-1">
                <Calendar className="w-3 h-3" />
                {new Date(workout.date).toLocaleDateString()}
              </span>
            </div>
          </div>

          <div className="flex flex-col gap-3">
            {workout.sets.map((set) => {
              const isSelected = selectedSet?.id === set.id;
              
              return (
                <div
                  key={set.id}
                  onClick={() => setSelectedSet(set)}
                  className={`cursor-pointer rounded-xl p-4 transition-all duration-200 border-2 ${
                    isSelected 
                      ? 'border-indigo-500 bg-indigo-50 dark:bg-indigo-900/20 shadow-md transform scale-[1.02]' 
                      : 'border-transparent bg-gray-50 dark:bg-gray-700/50 hover:bg-gray-100 dark:hover:bg-gray-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-4">
                      <div className={`w-8 h-8 rounded-full flex items-center justify-center font-bold text-sm ${
                        isSelected ? 'bg-indigo-500 text-white' : 'bg-gray-200 dark:bg-gray-600 text-gray-700 dark:text-gray-300'
                      }`}>
                        {set.setNumber}
                      </div>
                      <div>
                        <span className="font-bold text-gray-900 dark:text-white text-lg">
                          {set.weight} kg
                        </span>
                        <span className="text-gray-500 dark:text-gray-400 ml-2">
                          x {set.reps} reps
                        </span>
                      </div>
                    </div>
                    
                    <div className="flex flex-col items-end">
                      <span className="text-sm font-semibold flex items-center gap-1 text-gray-700 dark:text-gray-300">
                        <Activity className="w-4 h-4 text-green-500" />
                        {set.avgVelocityConcentric} m/s
                      </span>
                      <span className="text-xs text-gray-400">Vitesse moy.</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
