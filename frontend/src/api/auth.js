import { apiRequest } from './client'

export const signup = (details) => apiRequest('/auth/signup', { method: 'POST', body: details })
export const login = (credentials) => apiRequest('/auth/login', { method: 'POST', body: credentials })
export const getMe = (token) => apiRequest('/auth/me', { token })
export const verifyEmail = (token) => apiRequest('/auth/verify-email', { method: 'POST', body: { token } })
export const resendVerification = (email) => apiRequest('/auth/resend-verification', { method: 'POST', body: { email } })
export const forgotPassword = (email) => apiRequest('/auth/forgot-password', { method: 'POST', body: { email } })
export const resetPassword = (token, newPassword) => apiRequest('/auth/reset-password', { method: 'POST', body: { token, new_password: newPassword } })
