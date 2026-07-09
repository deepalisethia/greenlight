import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import SubmissionDetail from './pages/SubmissionDetail'

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/submissions/:id" element={<SubmissionDetail />} />
      </Routes>
    </Layout>
  )
}
