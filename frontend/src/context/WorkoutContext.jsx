import { createContext, useContext, useState } from 'react';

const WorkoutContext = createContext();

export function WorkoutProvider({ children }) {
  // Série sélectionnée pour le panneau d'analyse (Focus State)
  const [selectedSet, setSelectedSet] = useState(null);

  return (
    <WorkoutContext.Provider value={{ selectedSet, setSelectedSet }}>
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
