// Client API utilisant des chemins relatifs (/api/...) afin de fonctionner
// aussi bien en local (Vite proxy / FastAPI) que via le domaine ngrok HTTPS.

async function fetchJson(url) {
  const res = await fetch(url, {
    headers: { 'ngrok-skip-browser-warning': 'true' },
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} sur ${url}`);
  }
  return res.json();
}

export function fetchWorkouts() {
  return fetchJson('/api/workouts');
}

export function fetchWorkoutChart(jsonFilename) {
  return fetchJson(`/api/workouts/chart/${encodeURIComponent(jsonFilename)}`);
}

export function fetchContinuousSessions() {
  return fetchJson('/api/continuous/sessions');
}

export function fetchContinuousSessionDetail(jsonFilename) {
  return fetchJson(`/api/continuous/sessions/${encodeURIComponent(jsonFilename)}`);
}

export function fetchHealth() {
  return fetchJson('/api/health');
}
