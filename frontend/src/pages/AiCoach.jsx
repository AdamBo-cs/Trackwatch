import { useMemo, useState } from 'react';
import { useWorkout } from '../context/WorkoutContext';
import { Send } from 'lucide-react';

function buildInsights(sessions) {
  const insights = [];
  for (const s of sessions) {
    const sum = s.summary || {};
    if (!sum.reps_valid) continue;

    if ((sum.velocity_loss_pct || 0) >= 30) {
      insights.push({
        level: 'warn',
        exercise: s.exercise,
        title: `Fatigue élevée (VL ${sum.velocity_loss_pct}%)`,
        detail: `Chute marquée de vitesse concentrique sur ${s.exercise}. Visez une perte autour de 20% pour préserver la puissance.`,
      });
    } else if ((sum.avg_stability_var_pc3 || 0) >= 1.2) {
      insights.push({
        level: 'warn',
        exercise: s.exercise,
        title: `Instabilité latérale PC3 (${sum.avg_stability_var_pc3})`,
        detail: `Variance latérale notable sur ${s.exercise}. Ralentissez légèrement la phase excentrique (${sum.avg_tempo_eccentric_s}s).`,
      });
    } else {
      insights.push({
        level: 'ok',
        exercise: s.exercise,
        title: `Exécution régulière (${sum.reps_valid} reps)`,
        detail: `Amplitude ${sum.avg_amplitude} ${s.primarySensor === 'Gyr' ? 'deg' : 'cm'} · tempo ${sum.avg_tempo_eccentric_s}s / ${sum.avg_tempo_concentric_s}s.`,
      });
    }
  }
  return insights;
}

export default function AiCoach() {
  const { continuousSessions } = useWorkout();
  const insights = useMemo(() => buildInsights(continuousSessions), [continuousSessions]);
  const [question, setQuestion] = useState('');
  const [messages, setMessages] = useState([
    {
      role: 'coach',
      text: "Posez une question sur vos séries : 'fatigue', 'stabilité', ou un exercice précis (ex. Squat, Benchpress, Curlbiceps).",
    },
  ]);

  const handleAsk = (e) => {
    e.preventDefault();
    const q = question.trim();
    if (!q) return;

    const lower = q.toLowerCase();
    const matched = continuousSessions.find(
      (s) => s.exercise && lower.includes(s.exercise.toLowerCase())
    );

    let reply = '';
    if (matched) {
      const sum = matched.summary || {};
      const uVel = matched.primarySensor === 'Gyr' ? 'rad/s' : 'm/s';
      const uPos = matched.primarySensor === 'Gyr' ? 'deg' : 'cm';
      reply = `${matched.exercise} (${matched.filename}) : ${sum.reps_valid}/${sum.reps_detected_total} reps valides, vitesse moy. ${sum.avg_velocity_concentric} ${uVel} (pic ${sum.peak_velocity_concentric} ${uVel}), amplitude ${sum.avg_amplitude} ${uPos}, VL ${sum.velocity_loss_pct}%, PC3 = ${sum.avg_stability_var_pc3}.`;
    } else if (lower.includes('fatigue') || lower.includes('vitesse')) {
      const highVl = continuousSessions.filter((s) => (s.summary?.velocity_loss_pct || 0) >= 20);
      reply =
        highVl.length > 0
          ? `${highVl.length} série(s) dépassent 20% de perte de vitesse : ${highVl.slice(0, 6).map((s) => `${s.exercise} (${s.summary.velocity_loss_pct}%)`).join(', ')}.`
          : 'Aucune série ne dépasse 20% de perte de vitesse positive.';
    } else if (lower.includes('stabilit') || lower.includes('pc3')) {
      const sorted = [...continuousSessions]
        .filter((s) => (s.summary?.reps_valid || 0) > 0)
        .sort((a, b) => (b.summary?.avg_stability_var_pc3 || 0) - (a.summary?.avg_stability_var_pc3 || 0));
      reply =
        sorted.length > 0
          ? `Variances PC3 les plus élevées : ${sorted.slice(0, 4).map((s) => `${s.exercise} (${s.summary.avg_stability_var_pc3})`).join(', ')}.`
          : 'Pas assez de séries analysées.';
    } else {
      reply = `${continuousSessions.length} séries disponibles. Mentionnez un exercice précis (Squat, Benchpress...) ou 'fatigue' / 'stabilité'.`;
    }

    setMessages((prev) => [...prev, { role: 'user', text: q }, { role: 'coach', text: reply }]);
    setQuestion('');
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col gap-6">
      <div>
        <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#D4AF6A]">
          Diagnostic biomécanique
        </p>
        <h1 className="text-2xl font-semibold tracking-tight text-[#F1F3F7] mt-1">AI Coach</h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <section className="lg:col-span-6 bg-[#121B2E] border border-[#1E2A42] rounded-lg">
          <div className="px-5 py-3.5 border-b border-[#1E2A42] flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D4AF6A]">
              Signaux détectés
            </h2>
            <span className="tabular text-xs text-[#8B97AD]">{insights.length}</span>
          </div>
          <div className="divide-y divide-[#1A2438] max-h-[500px] overflow-y-auto">
            {insights.length === 0 ? (
              <div className="p-6 text-xs text-[#8B97AD]">Aucune série analysée.</div>
            ) : (
              insights.slice(0, 12).map((item, idx) => (
                <div key={`${item.exercise}-${idx}`} className="px-5 py-3.5 flex items-start gap-3">
                  <span
                    className={`w-2 h-2 rounded-full mt-1.5 shrink-0 ${
                      item.level === 'warn' ? 'bg-[#f97316]' : 'bg-[#22c55e]'
                    }`}
                  />
                  <div>
                    <div className="text-sm font-medium text-[#F1F3F7]">
                      {item.exercise} <span className="text-[#8B97AD] font-normal">· {item.title}</span>
                    </div>
                    <p className="text-xs text-[#8B97AD] mt-0.5">{item.detail}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="lg:col-span-6 bg-[#121B2E] border border-[#1E2A42] rounded-lg flex flex-col h-[500px]">
          <div className="px-5 py-3.5 border-b border-[#1E2A42]">
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#D4AF6A]">
              Requête directe
            </h2>
          </div>

          <div className="flex-1 overflow-y-auto p-5 flex flex-col gap-3">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`max-w-[85%] rounded-lg px-3.5 py-2.5 text-xs leading-relaxed ${
                  m.role === 'user'
                    ? 'self-end bg-[#D4AF6A] text-[#0B111E] font-medium'
                    : 'self-start bg-[#0E1626] text-[#E2E8F0] border border-[#1E2A42]'
                }`}
              >
                {m.text}
              </div>
            ))}
          </div>

          <form onSubmit={handleAsk} className="p-3 border-t border-[#1E2A42] flex gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ex : Analyse mon Benchpress ou ma fatigue..."
              className="flex-1 rounded-md border border-[#1E2A42] bg-[#0B111E] px-3 py-2 text-xs text-[#F1F3F7] placeholder:text-[#6F7C95] focus:outline-none focus:border-[#D4AF6A]"
            />
            <button
              type="submit"
              className="px-3.5 py-2 rounded-md bg-[#D4AF6A] text-[#0B111E] text-xs font-semibold hover:bg-[#E4C584] inline-flex items-center"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
