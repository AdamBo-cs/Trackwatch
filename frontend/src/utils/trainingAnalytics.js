// Utilitaires de regroupement par séance (date/heure depuis le nom de fichier)
// et calcul de fatigue musculaire par groupe anatomique.

export const MUSCLE_CATALOG = {
  chest: { id: 'chest', label: 'Pectoraux', recoveryHours: 60 },
  shoulders: { id: 'shoulders', label: 'Épaules (Ant./Lat.)', recoveryHours: 48 },
  rear_delts: { id: 'rear_delts', label: 'Deltoïdes postérieurs', recoveryHours: 48 },
  traps: { id: 'traps', label: 'Trapèzes', recoveryHours: 48 },
  biceps: { id: 'biceps', label: 'Biceps', recoveryHours: 48 },
  triceps: { id: 'triceps', label: 'Triceps', recoveryHours: 48 },
  forearms: { id: 'forearms', label: 'Avant-bras', recoveryHours: 36 },
  lats: { id: 'lats', label: 'Dorsaux', recoveryHours: 60 },
  lower_back: { id: 'lower_back', label: 'Lombaires', recoveryHours: 72 },
  abs: { id: 'abs', label: 'Abdominaux', recoveryHours: 36 },
  glutes: { id: 'glutes', label: 'Fessiers', recoveryHours: 72 },
  quads: { id: 'quads', label: 'Quadriceps', recoveryHours: 72 },
  hamstrings: { id: 'hamstrings', label: 'Ischio-jambiers', recoveryHours: 72 },
  calves: { id: 'calves', label: 'Mollets', recoveryHours: 48 },
};

// Pondérations (principal = 1.0, secondaire = 0.45) pour les 15 exercices TrackWatch
export const EXERCISE_MUSCLES = {
  Squat: { quads: 1.0, glutes: 0.85, lower_back: 0.5, hamstrings: 0.45, abs: 0.4, calves: 0.3 },
  Benchpress: { chest: 1.0, triceps: 0.6, shoulders: 0.55 },
  Inclinedbenchpress: { chest: 1.0, shoulders: 0.75, triceps: 0.55 },
  Militarypress: { shoulders: 1.0, triceps: 0.65, traps: 0.45, abs: 0.35 },
  Barbellrow: { lats: 1.0, traps: 0.7, rear_delts: 0.6, biceps: 0.5, lower_back: 0.55, forearms: 0.4 },
  Onearmdumbellrow: { lats: 1.0, rear_delts: 0.6, traps: 0.55, biceps: 0.5, forearms: 0.4 },
  Latpulldown: { lats: 1.0, biceps: 0.55, rear_delts: 0.45, forearms: 0.4 },
  RDL: { hamstrings: 1.0, glutes: 0.85, lower_back: 0.75, forearms: 0.45, traps: 0.35 },
  Curlbiceps: { biceps: 1.0, forearms: 0.55 },
  Overheadtricepsextension: { triceps: 1.0, shoulders: 0.25 },
  Underhandtricepsextension: { triceps: 1.0, forearms: 0.3 },
  Pecfly: { chest: 1.0, shoulders: 0.4 },
  Reardelt: { rear_delts: 1.0, traps: 0.55 },
  Lateralraise: { shoulders: 1.0, traps: 0.35 },
  Hipthrust: { glutes: 1.0, hamstrings: 0.6, quads: 0.3, abs: 0.3 },
};

export function parseSetTimestamp(filename, fallbackIso) {
  const m = (filename || '').match(/(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})/);
  if (m) {
    const [, y, mo, d, h, mi, s] = m;
    return new Date(Number(y), Number(mo) - 1, Number(d), Number(h), Number(mi), Number(s));
  }
  if (fallbackIso) {
    const parsed = new Date(fallbackIso);
    if (!Number.isNaN(parsed.getTime())) return parsed;
  }
  return new Date(0);
}

export function formatTimeHM(date) {
  return date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
}

