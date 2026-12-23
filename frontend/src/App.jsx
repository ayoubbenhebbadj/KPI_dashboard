import { Navigate, Route, Routes } from 'react-router-dom'
import { AppProvider } from './hooks/AppContext.jsx'
import AppLayout from './layouts/AppLayout.jsx'
import LibraryPage from './pages/LibraryPage.jsx'
import UploadPage from './pages/UploadPage.jsx'
import DashboardPage from './pages/DashboardPage.jsx'

export default function App() {
  return (
    <AppProvider>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<LibraryPage />} />
          <Route path="/nouveau" element={<UploadPage />} />
          <Route path="/tableaux/:id" element={<DashboardPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </AppProvider>
  )
}
