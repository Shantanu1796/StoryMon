import { apiRequest } from './client'

export const listCircles = (token) => apiRequest('/family/circles', { token })
export const createCircle = (token, name) => apiRequest('/family/circles', { method: 'POST', token, body: { name } })
export const getCircle = (token, id, options = {}) => apiRequest(`/family/circles/${id}`, { token, ...options })
export const updateCircle = (token, id, name) => apiRequest(`/family/circles/${id}`, { method: 'PATCH', token, body: { name } })
export const deleteCircle = (token, id) => apiRequest(`/family/circles/${id}`, { method: 'DELETE', token })
export const leaveCircle = (token, id) => apiRequest(`/family/circles/${id}/members/me`, { method: 'DELETE', token })
export const inviteMember = (token, id, email) => apiRequest(`/family/circles/${id}/invites`, { method: 'POST', token, body: { email } })
export const previewInvite = (inviteToken) => apiRequest(`/family/invites/${encodeURIComponent(inviteToken)}`)
export const acceptInvite = (token, inviteToken) => apiRequest(`/family/invites/accept?token=${encodeURIComponent(inviteToken)}`, { method: 'POST', token })
export const listCircleStories = (token, id, options = {}) => apiRequest(`/family/circles/${id}/stories`, { token, ...options })
export const shareStory = (token, circleId, storyId) => apiRequest(`/family/circles/${circleId}/stories/${storyId}`, { method: 'POST', token })
export const unshareStory = (token, circleId, storyId) => apiRequest(`/family/circles/${circleId}/stories/${storyId}`, { method: 'DELETE', token })
