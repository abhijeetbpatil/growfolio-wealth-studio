import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type TaxYear = S['TaxYearOut']
export type TaxPlan = S['TaxPlanOut']
export type TaxPlanIn = S['TaxPlanIn']
export type TaxComputeIn = S['TaxComputeIn']
export type TaxReport = S['TaxReport']
export type TaxInputs = S['TaxInputs-Output']
export type Regime = S['Regime']
export type AgeGroup = S['AgeGroup']
export type RegimeResult = S['RegimeOut']
export type Line = S['LineOut']
export type Recommendation = S['RecommendationOut']
export type AdvanceTax = S['AdvanceTaxOut']
export type Instalment = S['InstalmentOut']
