import { apiRequest } from './client'

export const listStories = (token) => apiRequest('/stories', { token })
export const getStory = (token, storyId) => apiRequest(`/stories/${storyId}`, { token })
export const createStory = (token, story) => apiRequest('/stories', { method: 'POST', token, body: story })
export const updateStory = (token, storyId, updates) => apiRequest(`/stories/${storyId}`, { method: 'PATCH', token, body: updates })
export const deleteStory = (token, storyId) => apiRequest(`/stories/${storyId}`, { method: 'DELETE', token })

