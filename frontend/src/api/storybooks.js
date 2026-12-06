import { API_BASE_URL, ApiError, apiRequest } from './client'

export const createStorybook = (token, storyId) =>
  apiRequest(`/stories/${storyId}/storybook`, { method: 'POST', token })

export const listStorybooks = (token) => apiRequest('/storybooks', { token })

export const getStorybook = (token, storybookId) =>
  apiRequest(`/storybooks/${storybookId}`, { token })

export const retryStorybook = (token, storybookId) =>
  apiRequest(`/storybooks/${storybookId}/retry`, { method: 'POST', token })

export const storybookMediaUrl = (path) => (path ? `${API_BASE_URL}${path}` : null)

export const storybookEventsUrl = (path) => (path ? `${API_BASE_URL}${path}` : null)

export async function downloadStorybookPdf(token, storybookId, filename = 'storybook.pdf') {
  let response
  try {
    response = await fetch(`${API_BASE_URL}/storybooks/${storybookId}/export.pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
  } catch {
    throw new ApiError('Cannot reach the StoryMon API.', 0)
  }

  if (!response.ok) {
    const data = await response.json().catch(() => null)
    const detail = data?.detail
    const message = (detail && typeof detail === 'object' ? detail.message : detail)
      || 'Could not export this storybook as a PDF.'
    throw new ApiError(message, response.status)
  }

  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename.toLowerCase().endsWith('.pdf') ? filename : `${filename}.pdf`
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
