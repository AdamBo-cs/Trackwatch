import { useEffect, useMemo, useState } from 'react';
import { useWorkout } from '../../context/WorkoutContext';
import { fetchContinuousSessionDetail } from '../../api/client';
import { formatDateLong, formatTimeHM } from '../../utils/trainingAnalytics';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  ZAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';

// Palette lumineuse sur fond bleu nuit, ancrée sur le doré TrackWatch
const SERIES_COLORS = [
  '#E4C584', // Or TrackWatch - S1
  '#38BDF8', // Bleu ciel - S2
  '#34D399', // Émeraude - S3
  '#FB7185', // Corail - S4
  '#FBBF24', // Ambre - S5
  '#A78BFA', // Lavande - S6
  '#2DD4BF', // Turquoise - S7
  '#F97316', // Orange - S8
];

const TOOLTIP_STYLE = {
  backgroundColor: '#0E1626',
  border: '1px solid #24324E',
  borderRadius: '6px',
  fontSize: '12px',
  color: '#F1F3F7',
  boxShadow: 'none',
};

export default function FocusDashboard() {
  const { selectedExerciseGroup } = useWorkout();
  const [details, setDetails] = useState([]);
  const [hiddenIndices, setHiddenIndices] = useState(() => new Set());
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!selectedExerciseGroup || !selectedExerciseGroup.sets?.length) {
      setDetails([]);
      setHiddenIndices(new Set());
      return;
    }

    let cancelled = false;
    setLoading(true);
    setHiddenIndices(new Set());
    Promise.all(
      selectedExerciseGroup.sets.map((s) =>
        fetchContinuousSessionDetail(s.jsonFile).catch(() => null)
      )
    ).then((res) => {
      if (!cancelled) {
        setDetails(res.filter(Boolean));
        setLoading(false);
      }
    });

    return () => {
      cancelled = true;
    };
  }, [selectedExerciseGroup]);

  const toggleSeries = (idx) => {
    setHiddenIndices((prev) => {
      const next = new Set(prev);
      if (next.has(idx)) next.delete(idx);
      else next.add(idx);
      return next;
    });
  };

  const visibleSeries = useMemo(
    () => details.map((d, idx) => ({ detail: d, idx })).filter(({ idx }) => !hiddenIndices.has(idx)),
    [details, hiddenIndices]
  );

  const { velocityRows, positionRows, stabilityBySeries, positionCurveRows, maxReps, unitVel, unitPos } =
    useMemo(() => {
      if (details.length === 0) {
        return {
          velocityRows: [],
          positionRows: [],
          stabilityBySeries: [],
          positionCurveRows: [],
          maxReps: 0,
          unitVel: 'm/s',
          unitPos: 'cm',
        };
      }

      const uVel = details[0]?.units?.velocity || (selectedExerciseGroup?.primarySensor === 'Gyr' ? 'rad/s' : 'm/s');
      const uPos = details[0]?.units?.position || (selectedExerciseGroup?.primarySensor === 'Gyr' ? 'deg' : 'cm');

      let maxR = 0;
      for (const { detail } of visibleSeries) {
        maxR = Math.max(maxR, (detail.reps_valid || []).length);
      }

      const vRows = [];
      const pRows = [];
      for (let rIdx = 0; rIdx < maxR; rIdx++) {
        const vRow = { rep: `R${rIdx + 1}`, repNum: rIdx + 1 };
        const pRow = { rep: `R${rIdx + 1}`, repNum: rIdx + 1 };
        for (const { detail, idx } of visibleSeries) {
          const rep = (detail.reps_valid || [])[rIdx];
          if (rep) {
            vRow[`S${idx + 1}`] = rep.peak_velocity_concentric;
            pRow[`S${idx + 1}`] = rep.amplitude;
          }
        }
        vRows.push(vRow);
        pRows.push(pRow);
      }

      const stabSeries = visibleSeries.map(({ detail, idx }) => ({
        name: `S${idx + 1}`,
        color: SERIES_COLORS[idx % SERIES_COLORS.length],
        points: (detail.reps_valid || []).map((rep, rIdx) => ({
          repNum: rIdx + 1,
          stabilityPc3: rep.stability_var_pc3,
          size: Number(((rep.stability_var_pc2 || 0) + (rep.stability_var_pc3 || 0) + 0.1).toFixed(3)),
        })),
      }));

      // Superposition de toutes les séries visibles sur une grille temporelle relative (pas 0.04 s)
      const timeMap = new Map();
      for (const { detail, idx } of visibleSeries) {
        const reps = detail.reps_valid || [];
        if (reps.length === 0) continue;
        const setT0 = reps[0].t_start || 0;
        const key = `S${idx + 1}`;

        reps.forEach((rep) => {
          const repOffset = (rep.t_start || 0) - setT0;
          const ts = rep.time_series || [];
          for (let i = 0; i < ts.length; i += 2) {
            const tBin = Math.round((repOffset + ts[i].time) * 25) / 25;
            if (!timeMap.has(tBin)) timeMap.set(tBin, { t: Number(tBin.toFixed(2)) });
            timeMap.get(tBin)[key] = ts[i].position;
          }
          if (ts.length > 0) {
            const lastT = repOffset + ts[ts.length - 1].time;
            const gapBin = Math.round((lastT + 0.04) * 25) / 25;
            if (!timeMap.has(gapBin)) timeMap.set(gapBin, { t: Number(gapBin.toFixed(2)) });
            if (timeMap.get(gapBin)[key] === undefined) {
              timeMap.get(gapBin)[key] = null;
            }
          }
        });
      }

      const curveRows = Array.from(timeMap.entries())
        .sort((a, b) => a[0] - b[0])
        .map(([, row]) => row);

      return {
        velocityRows: vRows,
        positionRows: pRows,
        stabilityBySeries: stabSeries,
        positionCurveRows: curveRows,
        maxReps: maxR,
        unitVel: uVel,
        unitPos: uPos,
      };
    }, [details, visibleSeries, selectedExerciseGroup]);

  if (!selectedExerciseGroup) {
    return (
      <div className="bg-[#121B2E] border border-dashed border-[#2A3958] rounded-lg p-12 text-center min-h-[380px] flex flex-col items-center justify-center">
        <p className="text-sm font-medium text-[#E4C584]">Aucun exercice sélectionné</p>
        <p className="text-xs text-[#8B97AD] mt-1 max-w-sm">
          Sélectionnez un exercice dans une séance à gauche pour superposer ses séries (vitesse, amplitude, stabilité et courbes de position).
        </p>
      </div>
    );
  }

  const allValidReps = visibleSeries.flatMap(({ detail }) => detail.reps_valid || []);
  const bestPeakVel =
    allValidReps.length > 0
      ? Math.max(...allValidReps.map((r) => r.peak_velocity_concentric || 0)).toFixed(3)
      : '0';
  const avgAmp =
    allValidReps.length > 0
      ? (allValidReps.reduce((a, r) => a + (r.amplitude || 0), 0) / allValidReps.length).toFixed(1)
      : '0';
  const avgStab =
    allValidReps.length > 0
      ? (allValidReps.reduce((a, r) => a + (r.stability_var_pc3 || 0), 0) / allValidReps.length).toFixed(3)
      : '0';

  return (
    <div className="bg-[#121B2E] border border-[#1E2A42] rounded-lg divide-y divide-[#1E2A42]">
      {/* En-tête + pastilles cliquables pour masquer/afficher chaque série */}
      <div className="px-5 py-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#F1F3F7]">
            {selectedExerciseGroup.exercise}
          </h2>
          <p className="text-xs text-[#8B97AD] mt-0.5">
            {formatDateLong(selectedExerciseGroup.sessionDate)} · {visibleSeries.length}/{selectedExerciseGroup.totalSets} séries affichées · clic sur une série pour masquer/afficher
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {selectedExerciseGroup.sets.map((s, idx) => {
            const isHidden = hiddenIndices.has(idx);
            const color = SERIES_COLORS[idx % SERIES_COLORS.length];
            return (
              <button
                key={s.jsonFile}
                type="button"
                onClick={() => toggleSeries(idx)}
                title={isHidden ? 'Cliquer pour réafficher cette série' : 'Cliquer pour masquer cette série'}
                className={`tabular inline-flex items-center gap-1.5 px-2.5 py-1 rounded border text-[11px] font-medium transition-all ${
                  isHidden
                    ? 'border-[#1E2A42] bg-[#0B111E] text-[#5B677F] line-through opacity-55 hover:opacity-85'
                    : 'border-[#2D3E5E] bg-[#0E1626] text-[#F1F3F7] hover:border-[#D4AF6A]'
                }`}
              >
                <span
                  className="w-2 h-2 rounded-full"
                  style={{ backgroundColor: isHidden ? '#475569' : color }}
                />
                S{idx + 1}{s.weightKg != null ? ` · ${s.weightKg} kg` : ''} · {formatTimeHM(s.timestamp)}
              </button>
            );
          })}
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 md:grid-cols-4 divide-y md:divide-y-0 divide-x divide-[#1E2A42]">
        <div className="px-5 py-3.5">
          <div className="text-[11px] uppercase tracking-[0.12em] text-[#8B97AD]">Poids / Tonnage</div>
          <div className="tabular text-lg font-semibold text-[#E4C584] mt-0.5">
            {selectedExerciseGroup.maxWeightKg != null ? `${selectedExerciseGroup.maxWeightKg} kg` : '0 kg'}
          </div>
          <div className="tabular text-[11px] text-[#8B97AD]">
            {selectedExerciseGroup.tonnageKg ?? 0} kg soulevés
          </div>
        </div>
        <div className="px-5 py-3.5">
          <div className="text-[11px] uppercase tracking-[0.12em] text-[#8B97AD]">Pic vitesse</div>
          <div className="tabular text-lg font-semibold text-[#F1F3F7] mt-0.5">{bestPeakVel} {unitVel}</div>
        </div>
        <div className="px-5 py-3.5">
          <div className="text-[11px] uppercase tracking-[0.12em] text-[#8B97AD]">Amplitude moy.</div>
          <div className="tabular text-lg font-semibold text-[#F1F3F7] mt-0.5">{avgAmp} {unitPos}</div>
        </div>
        <div className="px-5 py-3.5">
          <div className="text-[11px] uppercase tracking-[0.12em] text-[#8B97AD]">Stabilité PC3</div>
          <div className="tabular text-lg font-semibold text-[#F1F3F7] mt-0.5">{avgStab}</div>
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-xs text-[#8B97AD]">
          Chargement des {selectedExerciseGroup.totalSets} séries...
        </div>
      ) : (
        <div className="divide-y divide-[#1E2A42]">
          {/* 1. Vitesse max concentrique par rep */}
          <div className="p-5">
            <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D4AF6A] mb-3">
              Vitesse max concentrique par répétition ({unitVel})
            </h3>
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={velocityRows} margin={{ top: 5, right: 12, left: -14, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="2 3" stroke="#1E2A42" vertical={false} />
                  <XAxis dataKey="rep" stroke="#7E8BA3" fontSize={11} tickLine={false} />
                  <YAxis stroke="#7E8BA3" fontSize={11} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  {visibleSeries.map(({ idx }) => (
                    <Line
                      key={`v-S${idx + 1}`}
                      type="monotone"
                      dataKey={`S${idx + 1}`}
                      name={`S${idx + 1}`}
                      stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                      strokeWidth={2}
                      dot={{ r: 3 }}
                      connectNulls
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* 2. Amplitude par rep */}
          <div className="p-5">
            <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D4AF6A] mb-3">
              Amplitude par répétition ({unitPos})
            </h3>
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={positionRows} margin={{ top: 5, right: 12, left: -14, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="2 3" stroke="#1E2A42" vertical={false} />
                  <XAxis dataKey="rep" stroke="#7E8BA3" fontSize={11} tickLine={false} />
                  <YAxis stroke="#7E8BA3" fontSize={11} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  {visibleSeries.map(({ idx }) => (
                    <Line
                      key={`p-S${idx + 1}`}
                      type="monotone"
                      dataKey={`S${idx + 1}`}
                      name={`S${idx + 1}`}
                      stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                      strokeWidth={2}
                      dot={{ r: 3 }}
                      connectNulls
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* 3. Stabilité par rep (cercles PC3) */}
          <div className="p-5">
            <div className="mb-3">
              <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D4AF6A]">
                Stabilité par répétition (cercles variance PC3)
              </h3>
              <p className="text-[11px] text-[#8B97AD] mt-0.5">
                Plus bas = plus stable · Taille du cercle proportionnelle à PC2 + PC3.
              </p>
            </div>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 8, right: 12, left: -14, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="2 3" stroke="#1E2A42" />
                  <XAxis
                    type="number"
                    dataKey="repNum"
                    name="Rep"
                    domain={[1, Math.max(1, maxReps)]}
                    allowDecimals={false}
                    stroke="#7E8BA3"
                    fontSize={11}
                    tickLine={false}
                  />
                  <YAxis type="number" dataKey="stabilityPc3" name="PC3" stroke="#7E8BA3" fontSize={11} tickLine={false} axisLine={false} />
                  <ZAxis type="number" dataKey="size" range={[55, 280]} name="PC2+PC3" />
                  <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ strokeDasharray: '2 3' }} />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  {stabilityBySeries.map((s) => (
                    <Scatter
                      key={s.name}
                      name={s.name}
                      data={s.points}
                      fill={s.color}
                      fillOpacity={0.8}
                    />
                  ))}
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* 4. Courbes de position reconstruites ZPUT (toutes les séries visibles superposées) */}
          <div className="p-5">
            <div className="mb-3">
              <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D4AF6A]">
                Courbes de position reconstruites ZPUT ({unitPos}) — toutes les séries superposées
              </h3>
              <p className="text-[11px] text-[#8B97AD] mt-0.5">
                Alignées à t = 0 s au début de la 1re répétition · cliquez sur S1, S2... en haut à droite pour isoler une série.
              </p>
            </div>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={positionCurveRows} margin={{ top: 5, right: 12, left: -14, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="2 3" stroke="#1E2A42" vertical={false} />
                  <XAxis dataKey="t" stroke="#7E8BA3" fontSize={11} unit="s" tickLine={false} />
                  <YAxis stroke="#7E8BA3" fontSize={11} tickLine={false} axisLine={false} />
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    labelFormatter={(t) => `t = ${t} s`}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  {visibleSeries.map(({ idx }) => (
                    <Line
                      key={`curve-S${idx + 1}`}
                      type="monotone"
                      dataKey={`S${idx + 1}`}
                      name={`S${idx + 1}`}
                      stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                      strokeWidth={1.8}
                      dot={false}
                      connectNulls={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
