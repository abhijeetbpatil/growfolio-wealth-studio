import { useMutation } from '@tanstack/react-query'

import * as svc from '../services/explain.api'

import { useRefreshAccess } from './useAiAccess'

// Nothing to cache client-side: the server reuses an explanation while the figures are unchanged.
export const useExplain = () =>
  useMutation({ mutationFn: svc.explain, onSettled: useRefreshAccess() })
