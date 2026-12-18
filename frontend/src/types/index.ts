// MediaScout — TypeScript type definitions

export interface User {
  id: number
  plex_user_id: number | null
  plex_username: string
  display_name: string | null
  avatar_url: string | null
  is_admin: boolean
  has_taste_profile: boolean
  created_at: string
  updated_at: string
}

export interface TasteManifest {
  genres: Record<string, number>
  directors: Record<string, number>
  actors: Record<string, number>
  decades: Record<string, number>
  avg_rating: number
  avg_completion_pct: number
  total_watched: number
  mood: string
  last_rebuild: string | null
  operator_notes: string
}

export interface ScoreBreakdown {
  genre_match: number
  cast_overlap: number
  director_overlap: number
  tmdb_rating: number
  recency: number
  diversity_bonus: number
  llm_score: number
  total: number
}

export interface Recommendation {
  id: number
  user_id: number
  tmdb_id: number
  media_type: string
  title: string
  poster_path: string | null
  overview: string | null
  release_date: string | null
  tmdb_rating: number | null
  total_score: number
  score_breakdown: Record<string, number>
  llm_reason: string | null
  influenced_by: Array<Record<string, unknown>> | null
  status: string
  created_at: string
  updated_at: string
}

export interface Notification {
  id: number
  user_id: number | null
  type: string
  title: string
  body: string | null
  read: boolean
  created_at: string
}

export interface DecisionLogEntry {
  id: number
  event_type: string
  user_id: number | null
  tmdb_id: number | null
  title: string | null
  details: Record<string, unknown> | null
  created_at: string
}

export interface WatchHistoryItem {
  id: number
  user_id: number
  plex_rating_key: string
  title: string
  media_type: string
  tmdb_id: number | null
  watched_at: string
  watch_duration_ms: number | null
  completion_pct: number | null
}

export interface SystemHealth {
  status: string
  version: string
  services: Record<string, { configured: boolean }>
  setup_complete: boolean
}

export interface SetupStatus {
  complete: boolean
  steps: Record<string, boolean>
}
