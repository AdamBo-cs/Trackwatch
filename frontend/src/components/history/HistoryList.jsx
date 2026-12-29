import { useMemo, useState } from 'react';
import { useWorkout } from '../../context/WorkoutContext';
import {
  formatDateLong,
  formatDuration,
  formatTimeHM,
} from '../../utils/trainingAnalytics';
import { RefreshCw, Search } from 'lucide-react';

export default function HistoryList() {
  const {
    selectedExerciseGroup,
    setSelectedExerciseGroup,
    trainingSessions,
    loading,
    refreshAll,
  } = useWorkout();

  const [exoFilter, setExoFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState('date_desc');
  const [search, setSearch] = useState('');

  const allExercises = useMemo(() => {
    const set = new Set();
    for (const s of trainingSessions) {
      for (const g of s.exerciseGroups) set.add(g.exercise);
    }
    return Array.from(set).sort();
  }, [trainingSessions]);

  const filteredSessions = useMemo(() => {
    const q = search.trim().toLowerCase();

    const list = trainingSessions
      .map((sess) => {
        const groups = sess.exerciseGroups.filter((g) => {
          if (exoFilter !== 'ALL' && g.exercise !== exoFilter) return false;
          if (q) {
            const hay = `${g.exercise} ${sess.dayKey} ${formatDateLong(sess.startTime)}`.toLowerCase();
            if (!hay.includes(q)) return false;
          }
          return true;
        });
        return { ...sess, filteredGroups: groups };
      })
      .filter((sess) => sess.filteredGroups.length > 0);

    return list.sort((a, b) => {
      if (sortBy === 'date_asc') return a.startTime - b.startTime;
      if (sortBy === 'sets_desc') return b.totalSets - a.totalSets;
      if (sortBy === 'duration_desc') return b.durationMinutes - a.durationMinutes;
      return b.startTime - a.startTime;
    });
  }, [trainingSessions, exoFilter, sortBy, search]);

  if (loading) {
    return <div className="py-12 text-center text-sm text-[#8B97AD]">Chargement...</div>;
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="bg-[#121B2E] border border-[#1E2A42] rounded-lg p-3.5 flex flex-col gap-2.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#D4AF6A]">
            {filteredSessions.length} séances
          </span>
          <button
            type="button"
            onClick={refreshAll}
            className="p-1 rounded text-[#8B97AD] hover:text-[#E4C584] hover:bg-[#19243B]"
            title="Actualiser"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="relative">
          <Search className="w-3.5 h-3.5 text-[#6F7C95] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filtrer exercice ou date..."
            className="w-full pl-8 pr-3 py-1.5 rounded-md border border-[#1E2A42] bg-[#0B111E] text-xs text-[#F1F3F7] placeholder:text-[#6F7C95] focus:outline-none focus:border-[#D4AF6A]"
          />
        </div>

        <div className="grid grid-cols-2 gap-2">
          <select
            value={exoFilter}
            onChange={(e) => setExoFilter(e.target.value)}
            className="rounded-md border border-[#1E2A42] bg-[#0B111E] px-2.5 py-1.5 text-xs text-[#F1F3F7] focus:outline-none focus:border-[#D4AF6A]"
          >
            <option value="ALL">Tous les exercices</option>
            {allExercises.map((exo) => (
              <option key={exo} value={exo}>{exo}</option>
            ))}
          </select>

          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="rounded-md border border-[#1E2A42] bg-[#0B111E] px-2.5 py-1.5 text-xs text-[#F1F3F7] focus:outline-none focus:border-[#D4AF6A]"
          >
            <option value="date_desc">Plus récentes</option>
            <option value="date_asc">Plus anciennes</option>
            <option value="sets_desc">Plus de séries</option>
            <option value="duration_desc">Plus longue durée</option>
          </select>
        </div>
      </div>

      {filteredSessions.length === 0 ? (
        <div className="bg-[#121B2E] border border-[#1E2A42] rounded-lg p-8 text-center text-xs text-[#8B97AD]">
          Aucune séance ne correspond à ces filtres.
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {filteredSessions.map((sess) => (
            <div
              key={sess.id}
              className="bg-[#121B2E] border border-[#1E2A42] rounded-lg overflow-hidden"
            >
              <div className="px-4 py-3 bg-[#0E1626] border-b border-[#1E2A42] flex items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-semibold text-[#F1F3F7]">
                    {formatDateLong(sess.startTime)}
                  </div>
                  <div className="tabular text-[11px] text-[#8B97AD] mt-0.5">
                    {formatTimeHM(sess.startTime)} – {formatTimeHM(sess.endTime)} · {sess.totalSets} séries · {sess.totalReps} reps
                  </div>
                </div>
                <div className="flex flex-col items-end gap-1 shrink-0">
                  <span className="tabular text-[11px] font-medium text-[#C8D0DF] px-2 py-0.5 rounded border border-[#24324E] bg-[#121B2E]">
                    {formatDuration(sess.durationMinutes)}
                  </span>
                  <span className="tabular text-[11px] font-medium text-[#E4C584]">
                    {sess.tonnageKg ?? 0} kg soulevés
                  </span>
                </div>
              </div>

              <div className="divide-y divide-[#1A2438]">
                {sess.filteredGroups.map((group) => {
                  const isSelected = selectedExerciseGroup?.id === group.id;
                  const uVel = group.primarySensor === 'Gyr' ? 'rad/s' : 'm/s';
                  const uPos = group.primarySensor === 'Gyr' ? 'deg' : 'cm';

                  return (
                    <button
                      key={group.id}
                      type="button"
                      onClick={() => setSelectedExerciseGroup(group)}
                      className={`w-full text-left px-4 py-3 transition-colors ${
                        isSelected
                          ? 'bg-[#D4AF6A] text-[#0B111E]'
                          : 'bg-[#121B2E] text-[#F1F3F7] hover:bg-[#18233A]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold">{group.exercise}</span>
                        <span className={`tabular text-xs font-medium ${isSelected ? 'text-[#0B111E]/80' : 'text-[#E4C584]'}`}>
                          {group.maxWeightKg != null ? `${group.maxWeightKg} kg · ` : ''}
                          {group.totalSets}× · {group.totalReps} reps
                        </span>
                      </div>
                      <div
                        className={`tabular flex items-center justify-between text-[11px] mt-1 ${
                          isSelected ? 'text-[#0B111E]/75' : 'text-[#8B97AD]'
                        }`}
                      >
                        <span>Amp. {group.avgAmplitude} {uPos}</span>
                        <span>Vit. {group.avgVelocity} {uVel}</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
