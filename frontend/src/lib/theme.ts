export type ThemePref = 'light' | 'dark' | 'system'

const KEY = 'gf-theme'
const media = () => window.matchMedia('(prefers-color-scheme: dark)')

export function getThemePref(): ThemePref {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'light' || v === 'dark' ? v : 'system'
  } catch {
    return 'system'
  }
}

export function applyTheme(pref: ThemePref = getThemePref()) {
  const dark = pref === 'dark' || (pref === 'system' && media().matches)
  document.documentElement.classList.toggle('dark', dark)
}

export function setThemePref(pref: ThemePref) {
  try {
    if (pref === 'system') localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, pref)
  } catch {
    /* storage blocked: preference lasts for this page only */
  }
  applyTheme(pref)
}

/** Follow OS changes while the preference is "system". Call once at startup. */
export function watchSystemTheme() {
  media().addEventListener('change', () => {
    if (getThemePref() === 'system') applyTheme('system')
  })
}
