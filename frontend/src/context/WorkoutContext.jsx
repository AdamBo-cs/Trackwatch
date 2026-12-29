import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { fetchContinuousSessions, fetchWorkouts } from '../api/client';
import { groupIntoTrainingSessions } from '../utils/trainingAnalytics';

const WorkoutContext = createContext();

export function WorkoutProvider({ children }) {
  // Sélection dans History : soit un groupe d'exercice d'une séance (multi-séries), soit une série classique DB
  const [selectedExerciseGroup, setSelectedExerciseGroup] = useState(null);
  const [selectedSet, setSelectedSet] = useState(null);
  const [workouts, setWorkouts] = useState([]);
  const [continuousSessions, setContinuousSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refreshAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [wData, cData] = await Promise.all([
        fetchWorkouts().catch(() => []),
        fetchContinuousSessions().catch(() => []),
      ]);
      setWorkouts(Array.isArray(wData) ? wData : []);
      setContinuousSessions(Array.isArray(cData) ? cData : []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshAll();
  }, []);

  const trainingSessions = useMemo(
    () => groupIntoTrainingSessions(continuousSessions),
    [continuousSessions]
  );

  return (
    <WorkoutContext.Provider
      value={{
        selectedExerciseGroup,
        setSelectedExerciseGroup,
        selectedSet,
        setSelectedSet,
        workouts,
        continuousSessions,
        trainingSessions,
        loading,
        error,
        refreshAll,
      }}
    >
      {children}
    </WorkoutContext.Provider>
  );
}

export function useWorkout() {
  const context = useContext(WorkoutContext);
  if (context === undefined) {
    throw new Error('useWorkout must be used within a WorkoutProvider');
  }
  return context;
}
