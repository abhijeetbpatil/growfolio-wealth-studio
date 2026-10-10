/** Exact actions, plus one "every x. event" choice per area (the API treats a trailing dot as a prefix). */
export function actionOptions(actions: string[]) {
  const areas = [...new Set(actions.map((a) => a.split('.')[0]!))].sort()
  return [
    ...areas.map((a) => ({ value: `${a}.`, label: `Every ${a} event` })),
    ...actions.toSorted().map((a) => ({ value: a, label: a })),
  ]
}
