import { createContext, useContext, useState } from 'react'

const STORAGE_KEY = 'sweethome_profile'

const DEFAULT_PROFILE = {
  cash: 0,
  annual_income: 0,
  existing_monthly: 0,
  is_no_home: true,
  interest_rate: 3.5,
  loan_period: 30,
  user_type: 'buyer',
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

  function updateProfile(next) {
    const merged = { ...profile, ...next }
    setProfile(merged)
    localStorage.setItem(STORAGE_KEY, JSON.stringify(merged))
  }

  return (
    <ProfileContext.Provider value={{ profile, updateProfile }}>
      {children}
    </ProfileContext.Provider>
  )
}

export function useProfile() {
  return useContext(ProfileContext)
}