export function formatDateLong(date) {
  return date.toLocaleDateString('fr-FR', {
    weekday: 'short',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

export function formatDuration(minutes) {
  if (!minutes || minutes < 1) return '< 1 min';
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return h > 0 ? `${h}h ${m.toString().padStart(2, '0')}m` : `${m} min`;
}

/**
 * Regroupe les séries continues par séance d'entraînement (même jour, coupure si pause > 3 h),
 * calcule la durée de chaque séance, puis regroupe les séries par exercice à l'intérieur.
 */
export function groupIntoTrainingSessions(continuousSessions) {
  if (!Array.isArray(continuousSessions) || continuousSessions.length === 0) return [];

  const enriched = continuousSessions
    .map((s) => {
      const ts = parseSetTimestamp(s.filename || s.jsonFile, s.processedAt);
      const dayKey = `${ts.getFullYear()}-${String(ts.getMonth() + 1).padStart(2, '0')}-${String(ts.getDate()).padStart(2, '0')}`;
      const weightKg = s.weightKg ?? s.summary?.weight_kg ?? null;
      return { ...s, weightKg, timestamp: ts, dayKey };
    })
    .sort((a, b) => a.timestamp - b.timestamp);

  // Regroupement par séance (même jour ET écart <= 3 h entre deux séries consécutives)
  const rawSessions = [];
  const MAX_GAP_MS = 3 * 60 * 60 * 1000;

  for (const item of enriched) {
    const lastSession = rawSessions[rawSessions.length - 1];
    if (
      lastSession &&
      lastSession.dayKey === item.dayKey &&
      item.timestamp - lastSession.endTime <= MAX_GAP_MS
    ) {
      lastSession.sets.push(item);
      lastSession.endTime = item.timestamp;
    } else {
      rawSessions.push({
        id: `${item.dayKey}_${rawSessions.length + 1}`,
        dayKey: item.dayKey,
        startTime: item.timestamp,
        endTime: item.timestamp,
        sets: [item],
      });
    }
  }

  return rawSessions
    .map((sess) => {
      // +1 min estimée pour couvrir la durée de la dernière série
      const spanMin = Math.max(1, Math.round((sess.endTime - sess.startTime) / 60000) + 1);
      const byExoMap = new Map();

      for (const s of sess.sets) {
        const exo = s.exercise || 'Autre';
        if (!byExoMap.has(exo)) {
          byExoMap.set(exo, []);
        }
        byExoMap.get(exo).push(s);
      }

      const exerciseGroups = Array.from(byExoMap.entries()).map(([exercise, sets]) => {
        const sortedSets = [...sets].sort((a, b) => a.timestamp - b.timestamp);
        const totalReps = sortedSets.reduce((acc, x) => acc + (x.summary?.reps_valid || 0), 0);
        const avgVel =
          sortedSets.length > 0
            ? sortedSets.reduce((acc, x) => acc + (x.summary?.avg_velocity_concentric || 0), 0) /
              sortedSets.length
            : 0;
        const avgAmp =
          sortedSets.length > 0
            ? sortedSets.reduce((acc, x) => acc + (x.summary?.avg_amplitude || 0), 0) /
              sortedSets.length
            : 0;
        const primarySensor = sortedSets[0]?.primarySensor || 'Acc';
        const weights = sortedSets.map((x) => x.weightKg).filter((w) => w !== null && w !== undefined);
        const maxWeightKg = weights.length > 0 ? Math.max(...weights) : null;
        const tonnageKg = sortedSets.reduce(
          (acc, x) => acc + (x.weightKg != null ? x.weightKg * (x.summary?.reps_valid || 0) : 0),
          0
        );

        return {
          id: `${sess.id}__${exercise}`,
          sessionId: sess.id,
          sessionDate: sess.startTime,
          exercise,
          primarySensor,
          sets: sortedSets,
          totalSets: sortedSets.length,
          totalReps,
          maxWeightKg,
          tonnageKg: Math.round(tonnageKg),
          avgVelocity: Number(avgVel.toFixed(3)),
          avgAmplitude: Number(avgAmp.toFixed(1)),
        };
      });

      const totalReps = sess.sets.reduce((acc, x) => acc + (x.summary?.reps_valid || 0), 0);
      const tonnageKg = Math.round(
        sess.sets.reduce(
          (acc, x) => acc + (x.weightKg != null ? x.weightKg * (x.summary?.reps_valid || 0) : 0),
          0
        )
      );
      return {
        ...sess,
        durationMinutes: spanMin,
        totalSets: sess.sets.length,
        totalReps,
        tonnageKg,
        exerciseCount: exerciseGroups.length,
        exerciseGroups,
      };
    })
    .sort((a, b) => b.startTime - a.startTime);
}

export function fatigueToColor(pct) {
  if (pct >= 70) return '#ef4444'; // Rouge : très fatigué
  if (pct >= 45) return '#f97316'; // Orange : fatigué
  if (pct >= 20) return '#eab308'; // Jaune : récupération en cours
  return '#22c55e';                // Vert : frais / prêt
}

export function fatigueToStatus(pct) {
  if (pct >= 70) return 'Fatigue élevée';
  if (pct >= 45) return 'En récupération';
  if (pct >= 20) return 'Légère fatigue';
  return 'Frais / Prêt';
}

/**
 * Calcule le niveau de fatigue (0-100 %) de chaque muscle à partir des entraînements récents.
 * referenceMode = 'latest' (par défaut : ancré sur la dernière séance enregistrée) ou 'now'.
 */
export function computeMuscleFatigue(trainingSessions, referenceMode = 'latest') {
  const allSets = trainingSessions.flatMap((s) => s.sets);
  const refDate =
    referenceMode === 'latest' && allSets.length > 0
      ? new Date(Math.max(...allSets.map((s) => s.timestamp.getTime())))
      : new Date();

  const result = {};
  for (const [mId, meta] of Object.entries(MUSCLE_CATALOG)) {
    result[mId] = {
      ...meta,
      rawLoad: 0,
      fatiguePct: 0,
      color: fatigueToColor(0),
      status: fatigueToStatus(0),
      lastTrained: null,
      hoursAgo: null,
      recentSets: 0,
      recentReps: 0,
      exercises: new Set(),
    };
  }

  for (const s of allSets) {
    const weights = EXERCISE_MUSCLES[s.exercise];
    if (!weights) continue;
    const hoursAgo = (refDate.getTime() - s.timestamp.getTime()) / (1000 * 3600);
    if (hoursAgo < -1 || hoursAgo > 240) continue; // Fenêtre de 10 jours max

    const reps = Math.max(1, s.summary?.reps_valid || 0);
    const vlFactor = 1 + Math.max(0, Math.min(50, s.summary?.velocity_loss_pct || 0)) / 100;

    for (const [mId, w] of Object.entries(weights)) {
      const m = result[mId];
      if (!m) continue;
      const decay = Math.exp(-Math.max(0, hoursAgo) / m.recoveryHours);
      // Chaque série principale complète (~10 reps) apporte ~18 pts avant décroissance
      const setImpact = w * (12 + reps * 0.7) * vlFactor * decay;
      m.rawLoad += setImpact;

      if (hoursAgo <= 120) {
        m.recentSets += 1;
        m.recentReps += reps;
        m.exercises.add(s.exercise);
      }
      if (!m.lastTrained || s.timestamp > m.lastTrained) {
        m.lastTrained = s.timestamp;
        m.hoursAgo = Math.max(0, hoursAgo);
      }
    }
  }

  for (const m of Object.values(result)) {
    // Saturation douce vers 100 %
    const pct = Math.min(100, Math.round(100 * (1 - Math.exp(-m.rawLoad / 75))));
    m.fatiguePct = pct;
    m.color = fatigueToColor(pct);
    m.status = fatigueToStatus(pct);
    m.exercises = Array.from(m.exercises);
  }

  return { muscles: result, referenceDate: refDate };
}
