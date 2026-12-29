import { useState } from 'react';
import { formatDateLong } from '../../utils/trainingAnalytics';

function MuscleShape({ id, d, cx, cy, rx, ry, muscles, activeId, onEnter, onLeave, onSelect }) {
  const m = muscles[id];
  const fill = m?.color || '#22c55e';
  const isActive = activeId === id;

  const common = {
    fill,
    fillOpacity: isActive ? 0.95 : 0.62,
    stroke: isActive ? '#E4C584' : '#0B111E',
    strokeWidth: isActive ? 2.2 : 1.1,
    className: 'cursor-pointer transition-all duration-150',
    onMouseEnter: () => onEnter(id),
    onMouseLeave: onLeave,
    onClick: () => onSelect(id),
  };

  if (d) {
    return (
      <path d={d} {...common}>
        <title>{`${m?.label || id} — ${m?.fatiguePct ?? 0}%`}</title>
      </path>
    );
  }
  return (
    <ellipse cx={cx} cy={cy} rx={rx} ry={ry} {...common}>
      <title>{`${m?.label || id} — ${m?.fatiguePct ?? 0}%`}</title>
    </ellipse>
  );
}

export default function MuscleBodyMap({ muscles }) {
  const [hoveredId, setHoveredId] = useState(null);
  const [selectedId, setSelectedId] = useState('chest');

  const activeId = hoveredId || selectedId;
  const activeMuscle = muscles[activeId];

  const shapeProps = {
    muscles,
    activeId,
    onEnter: setHoveredId,
    onLeave: () => setHoveredId(null),
    onSelect: setSelectedId,
  };

  return (
    <section className="bg-[#121B2E] border border-[#1E2A42] rounded-lg">
      <div className="px-5 py-4 border-b border-[#1E2A42] flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-[#F1F3F7]">Fatigue musculaire</h2>
          <p className="text-xs text-[#8B97AD] mt-0.5">
            Survolez ou sélectionnez une zone pour inspecter sa récupération.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-[11px] text-[#9AA6BC]">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#22c55e]" /> Frais (&lt;20%)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#eab308]" /> Léger (20–45%)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#f97316]" /> Fatigué (45–70%)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#ef4444]" /> Élevé (70%+)
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 divide-y lg:divide-y-0 lg:divide-x divide-[#1E2A42]">
        <div className="lg:col-span-8 p-5 grid grid-cols-3 gap-4">
          {[
            { label: 'Devant', view: 'front' },
            { label: 'Derrière', view: 'back' },
            { label: 'Côté', view: 'side' },
          ].map(({ label, view }) => (
            <div key={view} className="flex flex-col items-center">
              <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#D4AF6A] mb-3">
                {label}
              </span>
              <svg viewBox="0 0 180 390" className="w-full max-w-[165px] h-auto">
                {view === 'front' && (
                  <>
                    <circle cx="90" cy="30" r="17" fill="#23304A" />
                    <rect x="82" y="47" width="16" height="13" rx="4" fill="#23304A" />
                    <MuscleShape id="traps" d="M68,62 L81,54 L99,54 L112,62 L106,70 L74,70 Z" {...shapeProps} />
                    <MuscleShape id="shoulders" cx="52" cy="78" rx="14" ry="15" {...shapeProps} />
                    <MuscleShape id="shoulders" cx="128" cy="78" rx="14" ry="15" {...shapeProps} />
                    <MuscleShape id="chest" d="M62,72 Q90,68 89,98 Q72,102 60,92 Z" {...shapeProps} />
                    <MuscleShape id="chest" d="M118,72 Q90,68 91,98 Q108,102 120,92 Z" {...shapeProps} />
                    <MuscleShape id="biceps" cx="44" cy="112" rx="10" ry="22" {...shapeProps} />
                    <MuscleShape id="biceps" cx="136" cy="112" rx="10" ry="22" {...shapeProps} />
                    <MuscleShape id="forearms" cx="37" cy="158" rx="8" ry="24" {...shapeProps} />
                    <MuscleShape id="forearms" cx="143" cy="158" rx="8" ry="24" {...shapeProps} />
                    <MuscleShape id="abs" d="M70,104 L110,104 L106,178 L74,178 Z" {...shapeProps} />
                    <MuscleShape id="quads" d="M62,188 L88,188 L85,274 L64,274 Z" {...shapeProps} />
                    <MuscleShape id="quads" d="M92,188 L118,188 L116,274 L95,274 Z" {...shapeProps} />
                    <MuscleShape id="calves" cx="74" cy="322" rx="10" ry="34" {...shapeProps} />
                    <MuscleShape id="calves" cx="106" cy="322" rx="10" ry="34" {...shapeProps} />
                  </>
                )}

                {view === 'back' && (
                  <>
                    <circle cx="90" cy="30" r="17" fill="#23304A" />
                    <rect x="82" y="47" width="16" height="13" rx="4" fill="#23304A" />
                    <MuscleShape id="traps" d="M66,64 L90,54 L114,64 L106,105 L90,118 L74,105 Z" {...shapeProps} />
                    <MuscleShape id="rear_delts" cx="52" cy="78" rx="13" ry="14" {...shapeProps} />
                    <MuscleShape id="rear_delts" cx="128" cy="78" rx="13" ry="14" {...shapeProps} />
                    <MuscleShape id="lats" d="M60,92 L78,108 L84,148 L66,144 Z" {...shapeProps} />
                    <MuscleShape id="lats" d="M120,92 L102,108 L96,148 L114,144 Z" {...shapeProps} />
                    <MuscleShape id="triceps" cx="44" cy="112" rx="10" ry="22" {...shapeProps} />
                    <MuscleShape id="triceps" cx="136" cy="112" rx="10" ry="22" {...shapeProps} />
                    <MuscleShape id="forearms" cx="37" cy="158" rx="8" ry="24" {...shapeProps} />
                    <MuscleShape id="forearms" cx="143" cy="158" rx="8" ry="24" {...shapeProps} />
                    <MuscleShape id="lower_back" d="M74,146 L106,146 L104,178 L76,178 Z" {...shapeProps} />
                    <MuscleShape id="glutes" cx="76" cy="198" rx="16" ry="19" {...shapeProps} />
                    <MuscleShape id="glutes" cx="104" cy="198" rx="16" ry="19" {...shapeProps} />
                    <MuscleShape id="hamstrings" d="M63,218 L86,218 L84,278 L66,278 Z" {...shapeProps} />
                    <MuscleShape id="hamstrings" d="M94,218 L117,218 L114,278 L96,278 Z" {...shapeProps} />
                    <MuscleShape id="calves" cx="75" cy="322" rx="11" ry="34" {...shapeProps} />
                    <MuscleShape id="calves" cx="105" cy="322" rx="11" ry="34" {...shapeProps} />
                  </>
                )}

                {view === 'side' && (
                  <>
                    <ellipse cx="94" cy="30" rx="16" ry="18" fill="#23304A" />
                    <rect x="85" y="47" width="14" height="13" rx="4" fill="#23304A" />
                    <MuscleShape id="traps" d="M76,62 L92,58 L90,82 L72,82 Z" {...shapeProps} />
                    <MuscleShape id="chest" d="M96,72 Q116,78 112,102 L94,102 Z" {...shapeProps} />
                    <MuscleShape id="lats" d="M72,86 L88,88 L86,144 L70,136 Z" {...shapeProps} />
                    <MuscleShape id="abs" d="M94,104 L111,106 L108,176 L92,176 Z" {...shapeProps} />
                    <MuscleShape id="lower_back" d="M72,138 L90,144 L90,176 L74,174 Z" {...shapeProps} />
                    <MuscleShape id="shoulders" cx="89" cy="80" rx="13" ry="14" {...shapeProps} />
                    <MuscleShape id="biceps" cx="95" cy="116" rx="7" ry="20" {...shapeProps} />
                    <MuscleShape id="triceps" cx="83" cy="116" rx="7" ry="20" {...shapeProps} />
                    <MuscleShape id="forearms" cx="92" cy="160" rx="7" ry="22" {...shapeProps} />
                    <MuscleShape id="glutes" cx="76" cy="200" rx="15" ry="21" {...shapeProps} />
                    <MuscleShape id="quads" d="M90,186 L111,190 L106,274 L88,274 Z" {...shapeProps} />
                    <MuscleShape id="hamstrings" d="M71,218 L89,218 L88,274 L74,274 Z" {...shapeProps} />
                    <MuscleShape id="calves" cx="84" cy="322" rx="12" ry="34" {...shapeProps} />
                  </>
                )}
              </svg>
            </div>
          ))}
        </div>

        <div className="lg:col-span-4 flex flex-col divide-y divide-[#1E2A42]">
          {activeMuscle && (
            <div className="p-5">
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="text-base font-semibold text-[#F1F3F7]">{activeMuscle.label}</h3>
                <span className="tabular text-lg font-semibold" style={{ color: activeMuscle.color }}>
                  {activeMuscle.fatiguePct}%
                </span>
              </div>
              <p className="text-xs text-[#8B97AD] mt-0.5">
                {activeMuscle.status} · récupération {activeMuscle.recoveryHours}h
              </p>

              <div className="w-full h-1.5 bg-[#1E2A42] rounded-full overflow-hidden mt-3">
                <div
                  className="h-full transition-all duration-300"
                  style={{ width: `${activeMuscle.fatiguePct}%`, backgroundColor: activeMuscle.color }}
                />
              </div>

              <dl className="grid grid-cols-2 gap-4 mt-4 pt-4 border-t border-[#1E2A42] text-xs">
                <div>
                  <dt className="text-[#8B97AD]">Dernier travail</dt>
                  <dd className="font-medium text-[#F1F3F7] mt-0.5">
                    {activeMuscle.lastTrained ? formatDateLong(activeMuscle.lastTrained) : '—'}
                  </dd>
                </div>
                <div>
                  <dt className="text-[#8B97AD]">Volume (5j)</dt>
                  <dd className="tabular font-medium text-[#F1F3F7] mt-0.5">
                    {activeMuscle.recentSets} séries · {activeMuscle.recentReps} reps
                  </dd>
                </div>
              </dl>

              {activeMuscle.exercises.length > 0 && (
                <div className="mt-4 pt-3 border-t border-[#1E2A42]">
                  <span className="text-[11px] text-[#8B97AD] block mb-1.5">Exercices récents</span>
                  <div className="flex flex-wrap gap-1.5">
                    {activeMuscle.exercises.map((exo) => (
                      <span
                        key={exo}
                        className="px-2 py-0.5 rounded border border-[#D4AF6A]/35 bg-[#0B111E] text-[#E4C584] text-[11px] font-medium"
                      >
                        {exo}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="p-4 flex-1">
            <div className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#D4AF6A] mb-2.5">
              Index musculaire
            </div>
            <div className="flex flex-col divide-y divide-[#1A2438] max-h-56 overflow-y-auto pr-1">
              {Object.values(muscles)
                .sort((a, b) => b.fatiguePct - a.fatiguePct)
                .map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onMouseEnter={() => setHoveredId(m.id)}
                    onMouseLeave={() => setHoveredId(null)}
                    onClick={() => setSelectedId(m.id)}
                    className={`flex items-center justify-between py-1.5 px-2 text-xs transition-colors rounded ${
                      activeId === m.id
                        ? 'bg-[#D4AF6A] text-[#0B111E] font-semibold'
                        : 'text-[#C8D0DF] hover:bg-[#19243B]'
                    }`}
                  >
                    <span className="truncate pr-2">{m.label}</span>
                    <span className="tabular inline-flex items-center gap-2 shrink-0 font-medium">
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: m.color }} />
                      {m.fatiguePct}%
                    </span>
                  </button>
                ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
