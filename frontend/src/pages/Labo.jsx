import { useMemo, useState } from 'react';
import { useWorkout } from '../context/WorkoutContext';
import {
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ZAxis,
} from 'recharts';

const METRICS = [
  { key: 'weight_kg', label: 'Charge (kg)' },
  { key: 'volume_load_kg', label: 'Tonnage série (kg)' },
  { key: 'avg_velocity_concentric', label: 'Vitesse moy. concentrique' },
  { key: 'peak_velocity_concentric', label: 'Vitesse pic concentrique' },
  { key: 'avg_amplitude', label: 'Amplitude moyenne' },
  { key: 'avg_stability_var_pc3', label: 'Instabilité PC3' },
  { key: 'velocity_loss_pct', label: 'Perte de vitesse (%)' },
  { key: 'avg_tempo_concentric_s', label: 'Tempo concentrique (s)' },
];

const TOOLTIP_STYLE = {
  backgroundColor: '#0E1626',
  border: '1px solid #24324E',
  borderRadius: '6px',
  fontSize: '12px',
  color: '#F1F3F7',
  boxShadow: 'none',
};

export default function Labo() {
  const { continuousSessions } = useWorkout();
  const [exoFilter, setExoFilter] = useState('ALL');
  const [sensorFilter, setSensorFilter] = useState('ALL');
  const [xKey, setXKey] = useState('avg_amplitude');
  const [yKey, setYKey] = useState('avg_velocity_concentric');

  const allExercises = useMemo(() => {
    const set = new Set();
    for (const s of continuousSessions) {
      if (s.exercise) set.add(s.exercise);
    }
    return Array.from(set).sort();
  }, [continuousSessions]);

  const points = useMemo(() => {
    return continuousSessions
      .filter((s) => (s.summary?.reps_valid || 0) > 0)
      .filter((s) => exoFilter === 'ALL' || s.exercise === exoFilter)
      .filter((s) => sensorFilter === 'ALL' || s.primarySensor === sensorFilter)
      .map((s) => ({
        name: s.exercise,
        sensor: s.primarySensor,
        reps: s.summary?.reps_valid || 0,
        x: s.summary?.[xKey] ?? 0,
        y: s.summary?.[yKey] ?? 0,
      }));
  }, [continuousSessions, exoFilter, sensorFilter, xKey, yKey]);

  const xLabel = METRICS.find((m) => m.key === xKey)?.label || xKey;
  const yLabel = METRICS.find((m) => m.key === yKey)?.label || yKey;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col gap-6">
      <div>
        <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#D4AF6A]">
          Exploration biomécanique
        </p>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F1F3F7] mt-1">Le Labo</h1>
      </div>

      <div className="bg-[#121B2E] border border-[#1E2A42] rounded-lg p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div>
          <label className="block text-[11px] font-medium uppercase tracking-[0.12em] text-[#D4AF6A] mb-1.5">
            Exercice
          </label>
          <select
            value={exoFilter}
            onChange={(e) => setExoFilter(e.target.value)}
            className="w-full rounded-md border border-[#1E2A42] bg-[#0B111E] px-3 py-2 text-xs text-[#F1F3F7] focus:outline-none focus:border-[#D4AF6A]"
          >
            <option value="ALL">Tous les exercices ({allExercises.length})</option>
            {allExercises.map((exo) => (
              <option key={exo} value={exo}>{exo}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium uppercase tracking-[0.12em] text-[#8B97AD] mb-1.5">
            Capteur
          </label>
          <select
            value={sensorFilter}
            onChange={(e) => setSensorFilter(e.target.value)}
            className="w-full rounded-md border border-[#1E2A42] bg-[#0B111E] px-3 py-2 text-xs text-[#F1F3F7] focus:outline-none focus:border-[#D4AF6A]"
          >
            <option value="ALL">Tous (Acc + Gyr)</option>
            <option value="Acc">Translation (Acc — m/s, cm)</option>
            <option value="Gyr">Rotation (Gyr — rad/s, deg)</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium uppercase tracking-[0.12em] text-[#8B97AD] mb-1.5">
            Axe X
          </label>
          <select
            value={xKey}
            onChange={(e) => setXKey(e.target.value)}
            className="w-full rounded-md border border-[#1E2A42] bg-[#0B111E] px-3 py-2 text-xs text-[#F1F3F7] focus:outline-none focus:border-[#D4AF6A]"
          >
            {METRICS.map((m) => (
              <option key={m.key} value={m.key}>{m.label}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium uppercase tracking-[0.12em] text-[#8B97AD] mb-1.5">
            Axe Y
          </label>
          <select
            value={yKey}
            onChange={(e) => setYKey(e.target.value)}
            className="w-full rounded-md border border-[#1E2A42] bg-[#0B111E] px-3 py-2 text-xs text-[#F1F3F7] focus:outline-none focus:border-[#D4AF6A]"
          >
            {METRICS.map((m) => (
              <option key={m.key} value={m.key}>{m.label}</option>
            ))}
          </select>
        </div>
      </div>

      <section className="bg-[#121B2E] border border-[#1E2A42] rounded-lg p-5">
        <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D4AF6A] mb-4">
          {yLabel} vs {xLabel} ({points.length} séries{exoFilter !== 'ALL' ? ` · ${exoFilter}` : ''})
        </h2>
        {points.length === 0 ? (
          <p className="text-xs text-[#8B97AD] py-12 text-center">Aucune série pour ce filtre.</p>
        ) : (
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 10, right: 16, bottom: 10, left: -10 }}>
                <CartesianGrid strokeDasharray="2 3" stroke="#1E2A42" />
                <XAxis type="number" dataKey="x" name={xLabel} stroke="#7E8BA3" fontSize={11} tickLine={false} />
                <YAxis type="number" dataKey="y" name={yLabel} stroke="#7E8BA3" fontSize={11} tickLine={false} axisLine={false} />
                <ZAxis type="number" dataKey="reps" range={[55, 220]} name="Reps" />
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  cursor={{ strokeDasharray: '2 3' }}
                  labelFormatter={(_, payload) => payload?.[0]?.payload?.name || ''}
                />
                <Scatter name="Séries" data={points} fill="#D4AF6A" fillOpacity={0.82} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      <section className="bg-[#121B2E] border border-[#1E2A42] rounded-lg overflow-hidden">
        <div className="overflow-x-auto max-h-80">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#0E1626] text-[11px] uppercase tracking-[0.1em] text-[#8B97AD] border-b border-[#1E2A42] sticky top-0">
              <tr>
                <th className="py-2.5 px-4 font-medium">Exercice</th>
                <th className="py-2.5 px-4 font-medium">Capteur</th>
                <th className="py-2.5 px-4 font-medium">Reps</th>
                <th className="py-2.5 px-4 font-medium">{xLabel}</th>
                <th className="py-2.5 px-4 font-medium">{yLabel}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1A2438]">
              {points.slice(0, 80).map((p, idx) => (
                <tr key={`${p.name}-${idx}`} className="hover:bg-[#172238]">
                  <td className="py-2 px-4 font-medium text-[#F1F3F7]">{p.name}</td>
                  <td className="py-2 px-4 text-[#8B97AD]">{p.sensor}</td>
                  <td className="py-2 px-4 tabular text-[#C8D0DF]">{p.reps}</td>
                  <td className="py-2 px-4 tabular text-[#C8D0DF]">{p.x}</td>
                  <td className="py-2 px-4 tabular font-medium text-[#E4C584]">{p.y}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
