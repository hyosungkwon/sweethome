import { createContext, useContext, useState } from 'react'

const STORAGE_KEY = 'sweethome_profile'
const WL_STORAGE_KEY = 'sweethome_static_watchlist_v1'
const PRED_STORAGE_KEY = 'sweethome_static_predictions_v1'
const DEALS_STORAGE_KEY = 'sweethome_deals_v1'

const DEFAULT_PROFILE = {
  cash: 0,
  annual_income: 0,
  existing_monthly: 0,
  is_no_home: true,
  interest_rate: 5.0,
  loan_period: 30,
  user_type: 'buyer',
  is_couple_income: true,
}

function loadProfile() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? { ...DEFAULT_PROFILE, ...JSON.parse(raw) } : { ...DEFAULT_PROFILE }
  } catch {
    return { ...DEFAULT_PROFILE }
  }
}

const ProfileContext = createContext(null)

export function ProfileProvider({ children }) {
  const [profile, setProfile] = useState(loadProfile)
  const [profileModalOpen, setProfileModalOpen] = useState(false)

  function updateProfile(next) {
    const merged = { ...profile, ...next }
    setProfile(merged)
    localStorage.setItem(STORAGE_KEY, JSON.stringify(merged))
  }

  function exportSyncData() {
    let watchlist = []
    let deals = []
    try {
      watchlist = JSON.parse(localStorage.getItem(WL_STORAGE_KEY) || '[]')
    } catch {
      watchlist = []
    }
    try {
      deals = JSON.parse(localStorage.getItem(DEALS_STORAGE_KEY) || '[]')
    } catch {
      deals = []
    }
    return JSON.stringify(
      {
        app: 'SweetHome',
        version: 2,
        exported_at: new Date().toISOString(),
        profile,
        watchlist,
        deals,
      },
      null,
      2
    )
  }

  function importSyncData(rawJson) {
    const parsed = JSON.parse(rawJson)
    if (!parsed || typeof parsed !== 'object') {
      throw new Error('올바른 JSON 형식이 아닙니다.')
    }
    if (parsed.profile && typeof parsed.profile === 'object') {
      const merged = { ...DEFAULT_PROFILE, ...parsed.profile }
      setProfile(merged)
      localStorage.setItem(STORAGE_KEY, JSON.stringify(merged))
    }
    if (Array.isArray(parsed.watchlist)) {
      localStorage.setItem(WL_STORAGE_KEY, JSON.stringify(parsed.watchlist))
    }
    if (Array.isArray(parsed.deals)) {
      localStorage.setItem(DEALS_STORAGE_KEY, JSON.stringify(parsed.deals))
    }
    if (parsed.predictions && typeof parsed.predictions === 'object') {
      localStorage.setItem(PRED_STORAGE_KEY, JSON.stringify(parsed.predictions))
    }
    return {
      hasProfile: Boolean(parsed.profile),
      watchlistCount: Array.isArray(parsed.watchlist) ? parsed.watchlist.length : 0,
      dealsCount: Array.isArray(parsed.deals) ? parsed.deals.length : 0,
    }
  }

  return (
    <ProfileContext.Provider
      value={{
        profile,
        updateProfile,
        profileModalOpen,
        openProfileModal: () => setProfileModalOpen(true),
        closeProfileModal: () => setProfileModalOpen(false),
        exportSyncData,
        importSyncData,
      }}
    >
      {children}
    </ProfileContext.Provider>
  )
}

export function useProfile() {
  return useContext(ProfileContext)
}
