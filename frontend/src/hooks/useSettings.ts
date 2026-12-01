import { createContext, createElement, useContext, useState, useEffect, useCallback, ReactNode } from 'react'

export interface Settings {
  darkMode: boolean
  themeColor: string
  language: string
  companyName: string
  timezone: string
  dateFormat: string
  currency: string
  twoFactorAuth: boolean
  criticalAlerts: boolean
  autoBackup: boolean
}

const defaultSettings: Settings = {
  darkMode: false,
  themeColor: 'blue',
  language: 'en',
  companyName: 'Predistock Inc.',
  timezone: 'utc',
  dateFormat: 'mdy',
  currency: 'usd',
  twoFactorAuth: false,
  criticalAlerts: true,
  autoBackup: true,
}

const STORAGE_KEY = 'predistock-settings'
const SETTINGS_EVENT = 'predistock-settings-changed'

const THEME_COLORS: Record<
  string,
  { primary: string; sidebar: string; sidebarAccent: string; sidebarBorder: string; ring: string }
> = {
  blue: {
    primary: '217 91% 60%',
    sidebar: '217 78% 38%',
    sidebarAccent: '217 78% 44%',
    sidebarBorder: '217 78% 32%',
    ring: '217 91% 60%',
  },
  green: {
    primary: '160 84% 39%',
    sidebar: '160 72% 33%',
    sidebarAccent: '160 72% 39%',
    sidebarBorder: '160 72% 28%',
    ring: '160 84% 39%',
  },
  purple: {
    primary: '252 75% 62%',
    sidebar: '252 62% 45%',
    sidebarAccent: '252 62% 52%',
    sidebarBorder: '252 62% 38%',
    ring: '252 75% 62%',
  },
  orange: {
    primary: '36 92% 48%',
    sidebar: '32 82% 40%',
    sidebarAccent: '32 82% 46%',
    sidebarBorder: '32 82% 34%',
    ring: '36 92% 48%',
  },
}

function loadSavedSettings(): Settings {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    return saved ? { ...defaultSettings, ...JSON.parse(saved) } : defaultSettings
  } catch {
    return defaultSettings
  }
}

function applyThemeToDocument(settings: Settings) {
  const root = document.documentElement
  if (settings.darkMode) {
    root.classList.add('dark')
  } else {
    root.classList.remove('dark')
  }

  const themes = ['blue', 'green', 'purple', 'orange']
  document.body.classList.remove(...themes)
  document.body.classList.add(settings.themeColor || 'blue')

  const config = THEME_COLORS[settings.themeColor] || THEME_COLORS.blue
  root.style.setProperty('--primary', config.primary)
  root.style.setProperty('--ring', config.ring)

  if (settings.darkMode) {
    root.style.setProperty('--sidebar-background', '225 30% 9.5%')
    root.style.setProperty('--sidebar-primary', config.primary)
    root.style.setProperty('--sidebar-accent', '223 25% 17%')
    root.style.setProperty('--sidebar-border', '223 20% 18%')
  } else {
    root.style.setProperty('--sidebar-background', config.sidebar)
    root.style.setProperty('--sidebar-primary', config.primary)
    root.style.setProperty('--sidebar-accent', config.sidebarAccent)
    root.style.setProperty('--sidebar-border', config.sidebarBorder)
  }
}

interface SettingsContextValue {
  settings: Settings
  updateSettings: (newSettings: Partial<Settings>) => void
}

const SettingsContext = createContext<SettingsContextValue | null>(null)

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings>(loadSavedSettings)

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings))
    applyThemeToDocument(settings)
  }, [settings])

  const updateSettings = useCallback((newSettings: Partial<Settings>) => {
    setSettings((prev) => ({ ...prev, ...newSettings }))
  }, [])

  return createElement(
    SettingsContext.Provider,
    { value: { settings, updateSettings } },
    children,
  )
}

export function useSettings() {
  const ctx = useContext(SettingsContext)
  const [fallbackSettings, setFallbackSettings] = useState<Settings>(loadSavedSettings)

  useEffect(() => {
    if (ctx) return
    const sync = () => setFallbackSettings(loadSavedSettings())
    window.addEventListener(SETTINGS_EVENT, sync)
    return () => window.removeEventListener(SETTINGS_EVENT, sync)
  }, [ctx])

  useEffect(() => {
    if (ctx) return
    localStorage.setItem(STORAGE_KEY, JSON.stringify(fallbackSettings))
    applyThemeToDocument(fallbackSettings)
  }, [ctx, fallbackSettings])

  const fallbackUpdate = useCallback((newSettings: Partial<Settings>) => {
    setFallbackSettings((prev) => {
      const next = { ...prev, ...newSettings }
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      applyThemeToDocument(next)
      window.dispatchEvent(new Event(SETTINGS_EVENT))
      return next
    })
  }, [])

  if (ctx) return ctx
  return { settings: fallbackSettings, updateSettings: fallbackUpdate }
}
