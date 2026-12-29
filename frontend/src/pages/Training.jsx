import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useWorkout } from '../context/WorkoutContext';
import MuscleBodyMap from '../components/training/MuscleBodyMap';
import {
  computeMuscleFatigue,
  formatDateLong,
  formatDuration,
  formatTimeHM,
} from '../utils/trainingAnalytics';
import { ArrowRight, RefreshCw } from 'lucide-react';

export default function Training() {
  const { trainingSessions, continuousSessions, loading, refreshAll } = useWorkout();
  const [refMode, setRefMode] = useState('latest');

  const latestSessionDate = trainingSessions[0]?.startTime || null;

  const { muscles } = useMemo(
    () => computeMuscleFatigue(trainingSessions, refMode),
    [trainingSessions, refMode]
  );

  const avgFatigue = useMemo(() => {
    const vals = Object.values(muscles).map((m) => m.fatiguePct);
    return vals.length > 0 ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0;
  }, [muscles]);

  const readinessScore = Math.max(0, 100 - avgFatigue);
  const totalReps = trainingSessions.reduce((acc, s) => acc + s.totalReps, 0);
  const avgDuration =
    trainingSessions.length > 0
      ? Math.round(trainingSessions.reduce((acc, s) => acc + s.durationMinutes, 0) / trainingSessions.length)
      : 0;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col gap-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#D4AF6A]">
            Vue d'ensemble
          </p>
          <h1 className="text-2xl font-semibold tracking-tight text-[#F1F3F7] mt-1">
            Training
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex border border-[#1E2A42] rounded-lg bg-[#121B2E] p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setRefMode('latest')}
              className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                refMode === 'latest'
                  ? 'bg-[#D4AF6A] text-[#0B111E]'
                  : 'text-[#9AA6BC] hover:text-[#F1F3F7]'
              }`}
            >
              Dernière séance{latestSessionDate ? ` (${formatDateLong(latestSessionDate)})` : ''}
            </button>
            <button
              type="button"
              onClick={() => setRefMode('now')}
              className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                refMode === 'now'
                  ? 'bg-[#D4AF6A] text-[#0B111E]'
                  : 'text-[#9AA6BC] hover:text-[#F1F3F7]'
              }`}
            >
              Aujourd'hui ({formatDateLong(new Date())})
            </button>
          </div>
          <button
            type="button"
            onClick={refreshAll}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#1E2A42] bg-[#121B2E] text-xs font-medium text-[#E4C584] hover:border-[#D4AF6A] transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Actualiser
          </button>
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-sm text-[#8B97AD]">Chargement des données...</div>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 bg-[#121B2E] border border-[#1E2A42] rounded-lg divide-y lg:divide-y-0 divide-x divide-[#1E2A42]">
            <div className="p-5">
              <div className="text-[11px] uppercase tracking-[0.14em] text-[#8B97AD]">Readiness</div>
              <div className="tabular text-2xl font-semibold text-[#E4C584] mt-1.5">
                {readinessScore}
                <span className="text-sm font-normal text-[#8B97AD]"> / 100</span>
              </div>
              <div className="text-xs text-[#8B97AD] mt-1">Fatigue moyenne {avgFatigue}%</div>
            </div>

            <div className="p-5">
              <div className="text-[11px] uppercase tracking-[0.14em] text-[#8B97AD]">Séances</div>
              <div className="tabular text-2xl font-semibold text-[#F1F3F7] mt-1.5">
                {trainingSessions.length}
              </div>
              <div className="text-xs text-[#8B97AD] mt-1">{continuousSessions.length} séries analysées</div>
            </div>

            <div className="p-5">
              <div className="text-[11px] uppercase tracking-[0.14em] text-[#8B97AD]">Durée moyenne</div>
              <div className="tabular text-2xl font-semibold text-[#F1F3F7] mt-1.5">
                {formatDuration(avgDuration)}
              </div>
              <div className="text-xs text-[#8B97AD] mt-1">Horodatage début–fin</div>
            </div>

            <div className="p-5">
              <div className="text-[11px] uppercase tracking-[0.14em] text-[#8B97AD]">Répétitions</div>
              <div className="tabular text-2xl font-semibold text-[#F1F3F7] mt-1.5">
                {totalReps}
              </div>
              <div className="text-xs text-[#8B97AD] mt-1">Validées par ZUPT/ZPUT</div>
            </div>
          </div>

          <MuscleBodyMap muscles={muscles} />

          <section className="bg-[#121B2E] border border-[#1E2A42] rounded-lg">
            <div className="px-5 py-4 border-b border-[#1E2A42] flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[#F1F3F7]">Dernières séances</h2>
              <Link
                to="/history"
                className="inline-flex items-center gap-1 text-xs font-medium text-[#E4C584] hover:text-[#F1F3F7] transition-colors"
              >
                Tout voir
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
            <div className="divide-y divide-[#1A2438]">
              {trainingSessions.slice(0, 6).map((sess) => (
                <Link
                  key={sess.id}
                  to="/history"
                  className="px-5 py-3.5 flex flex-wrap items-center justify-between gap-4 hover:bg-[#172238] transition-colors"
                >
                  <div className="min-w-[180px]">
                    <div className="text-sm font-medium text-[#F1F3F7]">
                      {formatDateLong(sess.startTime)}
                    </div>
                    <div className="tabular text-xs text-[#8B97AD] mt-0.5">
                      {formatTimeHM(sess.startTime)} – {formatTimeHM(sess.endTime)} · {formatDuration(sess.durationMinutes)}
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-1.5 flex-1">
                    {sess.exerciseGroups.map((g) => (
                      <span
                        key={g.id}
                        className="px-2 py-0.5 rounded border border-[#24324E] bg-[#0B111E] text-[11px] text-[#C8D0DF]"
                      >
                        {g.exercise} ({g.totalSets})
                      </span>
                    ))}
                  </div>

                  <div className="tabular text-xs text-right shrink-0 flex items-center gap-3">
                    <span className="text-[#8B97AD]">
                      {sess.totalSets} séries · {sess.totalReps} reps
                    </span>
                    <span className="px-2 py-0.5 rounded border border-[#D4AF6A]/40 bg-[#0B111E] text-[#E4C584] font-medium">
                      {sess.tonnageKg ?? 0} kg
                    </span>
                  </div>
                </Link>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
