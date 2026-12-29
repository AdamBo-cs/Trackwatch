import { useEffect, useState } from 'react';
import { useWorkout } from '../context/WorkoutContext';
import { fetchHealth } from '../api/client';

export default function Profile() {
  const { trainingSessions, continuousSessions, workouts } = useWorkout();
  const [apiOnline, setApiOnline] = useState(null);

  useEffect(() => {
    fetchHealth()
      .then(() => setApiOnline(true))
      .catch(() => setApiOnline(false));
  }, []);

  const recordsByExo = {};
  for (const s of continuousSessions) {
    const sum = s.summary || {};
    if (!sum.reps_valid) continue;
    const exo = s.exercise || 'Autre';
    const current = recordsByExo[exo];
    const w = s.weightKg ?? sum.weight_kg ?? null;
    if (!current) {
      recordsByExo[exo] = {
        exercise: exo,
        sensor: s.primarySensor,
        peakVel: sum.peak_velocity_concentric || 0,
        avgAmp: sum.avg_amplitude || 0,
        maxWeight: w,
        reps: sum.reps_valid || 0,
      };
    } else {
      if ((sum.peak_velocity_concentric || 0) > current.peakVel) {
        current.peakVel = sum.peak_velocity_concentric || 0;
        current.avgAmp = sum.avg_amplitude || 0;
      }
      if (w != null && (current.maxWeight == null || w > current.maxWeight)) {
        current.maxWeight = w;
      }
    }
  }
  const records = Object.values(recordsByExo).sort((a, b) => a.exercise.localeCompare(b.exercise));

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col gap-6">
      <div>
        <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#D4AF6A]">
          Système & Records
        </p>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F1F3F7] mt-1">Profile</h1>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 bg-[#121B2E] border border-[#1E2A42] rounded-lg divide-y md:divide-y-0 md:divide-x divide-[#1E2A42]">
        <div className="p-5 flex items-center justify-between gap-4">
          <div>
            <div className="text-[11px] uppercase tracking-[0.12em] text-[#8B97AD]">Serveur API</div>
            <div className="text-sm font-semibold text-[#F1F3F7] mt-1 flex items-center gap-2">
              <span
                className={`w-2 h-2 rounded-full ${
                  apiOnline === null ? 'bg-[#6F7C95]' : apiOnline ? 'bg-[#22c55e]' : 'bg-[#ef4444]'
                }`}
              />
              {apiOnline === null ? 'Vérification...' : apiOnline ? 'Connecté (/api/health OK)' : 'Hors ligne'}
            </div>
            <div className="tabular text-xs text-[#8B97AD] mt-0.5 break-all">{window.location.origin}</div>
          </div>
        </div>

        <div className="p-5">
          <div className="text-[11px] uppercase tracking-[0.12em] text-[#8B97AD]">Volume enregistré</div>
          <div className="tabular text-sm font-semibold text-[#E4C584] mt-1">
            {trainingSessions.length} séances · {continuousSessions.length} séries continues · {workouts.length} DB
          </div>
          <div className="text-xs text-[#8B97AD] mt-0.5">Synchronisation Wear OS active (HTTPS)</div>
        </div>
      </div>

      <section className="bg-[#121B2E] border border-[#1E2A42] rounded-lg overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[#1E2A42]">
          <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D4AF6A]">
            Records par exercice ({records.length})
          </h2>
        </div>

        {records.length === 0 ? (
          <p className="p-6 text-xs text-[#8B97AD]">Aucun record disponible.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[#0E1626] text-[11px] uppercase tracking-[0.1em] text-[#8B97AD] border-b border-[#1E2A42]">
                <tr>
                  <th className="py-2.5 px-5 font-medium">Exercice</th>
                  <th className="py-2.5 px-5 font-medium">Capteur</th>
                  <th className="py-2.5 px-5 font-medium text-right">Charge max</th>
                  <th className="py-2.5 px-5 font-medium text-right">Pic vitesse</th>
                  <th className="py-2.5 px-5 font-medium text-right">Amplitude moy.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1A2438]">
                {records.map((r) => {
                  const uVel = r.sensor === 'Gyr' ? 'rad/s' : 'm/s';
                  const uPos = r.sensor === 'Gyr' ? 'deg' : 'cm';
                  return (
                    <tr key={r.exercise} className="hover:bg-[#172238]">
                      <td className="py-2.5 px-5 font-medium text-[#F1F3F7]">{r.exercise}</td>
                      <td className="py-2.5 px-5 text-[#8B97AD]">{r.sensor}</td>
                      <td className="py-2.5 px-5 tabular text-right font-medium text-[#E4C584]">
                        {r.maxWeight != null ? `${r.maxWeight} kg` : '0 kg'}
                      </td>
                      <td className="py-2.5 px-5 tabular text-right font-semibold text-[#F1F3F7]">
                        {r.peakVel} {uVel}
                      </td>
                      <td className="py-2.5 px-5 tabular text-right text-[#9AA6BC]">
                        {r.avgAmp} {uPos}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
