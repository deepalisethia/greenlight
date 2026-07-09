import axios from 'axios'
import type {
  Submission,
  SubmissionListItem,
  SimilarSubmission,
  SubmissionCreatePayload,
} from '../types'

const http = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
})

export async function createSubmission(
  data: SubmissionCreatePayload,
): Promise<{ submission_id: string; status: string }> {
  const res = await http.post('/submissions/', data)
  return res.data
}

export async function listSubmissions(
  limit = 20,
  offset = 0,
): Promise<SubmissionListItem[]> {
  const res = await http.get('/submissions/', { params: { limit, offset } })
  return res.data
}

export async function getSubmission(id: string): Promise<Submission> {
  const res = await http.get(`/submissions/${id}`)
  return res.data
}

export async function getSimilarSubmissions(
  id: string,
  limit = 6,
): Promise<SimilarSubmission[]> {
  const res = await http.get(`/submissions/${id}/similar`, { params: { limit } })
  return res.data
}
