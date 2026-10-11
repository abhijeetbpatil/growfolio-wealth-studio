import type { components } from '@/lib/api/schema'

type S = components['schemas']
export type CalculatorInfo = S['CalculatorInfo']
export type Category = CalculatorInfo['category']
export type FieldSpec = S['FieldSpec']
export type CalcResult = S['CalcResult']
export type Metric = S['Metric']
export type ResultTable = S['Table']
export type Kind = Metric['kind']
export type Plan = S['PlanOut']
export type PlanSummary = S['PlanSummary']
export type PlanCreate = S['PlanCreate']
export type PlanUpdate = S['PlanUpdate']

/** Form values as the API takes them: numbers stay strings so typing "1." or "" is never lost. */
export type Inputs = Record<string, unknown>
/** Field errors keyed by dotted path: "years", "debts.0.balance"; "" is a whole-form error. */
export type FieldErrors = Record<string, string>

declare module '@tanstack/react-router' {
  interface HistoryState {
    /** Inputs to open a calculator with (from "What do you want to work out?"). Kept in history state,
     *  not the URL, so a person's figures never end up in links or logs. */
    prefill?: Inputs
  }
}
