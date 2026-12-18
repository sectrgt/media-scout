// API client hook for MediaScout

import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
})

// Add API key to requests if available
api.interceptors.request.use((config) => {
  const apiKey = localStorage.getItem('media-scout-api-key')
  if (apiKey) {
    config.headers['X-API-Key'] = apiKey
  }
  const token = localStorage.getItem('media-scout-token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

export default api
