// Génère une série temporelle synthétique à 50 Hz pour les tests de graphiques
const generateTimeSeriesData = () => {
  const data = [];
  for (let i = 0; i <= 100; i++) {
    const progress = i / 100;
    const velocity = Math.sin(progress * Math.PI) * 0.8 + (Math.random() * 0.05);
    const force = Math.sin(progress * Math.PI) * 1200 + (Math.random() * 50);

    data.push({
      time: (i * 0.02).toFixed(2),
      velocity: progress < 0.2 || progress > 0.8 ? 0 : velocity.toFixed(2),
      force: force.toFixed(0),
    });
  }
  return data;
};

export const mockHistoryData = [
  {
    id: 1,
    date: '2023-10-25T10:00:00Z',
    workoutName: 'Push Day',
    exercise: 'Bench Press',
    muscleGroup: 'Chest',
    sets: [
      {
        id: 's1',
        setNumber: 1,
        weight: 80,
        reps: 8,
        avgVelocityConcentric: 0.45,
        peakVelocity: 0.62,
        avgAmplitude: 45.2,
        stabilityVariancePc3: 0.12,
        tempoEccentric: 2.1,
        timeSeries: generateTimeSeriesData(),
      },
      {
        id: 's2',
        setNumber: 2,
        weight: 80,
        reps: 8,
        avgVelocityConcentric: 0.41,
        peakVelocity: 0.58,
        avgAmplitude: 44.8,
        stabilityVariancePc3: 0.15,
        tempoEccentric: 1.9,
        timeSeries: generateTimeSeriesData(),
      },
      {
        id: 's3',
        setNumber: 3,
        weight: 80,
        reps: 6,
        avgVelocityConcentric: 0.32,
        peakVelocity: 0.45,
        avgAmplitude: 43.1,
        stabilityVariancePc3: 0.28,
        tempoEccentric: 1.5,
        timeSeries: generateTimeSeriesData(),
      }
    ]
  },
  {
    id: 2,
    date: '2023-10-23T18:30:00Z',
    workoutName: 'Leg Day',
    exercise: 'Back Squat',
    muscleGroup: 'Legs',
    sets: [
      {
        id: 's4',
        setNumber: 1,
        weight: 100,
        reps: 5,
        avgVelocityConcentric: 0.55,
        peakVelocity: 0.72,
        avgAmplitude: 65.0,
        stabilityVariancePc3: 0.08,
        tempoEccentric: 3.0,
        timeSeries: generateTimeSeriesData(),
      },
      {
        id: 's5',
        setNumber: 2,
        weight: 110,
        reps: 3,
        avgVelocityConcentric: 0.42,
        peakVelocity: 0.60,
        avgAmplitude: 63.5,
        stabilityVariancePc3: 0.11,
        tempoEccentric: 2.8,
        timeSeries: generateTimeSeriesData(),
      }
    ]
  }
];
