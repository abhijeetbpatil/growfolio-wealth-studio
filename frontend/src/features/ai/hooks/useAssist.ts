import { useMutation } from '@tanstack/react-query'

import * as svc from '../services/assist.api'

import { useRefreshAccess } from './useAiAccess'

// Staff tools and the member helpers below: nothing is saved, so there's no cache to update. Each call can move the daily count
// or (for a metered custom role) the wallet, so access is rechecked either way. Errors show inline.
function useAssist<I, O>(fn: (input: I) => Promise<O>) {
  return useMutation({ mutationFn: (input: I) => fn(input), onSettled: useRefreshAccess() })
}

export const useDraftPost = () => useAssist(svc.draftPost)
export const useDraftPick = () => useAssist(svc.draftPick)
export const useSearchAudit = () => useAssist(svc.searchAudit)
export const useAskSales = () => useAssist(svc.askSales)
export const useSuggestFaqs = () => useAssist(svc.suggestFaqs)
export const useAskHelp = () => useAssist(svc.askHelp)
export const useRouteCalculator = () => useAssist(svc.routeCalculator)
export const useWhatIf = () => useAssist(svc.whatIf)
