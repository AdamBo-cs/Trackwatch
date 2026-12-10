import { Routes, Route } from 'react-router-dom';
import MainLayout from './components/layout/MainLayout';
import Training from './pages/Training';
import History from './pages/History';
import AiCoach from './pages/AiCoach';
import Labo from './pages/Labo';
import Profile from './pages/Profile';

function App() {
  return (
    <Routes>
      <Route path="/" element={<MainLayout />}>
        <Route index element={<Training />} />
        <Route path="history" element={<History />} />
        <Route path="coach" element={<AiCoach />} />
        <Route path="labo" element={<Labo />} />
        <Route path="profile" element={<Profile />} />
      </Route>
    </Routes>
  );
}

export default App;
