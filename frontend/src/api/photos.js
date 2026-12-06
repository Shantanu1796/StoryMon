import { API_BASE_URL, ApiError, apiRequest } from './client'

export { mediaUrl } from './client'

const toQuery = (params) => {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.set(key, value)
  })
  return search.toString()
}

export const listPhotos = (token, params = {}) => {
  const query = toQuery(params)
  return apiRequest(`/photos${query ? `?${query}` : ''}`, { token })
}

export const getPhoto = (token, id) => apiRequest(`/photos/${id}`, { token })
export const updatePhoto = (token, id, updates) => apiRequest(`/photos/${id}`, { method: 'PATCH', token, body: updates })
export const deletePhoto = (token, id) => apiRequest(`/photos/${id}`, { method: 'DELETE', token })
export const getUsage = (token) => apiRequest('/photos/usage', { token })
export const bulkPhotos = (token, payload) => apiRequest('/photos/bulk', { method: 'POST', token, body: payload })

export const listAlbums = (token) => apiRequest('/albums', { token })
export const createAlbum = (token, name) => apiRequest('/albums', { method: 'POST', token, body: { name } })
export const renameAlbum = (token, id, name) => apiRequest(`/albums/${id}`, { method: 'PATCH', token, body: { name } })
export const deleteAlbum = (token, id) => apiRequest(`/albums/${id}`, { method: 'DELETE', token })

export function uploadPhoto(token, formData, onProgress) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('POST', `${API_BASE_URL}/photos`)
    request.setRequestHeader('Authorization', `Bearer ${token}`)
    request.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100))
      }
    }
    request.onload = () => {
      let data = null
      try { data = JSON.parse(request.responseText) } catch { data = null }
      if (request.status >= 200 && request.status < 300) {
        resolve(data)
        return
      }
      const detail = data?.detail
      const objectDetail = detail && typeof detail === 'object' && !Array.isArray(detail)
      reject(new ApiError(
        objectDetail ? detail.message : detail || 'Upload failed.',
        request.status,
        objectDetail ? detail.code : null,
      ))
    }
    request.onerror = () => reject(new ApiError('Cannot reach the StoryMon API.', 0))
    request.send(formData)
  })
}
