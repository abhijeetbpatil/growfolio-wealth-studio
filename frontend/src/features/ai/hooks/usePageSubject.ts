import { createContext, useContext, useEffect } from 'react'

import type { Subject } from '../types'

export interface PageSubject {
  subject: Subject
  /** How the ask bar names it, e.g. "your net worth". */
  title: string
}

export const PageSubjectContext = createContext<PageSubject | null>(null)
export const SetPageSubjectContext = createContext<(page: PageSubject | null) => void>(() => {})

/** Tells the ask bar what this page shows, so a question asked from here is about it. The server
 *  loads the figures itself; only what to load is sent. Pass null while there's nothing to ask about. */
export function usePageSubject(subject: Subject | null, title: string) {
  const set = useContext(SetPageSubjectContext)
  const key = subject ? JSON.stringify(subject) : ''
  useEffect(() => {
    if (!key) return
    set({ subject: JSON.parse(key) as Subject, title })
    return () => set(null)
  }, [key, title, set])
}

export interface AskRequest {
  question: string
  page: PageSubject
}

export const AskAboutContext = createContext<(request: AskRequest) => void>(() => {})

/** Opens the ask bar about a record with a question filled in. Not sent: the person sees the price
 *  and can change the question first. Check `isAskShown` before offering it. */
export const useAskAbout = () => useContext(AskAboutContext)
